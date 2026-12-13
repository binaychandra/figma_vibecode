# Vibe Code

An AI powered app generator. Describe an app in plain English and the agent generates a React/Vite app with a live preview.

## Requirements

- Node.js and npm
- Python 3.13 or newer
- API credentials for OpenRouter and E2B

The backend also supports optional Tavily web search and Figma design import. Set `TAVILY_API_KEY` and `FIGMA_ACCESS_TOKEN` in `backend/.env` to enable those features.

## Run locally

Open two terminals from the repository root.

### 1. Configure the backend

Create `backend/.env` and add your credentials:

```dotenv
OPENROUTER_API_KEY=your_openrouter_api_key
OPENROUTER_MODEL=deepseek/deepseek-v4.1-flash-1017
E2B_API_KEY=your_e2b_api_key

# Optional integrations
TAVILY_API_KEY=
FIGMA_ACCESS_TOKEN=
```

The backend reads `backend/.env` regardless of the directory you start it from. Do not commit real credentials.

### 2. Start the backend

```bash
cd backend
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

The API health check is available at http://localhost:8000/health and the interactive API docs at http://localhost:8000/docs.

### 3. Start the frontend

In a second terminal, from the repository root:

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:3000. Keep both servers running while using the app. Next.js proxies `/api/*` requests to FastAPI on port 8000.

## Production: serve the frontend from FastAPI

Build the static Next.js app, then run FastAPI. FastAPI serves the exported site at `/` and the API at `/api/*` from the same origin and port:

```bash
cd frontend
npm ci
npm run build

cd ../backend
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Open http://localhost:8000. Build output is written to `frontend/out`; rebuild it after frontend changes.

## Useful commands

Run these from `frontend/`:

```bash
npm run build   # production build
npm run lint    # lint the frontend
```

## Project layout

- `frontend/` — Next.js 15 app, UI and live workspace
- `backend/` — FastAPI API, LangGraph agent and E2B integration
- `backend/app/notebook/` — experiments and design notes
