"""In-memory session manager with sandbox lifecycle and auto-cleanup."""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass, field
from typing import Any

from app.config import get_settings
from app.services.e2b_service import cleanup_sandbox, SandboxInfo

logger = logging.getLogger(__name__)


@dataclass
class Session:
    session_id: str
    prompt: str
    figma_url: str | None = None
    event_queue: asyncio.Queue = field(default_factory=asyncio.Queue)
    sandbox_info: SandboxInfo | None = None
    generated_files: dict[str, str] = field(default_factory=dict)
    preview_url: str = ""
    status: str = "pending"
    error: str = ""
    created_at: float = field(default_factory=time.time)
    last_heartbeat: float = field(default_factory=time.time)
    task: asyncio.Task | None = None
    # ── New: chat & multi-turn support ──
    chat_history: list[dict] = field(default_factory=list)
    current_files: dict[str, str] = field(default_factory=dict)
    input_images_b64: list[str] = field(default_factory=list)
    thread_id: str = ""  # LangGraph MemorySaver thread ID (same as session_id)
    design_summary_text: str = ""  # Figma design summary for follow-up context
    prd_content: str = ""  # PRD markdown document content
    backend_url: str = ""  # Backend API URL (for fullstack PRD flow)


class SessionManager:
    def __init__(self):
        self._sessions: dict[str, Session] = {}

    def create_session(self, session_id: str, prompt: str, figma_url: str | None = None,
                       images_b64: list[str] | None = None, prd_content: str | None = None) -> Session:
        session = Session(
            session_id=session_id,
            prompt=prompt,
            figma_url=figma_url,
            input_images_b64=images_b64 or [],
            thread_id=session_id,
            prd_content=prd_content or "",
        )
        self._sessions[session_id] = session
        return session

    def get_session(self, session_id: str) -> Session | None:
        return self._sessions.get(session_id)

    def heartbeat(self, session_id: str) -> None:
        session = self._sessions.get(session_id)
        if session:
            session.last_heartbeat = time.time()

    async def close_session(self, session_id: str) -> None:
        session = self._sessions.pop(session_id, None)
        if session and session.sandbox_info:
            cleanup_sandbox(session.sandbox_info.sandbox)

    async def cleanup_loop(self) -> None:
        """Background task that kills idle sandboxes."""
        settings = get_settings()
        while True:
            await asyncio.sleep(300)  # Check every 5 minutes
            now = time.time()
            stale = [
                sid
                for sid, s in self._sessions.items()
                if (now - s.last_heartbeat) > settings.sandbox_idle_timeout_seconds
            ]
            for sid in stale:
                logger.info(f"Cleaning up idle session: {sid}")
                await self.close_session(sid)

    async def shutdown(self) -> None:
        """Kill all remaining sandboxes on server shutdown."""
        for sid in list(self._sessions.keys()):
            await self.close_session(sid)


session_manager = SessionManager()
