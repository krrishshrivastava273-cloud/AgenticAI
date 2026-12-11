import asyncio
import json
import logging
import os
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from google import genai
from google.genai import types
from pydantic import BaseModel

load_dotenv(Path(__file__).with_name(".env"))

logger = logging.getLogger("uvicorn.error")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if not os.getenv("GEMINI_API_KEY"):
        msg = "GEMINI_API_KEY is missing. Set GEMINI_API_KEY in backend/.env or your environment."
        logger.error(msg)
        raise RuntimeError(msg)
    yield


app = FastAPI(title="AI Research Assistant", lifespan=lifespan)

origins = os.getenv("ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in origins if o.strip()],
    allow_methods=["*"],
    allow_headers=["*"],
)

jobs: dict[str, asyncio.Queue] = {}


class ResearchRequest(BaseModel):
    topic: str


def _is_transient_error(exc: Exception) -> bool:
    msg = str(exc).upper()
    return any(
        token in msg
        for token in ("503", "429", "UNAVAILABLE", "RESOURCE_EXHAUSTED", "TIMEOUT", "TIMED OUT", "CONNECTION")
    )


async def ask_llm(role: str, prompt: str) -> str:
    """Calls the Google Gemini API with exponential-backoff retries on transient errors."""
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is missing. Set GEMINI_API_KEY in backend/.env or your environment.")

    model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    client = genai.Client(api_key=api_key)
    backoff_seconds = (2, 4, 8)
    last_exc: Exception | None = None

    for attempt, wait in enumerate(backoff_seconds, start=1):
        try:
            response = await client.aio.models.generate_content(
                model=model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=f"You are a {role}.",
                ),
            )
            if not response.text:
                raise RuntimeError(f"Gemini returned no text for the {role} response.")
            return response.text
        except Exception as exc:
            last_exc = exc
            if not _is_transient_error(exc) or attempt == len(backoff_seconds):
                break
            logger.warning(f"Transient Gemini error on {role} (attempt {attempt}/{len(backoff_seconds)}), retrying in {wait}s.")
            await asyncio.sleep(wait)

    if last_exc and _is_transient_error(last_exc):
        raise RuntimeError("The AI service is temporarily busy. Please try again in a moment.")
    raise RuntimeError(f"Unable to generate the {role} response right now. Please try again.")


async def run_agents(job_id: str, topic: str) -> None:
    q = jobs[job_id]

    async def send(event: str, data: dict) -> None:
        await q.put(f"event: {event}\ndata: {json.dumps(data)}\n\n")

    try:
        # 1. Researcher Agent
        await send("agent_update", {"id": "researcher", "status": "running"})
        notes = await ask_llm("Researcher", f"List key facts and trends about: {topic}")
        await send("agent_update", {"id": "researcher", "status": "done"})

        # 2. Analyst Agent
        await send("agent_update", {"id": "analyst", "status": "running"})
        analysis = await ask_llm("Analyst", f"Analyze opportunities and risks from:\n{notes}")
        await send("agent_update", {"id": "analyst", "status": "done"})

        # 3. Writer Agent
        await send("agent_update", {"id": "writer", "status": "running"})
        report = await ask_llm(
            "Report Writer",
            f"Write a clean Markdown report on '{topic}' using:\n{notes}\n\n{analysis}",
        )
        await send("agent_update", {"id": "writer", "status": "done"})
        await send("completed", {"report": report})
    except Exception as e:
        await send("error_event", {"message": str(e) or "Research failed. Check the backend logs."})
    finally:
        await q.put(None)


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/api/research")
async def start_research(req: ResearchRequest):
    topic = req.topic.strip()
    if not topic:
        raise HTTPException(status_code=400, detail="Topic is required")
    job_id = str(uuid.uuid4())
    jobs[job_id] = asyncio.Queue()
    asyncio.create_task(run_agents(job_id, topic))
    return {"job_id": job_id}


@app.get("/api/research/{job_id}/stream")
async def stream_research(job_id: str):
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job not found")

    async def event_stream():
        q = jobs[job_id]
        try:
            while (msg := await q.get()) is not None:
                yield msg
        finally:
            jobs.pop(job_id, None)

    return StreamingResponse(event_stream(), media_type="text/event-stream")
