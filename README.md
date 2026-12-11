# AI Research Assistant

A full-stack research assistant built with FastAPI and React. Submit a topic and watch a three-step agent pipeline (Researcher, Analyst, and Writer) run in real time over Server-Sent Events (SSE). The final report is rendered as Markdown.

Set `GEMINI_API_KEY` to generate responses with the Google Gemini API.

## Features

- Real-time agent status updates over SSE
- Markdown research report output
- Demo mode that works without external API credentials
- Google Gemini API integration (`google-genai`)
- Configurable backend URL and CORS origins

## Project layout

```text
backend/
  main.py              FastAPI app and agent pipeline
  requirements.txt     Python dependencies
  .env.example         Backend environment template
frontend/
  src/                 React application and components
  package.json         Frontend scripts and dependencies
  vite.config.js       Vite configuration
```

## Run locally

Requirements: Python 3.10+ and Node.js 20.19+ or 22.12+.

### Backend

```bash
cd backend
python -m venv .venv
# macOS/Linux:
source .venv/bin/activate
# Windows PowerShell:
# .venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Copy `.env.example` to `.env` in the `backend` directory and add your `GEMINI_API_KEY`.

```bash
uvicorn main:app --reload --port 8000
```

The backend health endpoint is available at `http://localhost:8000/health`.

### Frontend

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. By default, the frontend connects to `http://localhost:8000`. To use a different backend URL, set `VITE_API_URL` in `frontend/.env.local` (for example, `VITE_API_URL=https://your-api.example.com`).

## Environment variables

| Variable | Used by | Purpose | Default |
| --- | --- | --- | --- |
| `GEMINI_API_KEY` | Backend | Enables Google Gemini API responses | Required |
| `GEMINI_MODEL` | Backend | Gemini model name | `gemini-3.5-flash-lite` |
| `ALLOWED_ORIGINS` | Backend | Comma-separated allowed browser origins | Local Vite origins |
| `VITE_API_URL` | Frontend | Backend base URL, without a trailing slash | `http://localhost:8000` |

Keep real credentials in local environment files or deployment settings. Do not commit them.

## Deployment

The frontend and backend can be deployed as separate services. Build the frontend with `npm run build` from `frontend` and serve its `dist` directory. Run the backend from `backend` with:

```bash
uvicorn main:app --host 0.0.0.0 --port $PORT
```

## Deploy on Render

**Backend (Web Service)**
- **Root Directory**: `backend`
- **Build Command**: `pip install -r requirements.txt`
- **Start Command**: `uvicorn main:app --host 0.0.0.0 --port $PORT`
- **Environment Variables**: `GEMINI_API_KEY`, `ALLOWED_ORIGINS`, `GEMINI_MODEL` *(optional, defaults to `gemini-3.5-flash-lite`)*, `PYTHON_VERSION` *(optional, e.g. `3.12.0` — also pinned in `backend/runtime.txt`)*

**Frontend (Static Site)**
- **Root Directory**: `frontend`
- **Build Command**: `npm install && npm run build`
- **Publish Directory**: `dist`
- **Environment Variables**: `VITE_API_URL` (your deployed backend Render URL)
