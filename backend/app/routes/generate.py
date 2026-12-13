"""API routes for code generation, follow-up chat, and SSE streaming."""

from __future__ import annotations

import asyncio
import json
import io
import zipfile
import uuid
import logging

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field
from sse_starlette.sse import EventSourceResponse

from app.services.session_manager import session_manager
from app.services.e2b_service import read_all_files_async
from app.graph.agent import run_agent, run_followup, _sandboxes

logger = logging.getLogger(__name__)
router = APIRouter()


class GenerateRequest(BaseModel):
    prompt: str = Field(..., min_length=1, max_length=10000)
    figma_url: str | None = None
    images: list[str] | None = None  # base64 encoded images
    prd_content: str | None = None  # PRD markdown document content


class GenerateResponse(BaseModel):
    session_id: str


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=10000)
    images: list[str] | None = None


# ─── POST /api/generate ─────────────────────────────────────────────

@router.post("/generate", response_model=GenerateResponse)
async def generate(request: GenerateRequest):
    """Start code generation. Returns a session ID for SSE streaming."""
    session_id = uuid.uuid4().hex[:12]
    session = session_manager.create_session(
        session_id=session_id,
        prompt=request.prompt,
        figma_url=request.figma_url,
        images_b64=request.images,
        prd_content=request.prd_content,
    )

    # Store initial user message in chat history
    session.chat_history.append({
        "role": "user",
        "content": request.prompt,
        "images": request.images or [],
    })

    # Run agent in background task
    async def _run():
        try:
            state = await run_agent(
                prompt=session.prompt,
                figma_url=session.figma_url,
                event_queue=session.event_queue,
                input_images_b64=session.input_images_b64,
                thread_id=session.thread_id,
                prd_content=session.prd_content,
            )
            session.generated_files = state.get("generated_files", {})
            session.preview_url = state.get("preview_url", "") or state.get("frontend_url", "")
            session.sandbox_info = _sandboxes.get(session.thread_id)
            session.current_files = state.get("current_files", {})
            session.status = state.get("status", "error")
            session.error = state.get("error", "")
            session.design_summary_text = state.get("design_summary_text", "")
            session.backend_url = state.get("backend_url", "")
            # Store AI response summary in chat history
            session.chat_history.append({
                "role": "assistant",
                "content": f"Generated {len(session.generated_files)} files",
            })
        except Exception as e:
            logger.exception("Agent run failed")
            session.status = "error"
            session.error = str(e)
            await session.event_queue.put({"event": "error", "data": str(e)})
            await session.event_queue.put({"event": "generation_done", "data": ""})

    session.task = asyncio.create_task(_run())
    return GenerateResponse(session_id=session_id)


# ─── POST /api/chat/{session_id} ────────────────────────────────────

@router.post("/chat/{session_id}")
async def chat(session_id: str, request: ChatRequest):
    """Send a follow-up message for incremental edits."""
    session = session_manager.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    if session.status not in ("ready", "error"):
        raise HTTPException(status_code=409, detail="Generation still in progress")

    # Store user message
    session.chat_history.append({
        "role": "user",
        "content": request.message,
        "images": request.images or [],
    })

    # Run follow-up agent in background
    async def _run_followup():
        try:
            state = await run_followup(
                prompt=request.message,
                event_queue=session.event_queue,
                chat_history=session.chat_history,
                current_files=session.current_files,
                sandbox_info=session.sandbox_info,
                preview_url=session.preview_url,
                thread_id=session.thread_id,
                design_summary_text=session.design_summary_text,
            )
            # Merge changed files into session
            changed = state.get("generated_files", {})
            if changed:
                session.generated_files.update(changed)
                session.current_files.update(changed)
            session.status = state.get("status", "ready")
            session.error = state.get("error", "")
            session.chat_history.append({
                "role": "assistant",
                "content": f"Updated {len(changed)} file(s)",
            })
        except Exception as e:
            logger.exception("Followup failed")
            session.status = "error"
            session.error = str(e)
            await session.event_queue.put({"event": "error", "data": str(e)})
            await session.event_queue.put({"event": "generation_done", "data": ""})

    session.task = asyncio.create_task(_run_followup())
    return {"status": "ok"}


# ─── GET /api/stream/{session_id} ───────────────────────────────────

@router.get("/stream/{session_id}")
async def stream(session_id: str, request: Request):
    """SSE endpoint streaming generation events. Stays open for multi-turn."""
    session = session_manager.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    async def event_generator():
        try:
            while True:
                if await request.is_disconnected():
                    logger.info(f"Client disconnected from SSE: {session_id}")
                    break

                session_manager.heartbeat(session_id)
                try:
                    event = await asyncio.wait_for(session.event_queue.get(), timeout=30)
                except asyncio.TimeoutError:
                    yield {"event": "ping", "data": ""}
                    continue

                yield {"event": event["event"], "data": event["data"]}

                # Only close on explicit "done" (session close), not "generation_done"
                if event["event"] == "done":
                    break
                # On hard error, don't close — let follow-up attempts continue
        except asyncio.CancelledError:
            logger.info(f"SSE stream cancelled: {session_id}")

    return EventSourceResponse(event_generator())


# ─── GET /api/files/{session_id} ────────────────────────────────────

@router.get("/files/{session_id}")
async def list_files(session_id: str):
    """Return the file tree for a session."""
    session = session_manager.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    # Build a simple tree structure
    tree: list[dict] = []
    for path in sorted(session.generated_files.keys()):
        parts = path.split("/")
        tree.append({
            "path": path,
            "name": parts[-1],
            "dir": "/".join(parts[:-1]),
        })

    return JSONResponse(content={"files": tree})


# ─── GET /api/file-content/{session_id} ─────────────────────────────

@router.get("/file-content/{session_id}")
async def get_file_content(session_id: str, path: str):
    """Return the content of a specific generated file."""
    session = session_manager.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    content = session.generated_files.get(path)
    if content is None:
        raise HTTPException(status_code=404, detail="File not found")

    return JSONResponse(content={"path": path, "content": content})


# ─── POST /api/session/{session_id}/close ────────────────────────────

@router.post("/session/{session_id}/close")
async def close_session(session_id: str):
    """Tear down the sandbox for a session."""
    session = session_manager.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    await session_manager.close_session(session_id)
    return {"status": "closed"}


# ─── GET /api/download/{session_id} ─────────────────────────────────

@router.get("/download/{session_id}")
async def download_zip(session_id: str):
    """Download all app files from the live sandbox as a ZIP archive."""
    session = session_manager.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    # Read files from the live sandbox if available, otherwise fall back to generated_files
    if session.sandbox_info and session.sandbox_info.sandbox:
        try:
            all_files = await read_all_files_async(session.sandbox_info.sandbox)
        except Exception as e:
            logger.warning(f"Failed to read from sandbox, using generated files: {e}")
            all_files = session.generated_files
    else:
        all_files = session.generated_files

    if not all_files:
        raise HTTPException(status_code=400, detail="No files to download")

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for path, content in all_files.items():
            zf.writestr(f"app/{path}", content)

    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="vibe-code-{session_id}.zip"'},
    )
