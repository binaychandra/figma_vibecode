import asyncio
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.config import get_settings
from app.routes.generate import router as generate_router
from app.services.session_manager import session_manager

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup / shutdown lifecycle."""
    logger.info("Starting Vibe Code backend...")
    cleanup_task = asyncio.create_task(session_manager.cleanup_loop())
    yield
    logger.info("Shutting down — cleaning up sandboxes...")
    cleanup_task.cancel()
    await session_manager.shutdown()


app = FastAPI(
    title="Vibe Code API",
    version="0.1.0",
    lifespan=lifespan,
)

settings = get_settings()

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_url, "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(generate_router, prefix="/api")


@app.get("/health")
async def health():
    return {"status": "ok"}


frontend_build = Path(__file__).resolve().parents[2] / "frontend" / "out"
if frontend_build.is_dir():
    app.mount(
        "/",
        StaticFiles(directory=frontend_build, html=True),
        name="frontend",
    )
