"""LangGraph agent: orchestrates 3 input flows, thinking narration, code gen, and sandbox deployment."""

from __future__ import annotations

import asyncio
import json
import logging
import re
import time
from typing import TypedDict, Any, Literal

from langchain_core.runnables import RunnableConfig
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver

from app.graph.tools import (
    extract_figma_key,
    fetch_figma_data,
    fetch_figma_images,
    extract_design_context,
)
from app.services.llm_service import (
    generate_code_streaming,
    parse_generated_files,
    summarize_design_context,
    analyze_image,
    generate_thinking_narration,
    generate_patch_streaming,
    generate_summary,
    generate_backend_streaming,
    generate_frontend_fullstack_streaming,
)
from app.services.e2b_service import (
    create_sandbox,
    write_files_async,
    run_command_async,
    start_dev_server_async,
    patch_vite_config_async,
    SandboxInfo,
    upload_db_to_sandbox_async,
    deploy_backend_to_sandbox_async,
    wait_for_backend_health_async,
    patch_vite_config_with_proxy_async,
)
from app.services.verify_service import (
    ts_check_imports,
    deterministic_fix_imports,
    auto_fix_type_imports,
    _repair_frontend_llm,
    tsc_repair_loop,
    vite_build_repair_loop,
    _runtime_health_check,
    _read_sandbox_file,
)

logger = logging.getLogger(__name__)


# ─── Non-serializable registry ───────────────────────────────────────
# event_queue and sandbox_info are not msgpack-serializable, so we keep
# them outside the LangGraph state and look them up by thread_id.

_queues: dict[str, asyncio.Queue] = {}
_sandboxes: dict[str, SandboxInfo] = {}
_start_times: dict[str, float] = {}


def _register(thread_id: str, q: asyncio.Queue, sbox: SandboxInfo | None = None) -> None:
    _queues[thread_id] = q
    if sbox is not None:
        _sandboxes[thread_id] = sbox
    if thread_id not in _start_times:
        _start_times[thread_id] = time.time()


def _get_queue(config: RunnableConfig) -> asyncio.Queue:
    tid = config["configurable"]["thread_id"]  # type: ignore[index]
    return _queues[tid]


def _get_sandbox(config: RunnableConfig) -> SandboxInfo | None:
    tid = config["configurable"]["thread_id"]  # type: ignore[index]
    return _sandboxes.get(tid)


def _set_sandbox(config: RunnableConfig, sbox: SandboxInfo) -> None:
    tid = config["configurable"]["thread_id"]  # type: ignore[index]
    _sandboxes[tid] = sbox


def _cleanup_registry(thread_id: str) -> None:
    _queues.pop(thread_id, None)
    _sandboxes.pop(thread_id, None)
    _start_times.pop(thread_id, None)


# ─── Graph State ─────────────────────────────────────────────────────

class AgentState(TypedDict, total=False):
    user_prompt: str
    figma_url: str | None
    input_images_b64: list[str]       # user-uploaded screenshot base64 strings
    context: str                       # Figma design tree text
    figma_images_b64: list[dict]       # Figma frame screenshots [{node_id, b64}]
    design_summary_text: str           # LLM-generated Figma summary
    image_analysis_text: str           # LLM-generated image analysis
    raw_llm_output: str
    generated_files: dict[str, str]
    dependencies: list[str]
    preview_url: str
    chat_history: list[dict]
    current_files: dict[str, str]      # latest sandbox file state
    status: str
    error: str
    flow_type: str                     # "prompt_only" | "prompt_image" | "prompt_figma" | "prompt_figma_prd"
    is_followup: bool
    retry_count: int
    # ── Fullstack PRD fields ──
    prd_content: str                   # PRD markdown document content
    backend_files: dict[str, str]      # generated FastAPI backend files
    frontend_files: dict[str, str]     # generated React frontend files
    backend_url: str                   # backend API URL
    frontend_url: str                  # frontend preview URL
    verify_remaining_issues: list[str] # issues found by verify_and_repair
    verify_attempts: int               # number of verify attempts


def initial_state(
    prompt: str,
    figma_url: str | None = None,
    input_images_b64: list[str] | None = None,
    chat_history: list[dict] | None = None,
    current_files: dict[str, str] | None = None,
    preview_url: str = "",
    is_followup: bool = False,
    design_summary_text: str = "",
    prd_content: str = "",
) -> AgentState:
    return AgentState(
        user_prompt=prompt,
        figma_url=figma_url,
        input_images_b64=input_images_b64 or [],
        context="",
        figma_images_b64=[],
        design_summary_text=design_summary_text,
        image_analysis_text="",
        raw_llm_output="",
        generated_files={},
        dependencies=[],
        preview_url=preview_url,
        chat_history=chat_history or [],
        current_files=current_files or {},
        status="starting",
        error="",
        flow_type="prompt_only",
        is_followup=is_followup,
        retry_count=0,
        prd_content=prd_content,
        backend_files={},
        frontend_files={},
        backend_url="",
        frontend_url="",
        verify_remaining_issues=[],
        verify_attempts=0,
    )


# ─── Helpers ─────────────────────────────────────────────────────────

_PRE_INSTALLED = {
    "react", "react-dom", "typescript", "tailwindcss",
    "@tailwindcss/vite", "lucide-react", "react-router-dom",
    "@vitejs/plugin-react", "vite",
}

_IMPORT_RE = re.compile(
    r"""(?:import|export)\s+"""
    r"""(?:[\s\S]*?)\s+from\s+"""
    r"""['"]([^.'"/@][^'"]*)['"]"""
)


def scan_missing_deps(files: dict[str, str], declared_deps: list[str]) -> list[str]:
    declared_names = set()
    for d in declared_deps:
        declared_names.add(d.split("@")[0] if not d.startswith("@") else "@" + d[1:].split("@")[0])
    imported: set[str] = set()
    for path, content in files.items():
        if not path.endswith((".ts", ".tsx", ".js", ".jsx")):
            continue
        for match in _IMPORT_RE.finditer(content):
            specifier = match.group(1)
            if specifier.startswith("@"):
                parts = specifier.split("/")
                pkg = "/".join(parts[:2]) if len(parts) >= 2 else specifier
            else:
                pkg = specifier.split("/")[0]
            imported.add(pkg)
    return sorted(imported - _PRE_INSTALLED - declared_names)


async def _emit(q: asyncio.Queue, event: str, data: Any = "") -> None:
    await q.put({"event": event, "data": data})


def _elapsed(config: RunnableConfig) -> float:
    tid = config["configurable"]["thread_id"]
    return round(time.time() - _start_times.get(tid, time.time()), 1)


async def _emit_step(
    q: asyncio.Queue, config: RunnableConfig,
    step_id: str, label: str, status: str, description: str | None = None,
) -> None:
    payload: dict[str, Any] = {"id": step_id, "label": label, "status": status, "elapsed": _elapsed(config)}
    if description:
        payload["description"] = description
    await _emit(q, "step", json.dumps(payload))


# ─── Graph Nodes ─────────────────────────────────────────────────────

async def detect_flow(state: AgentState, config: RunnableConfig) -> dict:
    """Determine which input flow to use based on available inputs."""
    q = _get_queue(config)
    # Reset start time for this generation
    tid = config["configurable"]["thread_id"]
    _start_times[tid] = time.time()
    await _emit_step(q, config, "detect_flow", "Analyzing input", "running")
    await _emit(q, "message_start", "")

    if state.get("figma_url") and state.get("prd_content"):
        flow = "prompt_figma_prd"
    elif state.get("figma_url"):
        flow = "prompt_figma"
    elif state.get("input_images_b64"):
        flow = "prompt_image"
    else:
        flow = "prompt_only"

    flow_labels = {
        "prompt_figma_prd": "Figma + PRD fullstack detected",
        "prompt_figma": "Figma design detected",
        "prompt_image": "Image input detected",
        "prompt_only": "Prompt-only flow",
    }
    await _emit_step(q, config, "detect_flow", "Analyzing input", "done", flow_labels.get(flow, flow))
    return {"flow_type": flow}


async def gather_figma_context(state: AgentState, config: RunnableConfig) -> dict:
    """Fetch Figma file data + screenshots."""
    q = _get_queue(config)
    await _emit_step(q, config, "gather_figma", "Fetching Figma design", "running")
    await _emit(q, "status", "Fetching Figma design...")

    context = ""
    images: list[dict] = []

    file_key, node_id = extract_figma_key(state["figma_url"])
    if file_key:
        target_node_ids = [node_id] if node_id else None
        try:
            figma_data = await asyncio.to_thread(fetch_figma_data, file_key, target_node_ids)
            summary = extract_design_context(figma_data["document"])
            context = summary
            images = await asyncio.to_thread(fetch_figma_images, file_key, figma_data, target_node_ids)
        except Exception as e:
            await _emit(q, "log", f"Figma fetch failed: {e}")

    desc = f"Retrieved {len(images)} frame(s)" if images else "Fetched design tree"
    await _emit_step(q, config, "gather_figma", "Fetching Figma design", "done", desc)
    return {"context": context, "figma_images_b64": images}


async def summarize_design(state: AgentState, config: RunnableConfig) -> dict:
    """LLM-summarize the Figma design tree and emit as thinking + collapsible card."""
    q = _get_queue(config)
    await _emit_step(q, config, "summarize_design", "Analyzing design", "running")

    summary_text = ""
    raw_tree = state.get("context", "")

    if raw_tree:
        async for token in summarize_design_context(raw_tree):
            summary_text += token
            await _emit(q, "thinking", json.dumps({"token": token, "step_id": "summarize_design"}))

        await _emit(q, "design_summary", json.dumps({
            "summary": summary_text,
            "raw_tree": raw_tree[:5000],
        }))

    await _emit_step(q, config, "summarize_design", "Analyzing design", "done", "Design analysis complete")
    return {"design_summary_text": summary_text}


async def analyze_image_node(state: AgentState, config: RunnableConfig) -> dict:
    """GPT-5.3 vision on user-uploaded screenshots."""
    q = _get_queue(config)
    await _emit_step(q, config, "analyze_image", "Analyzing uploaded image", "running")

    analysis_text = ""
    images = state.get("input_images_b64", [])

    if images:
        async for token in analyze_image(images[0], state["user_prompt"]):
            analysis_text += token
            await _emit(q, "thinking", json.dumps({"token": token, "step_id": "analyze_image"}))

        await _emit(q, "image_analysis", json.dumps({
            "summary": analysis_text,
            "details": f"Analyzed {len(images)} image(s)",
        }))

    await _emit_step(q, config, "analyze_image", "Analyzing uploaded image", "done", f"Analyzed {len(images)} image(s)")
    return {"image_analysis_text": analysis_text, "context": analysis_text}


async def narrate_thinking(state: AgentState, config: RunnableConfig) -> dict:
    """Brief AI narration of the approach for prompt-only flow."""
    q = _get_queue(config)
    # Reset start time for follow-up flows (narrate_thinking is first node in follow-up)
    if state.get("is_followup"):
        tid = config["configurable"]["thread_id"]
        _start_times[tid] = time.time()
        await _emit(q, "message_start", "")
    print(f"[DEBUG][narrate_thinking] is_followup={state.get('is_followup')} | prompt={state.get('user_prompt', '')[:80]!r} | design_summary_text_len={len(state.get('design_summary_text', ''))} | context_len={len(state.get('context', ''))}")
    await _emit_step(q, config, "narrate", "Planning approach", "running")

    narration = ""
    context = state.get("context", "") or state.get("design_summary_text", "")
    async for token in generate_thinking_narration(state["user_prompt"], context):
        narration += token
        await _emit(q, "thinking", json.dumps({"token": token, "step_id": "narrate"}))

    await _emit_step(q, config, "narrate", "Planning approach", "done")
    return {}


async def generate_code_node(state: AgentState, config: RunnableConfig) -> dict:
    """Main code generation with GPT-5.3."""
    q = _get_queue(config)
    await _emit_step(q, config, "generate_code", "Generating code", "running")
    await _emit(q, "status", "Generating code...")

    # Build vision images from Figma screenshots + user images
    vision_images: list[dict] | None = None
    figma_imgs = state.get("figma_images_b64", [])
    user_imgs = state.get("input_images_b64", [])
    if figma_imgs:
        vision_images = figma_imgs
    elif user_imgs:
        vision_images = [{"node_id": f"user_{i}", "b64": img} for i, img in enumerate(user_imgs)]

    full_response = ""
    async for token in generate_code_streaming(
        prompt=state["user_prompt"],
        context=state.get("context", ""),
        images_b64=vision_images,
    ):
        full_response += token
        await _emit(q, "token", token)

    await _emit_step(q, config, "generate_code", "Generating code", "done", "Code generation complete")
    return {"raw_llm_output": full_response}


async def validate_output(state: AgentState, config: RunnableConfig) -> dict:
    """Parse LLM JSON output. Set error if parse fails."""
    q = _get_queue(config)
    await _emit_step(q, config, "validate", "Validating output", "running")

    try:
        files, deps = parse_generated_files(state["raw_llm_output"])
        for path, content in files.items():
            await _emit(q, "file", json.dumps({"path": path, "content": content}))
        desc = f"Validated {len(files)} file(s)"
        await _emit_step(q, config, "validate", "Validating output", "done", desc)
        return {"generated_files": files, "dependencies": deps, "error": ""}
    except (json.JSONDecodeError, KeyError) as e:
        retry = state.get("retry_count", 0)
        await _emit(q, "log", f"Parse failed (attempt {retry + 1}): {e}")
        await _emit_step(q, config, "validate", "Validating output", "error", f"Parse failed: {e}")
        return {"error": f"JSON parse failed: {e}", "retry_count": retry + 1}


def route_after_validate(state: AgentState) -> str:
    """Conditional edge after validate_output."""
    if not state.get("error"):
        return "deploy_sandbox" if not state.get("is_followup") else "apply_patch"
    if state.get("retry_count", 0) <= 1:
        return "generate_code" if not state.get("is_followup") else "generate_patch"
    return END


async def deploy_sandbox(state: AgentState, config: RunnableConfig) -> dict:
    """Create E2B sandbox, write files, install deps, start dev server."""
    q = _get_queue(config)
    await _emit_step(q, config, "deploy", "Deploying sandbox", "running")
    await _emit(q, "status", "Creating sandbox...")

    try:
        sandbox_info = await create_sandbox()
        await write_files_async(sandbox_info.sandbox, state["generated_files"])

        # Scan for missing deps
        extra = scan_missing_deps(state["generated_files"], state["dependencies"])
        all_deps = state["dependencies"] + extra

        if all_deps:
            deps_str = " ".join(all_deps)
            await _emit(q, "log", f"Installing: {deps_str}")
            result = await run_command_async(sandbox_info.sandbox, f"npm install {deps_str}")
            if result.stderr:
                await _emit(q, "log", f"WARN: {result.stderr[-300:]}")

        await patch_vite_config_async(sandbox_info.sandbox)
        preview_url = await start_dev_server_async(sandbox_info.sandbox)
        sandbox_info.preview_url = preview_url

        await _emit(q, "preview", json.dumps({"url": preview_url}))
        await _emit_step(q, config, "deploy", "Deploying sandbox", "done", "Sandbox live")

        # Store sandbox in registry (not in state — it's not serializable)
        _set_sandbox(config, sandbox_info)

        return {
            "preview_url": preview_url,
            "current_files": dict(state["generated_files"]),
            "status": "ready",
        }
    except Exception as e:
        await _emit(q, "error", f"Sandbox deployment failed: {e}")
        await _emit_step(q, config, "deploy", "Deploying sandbox", "error", str(e))
        return {"error": str(e), "status": "error"}


# ─── Follow-up nodes ─────────────────────────────────────────────────

# ─── Fullstack PRD Nodes ─────────────────────────────────────────────

MAX_VERIFY_RETRIES = 2


async def generate_backend_node(state: AgentState, config: RunnableConfig) -> dict:
    """Generate FastAPI backend from PRD content."""
    q = _get_queue(config)
    await _emit_step(q, config, "generate_backend", "Generating FastAPI backend", "running")
    await _emit(q, "status", "Generating backend code...")

    prd_content = state.get("prd_content", "")
    if not prd_content:
        await _emit_step(q, config, "generate_backend", "Generating FastAPI backend", "done", "No PRD — skipped")
        return {}

    full_response = ""
    async for token in generate_backend_streaming(prd_content):
        full_response += token
        await _emit(q, "token", token)

    try:
        files, _ = parse_generated_files(full_response)
        for path in files:
            logger.info(f"Backend file: {path} ({len(files[path]):,} chars)")
        await _emit_step(q, config, "generate_backend", "Generating FastAPI backend", "done",
                         f"Generated {len(files)} backend files")
        return {"backend_files": files, "status": "backend_generated"}
    except (json.JSONDecodeError, KeyError) as e:
        err = f"Failed to parse backend LLM output: {e}"
        logger.error(err)
        await _emit_step(q, config, "generate_backend", "Generating FastAPI backend", "error", err)
        return {"error": err, "status": "error"}


async def generate_frontend_fullstack_node(state: AgentState, config: RunnableConfig) -> dict:
    """Generate frontend with fullstack awareness (API contract, types, proxy)."""
    q = _get_queue(config)
    await _emit_step(q, config, "generate_frontend", "Generating React frontend", "running")
    await _emit(q, "status", "Generating frontend code...")

    # Build vision images from Figma screenshots
    figma_imgs = state.get("figma_images_b64", [])
    vision_images = figma_imgs[:4] if figma_imgs else None

    full_response = ""
    context = state.get("design_summary_text", "") or state.get("context", "")

    async for token in generate_frontend_fullstack_streaming(
        prompt=state["user_prompt"],
        context=context,
        images_b64=vision_images,
        prd_content=state.get("prd_content", ""),
    ):
        full_response += token
        await _emit(q, "token", token)

    if len(full_response) < 200:
        # Retry without images (text-only fallback)
        logger.warning("Frontend response too short, retrying text-only...")
        full_response = ""
        async for token in generate_frontend_fullstack_streaming(
            prompt=state["user_prompt"],
            context=context,
            images_b64=None,
            prd_content=state.get("prd_content", ""),
        ):
            full_response += token
            await _emit(q, "token", token)

    try:
        files, deps = parse_generated_files(full_response)
        for path, content in files.items():
            await _emit(q, "file", json.dumps({"path": path, "content": content}))
        await _emit_step(q, config, "generate_frontend", "Generating React frontend", "done",
                         f"Generated {len(files)} frontend files")
        return {"frontend_files": files, "dependencies": deps, "status": "frontend_generated"}
    except (json.JSONDecodeError, KeyError) as e:
        err = f"Failed to parse frontend LLM output: {e}"
        logger.error(err)
        await _emit_step(q, config, "generate_frontend", "Generating React frontend", "error", err)
        return {"error": err, "status": "error"}


async def verify_and_repair_node(state: AgentState, config: RunnableConfig) -> dict:
    """Static analysis + deterministic auto-fix + LLM repair for frontend files."""
    q = _get_queue(config)
    await _emit_step(q, config, "verify", "Verifying frontend code", "running")

    if state.get("error") or not state.get("frontend_files"):
        await _emit_step(q, config, "verify", "Verifying frontend code", "done", "Skipped")
        return {
            "verify_remaining_issues": [],
            "verify_attempts": state.get("verify_attempts", 0) + 1,
        }

    frontend_files = dict(state["frontend_files"])
    attempt = state.get("verify_attempts", 0) + 1

    # Layer 1: Deterministic auto-fix
    frontend_files, d_fixes = deterministic_fix_imports(frontend_files)
    if d_fixes:
        logger.info(f"Applied {len(d_fixes)} deterministic fix(es)")

    # Layer 1b: Convert type imports
    frontend_files, t_fixes = auto_fix_type_imports(frontend_files)
    if t_fixes:
        logger.info(f"Applied {len(t_fixes)} type-import conversion(s)")

    # Check remaining issues
    issues = ts_check_imports(frontend_files)

    if not issues:
        total_fixes = len(d_fixes) + len(t_fixes)
        desc = f"Clean (after {total_fixes} auto-fix(es))" if total_fixes else "Clean"
        await _emit_step(q, config, "verify", "Verifying frontend code", "done", desc)
        return {
            "frontend_files": frontend_files,
            "verify_remaining_issues": [],
            "verify_attempts": attempt,
            "status": "verified",
        }

    logger.info(f"{len(issues)} issue(s) remain after deterministic fix")

    # Layer 2: LLM repair fallback
    fixed = await _repair_frontend_llm(issues, frontend_files)
    if fixed:
        frontend_files.update(fixed)
        # Re-run deterministic fix on LLM output
        frontend_files, d_fixes2 = deterministic_fix_imports(frontend_files)
        frontend_files, t_fixes2 = auto_fix_type_imports(frontend_files)

    remaining = ts_check_imports(frontend_files)
    desc = f"{len(remaining)} issue(s) remain" if remaining else "All issues resolved"
    await _emit_step(q, config, "verify", "Verifying frontend code", "done", desc)

    return {
        "frontend_files": frontend_files,
        "verify_remaining_issues": remaining,
        "verify_attempts": attempt,
        "status": "verified",
    }


def should_retry_verification(state: AgentState) -> str:
    """Conditional edge after verify_and_repair."""
    if state.get("error"):
        return "deploy_fullstack"
    remaining = state.get("verify_remaining_issues", [])
    attempts = state.get("verify_attempts", 0)
    if remaining and attempts < MAX_VERIFY_RETRIES:
        return "generate_frontend_fullstack"
    return "deploy_fullstack"


async def deploy_fullstack_node(state: AgentState, config: RunnableConfig) -> dict:
    """Create sandbox, deploy backend + frontend, run multi-pass verification."""
    q = _get_queue(config)
    await _emit_step(q, config, "deploy", "Deploying fullstack app", "running")
    await _emit(q, "status", "Creating sandbox...")

    try:
        # 1. Create sandbox + Vite scaffold
        sandbox_info = await create_sandbox()
        sandbox = sandbox_info.sandbox

        # 2. Upload courses.db
        await _emit(q, "status", "Uploading database...")
        await upload_db_to_sandbox_async(sandbox)

        # 3. Deploy FastAPI backend
        backend_files = state.get("backend_files", {})
        if backend_files:
            await _emit(q, "status", "Deploying backend...")
            await deploy_backend_to_sandbox_async(sandbox, backend_files)

            # 4. Wait for backend health
            await _emit(q, "status", "Waiting for backend to start...")
            healthy = await wait_for_backend_health_async(sandbox, 40)
            if not healthy:
                logger.warning("Backend health check timed out -- continuing")

        backend_url = f"https://{sandbox.get_host(8000)}"
        await _emit(q, "backend_preview", json.dumps({"url": backend_url}))

        # 5. Write frontend files
        frontend_files = dict(state.get("frontend_files", {}))
        await _emit(q, "status", "Writing frontend files...")
        await write_files_async(sandbox, frontend_files)

        # 5b. Auto-detect + install missing npm deps
        extra = scan_missing_deps(frontend_files, state.get("dependencies", []))
        all_deps = list(state.get("dependencies", [])) + extra
        if all_deps:
            deps_str = " ".join(all_deps)
            await _emit(q, "status", f"Installing: {deps_str}")
            await run_command_async(sandbox, f"npm install {deps_str}")

        # 5c. Patch vite.config.ts with /api proxy
        await _emit(q, "status", "Configuring Vite proxy...")
        await patch_vite_config_with_proxy_async(sandbox)

        # 6. tsc --noEmit check + repair
        await _emit(q, "status", "TypeScript compile verification...")
        frontend_files = await tsc_repair_loop(sandbox, frontend_files, max_passes=2)

        # 6b. Vite build check (catches esbuild errors)
        await _emit(q, "status", "Vite build verification...")
        frontend_files = await vite_build_repair_loop(sandbox, frontend_files, max_passes=2)

        # 7. Start Vite
        await _emit(q, "status", "Starting dev server...")
        frontend_url = await start_dev_server_async(sandbox)
        sandbox_info.preview_url = frontend_url

        # 8. Runtime health check
        await _emit(q, "status", "Runtime health check...")
        import time as _time
        await asyncio.to_thread(_time.sleep, 4)
        rt_healthy, rt_issues = await asyncio.to_thread(_runtime_health_check, sandbox)
        if not rt_healthy:
            logger.warning(f"Runtime issues: {rt_issues}")
            # One more deterministic fix cycle
            sandbox_files: dict[str, str] = {}
            for p in frontend_files:
                c = await asyncio.to_thread(_read_sandbox_file, sandbox, f"/home/user/app/{p}")
                if c:
                    sandbox_files[p] = c
            if sandbox_files:
                sandbox_files, d_fixes = deterministic_fix_imports(sandbox_files)
                sandbox_files, t_fixes = auto_fix_type_imports(sandbox_files)
                if d_fixes or t_fixes:
                    for p, content in sandbox_files.items():
                        if frontend_files.get(p) != content:
                            await asyncio.to_thread(sandbox.files.write, f"/home/user/app/{p}", content)
                            frontend_files[p] = content
                    await asyncio.to_thread(_time.sleep, 3)

        await _emit(q, "preview", json.dumps({"url": frontend_url}))
        await _emit_step(q, config, "deploy", "Deploying fullstack app", "done", "Fullstack app live")

        _set_sandbox(config, sandbox_info)

        # Merge all files for session tracking
        all_generated = {}
        all_generated.update({f"backend/{k}": v for k, v in backend_files.items()})
        all_generated.update(frontend_files)

        return {
            "backend_url": backend_url,
            "frontend_url": frontend_url,
            "preview_url": frontend_url,
            "frontend_files": frontend_files,
            "generated_files": all_generated,
            "current_files": all_generated,
            "status": "ready",
        }
    except Exception as e:
        logger.exception("Fullstack deploy failed")
        await _emit(q, "error", f"Deployment failed: {e}")
        await _emit_step(q, config, "deploy", "Deploying fullstack app", "error", str(e))
        return {"error": str(e), "status": "error"}


# ─── Follow-up nodes ─────────────────────────────────────────────────

async def generate_patch(state: AgentState, config: RunnableConfig) -> dict:
    """Generate incremental code changes for follow-up edits."""
    q = _get_queue(config)
    await _emit_step(q, config, "generate_patch", "Generating changes", "running")
    await _emit(q, "status", "Generating changes...")
    print(f"[DEBUG][generate_patch] prompt={state.get('user_prompt', '')[:80]!r}")
    print(f"[DEBUG][generate_patch] current_files={list(state.get('current_files', {}).keys())}")
    print(f"[DEBUG][generate_patch] chat_history_len={len(state.get('chat_history', []))} | design_summary_text_len={len(state.get('design_summary_text', ''))}")

    full_response = ""
    async for token in generate_patch_streaming(
        chat_history=state.get("chat_history", []),
        current_files=state.get("current_files", {}),
        instruction=state["user_prompt"],
        design_summary=state.get("design_summary_text", ""),
    ):
        full_response += token
        await _emit(q, "token", token)

    print(f"[DEBUG][generate_patch] raw_llm_output_len={len(full_response)} | preview={full_response[:120]!r}")
    await _emit_step(q, config, "generate_patch", "Generating changes", "done", "Changes generated")
    return {"raw_llm_output": full_response}


async def apply_patch(state: AgentState, config: RunnableConfig) -> dict:
    """Write changed files to existing sandbox, let HMR refresh."""
    q = _get_queue(config)
    await _emit_step(q, config, "apply_patch", "Applying changes", "running")
    print(f"[DEBUG][apply_patch] generated_files={list(state.get('generated_files', {}).keys())} | preview_url={state.get('preview_url', '')}")

    sandbox_info = _get_sandbox(config)
    print(f"[DEBUG][apply_patch] sandbox_info present={sandbox_info is not None} | sandbox obj present={bool(sandbox_info and sandbox_info.sandbox)}")
    if not sandbox_info or not sandbox_info.sandbox:
        await _emit(q, "error", "No sandbox available for patching")
        return {"error": "No sandbox", "status": "error"}

    changed_files = state.get("generated_files", {})
    print(f"[DEBUG][apply_patch] changed_files count={len(changed_files)} | files={list(changed_files.keys())}")
    if not changed_files:
        await _emit(q, "error", "No changed files to apply")
        return {"error": "No changed files", "status": "error"}

    try:
        await write_files_async(sandbox_info.sandbox, changed_files)

        # Scan and install new deps
        all_existing_deps = list(state.get("current_files", {}).keys())  # rough proxy
        extra = scan_missing_deps(changed_files, state.get("dependencies", []))
        if extra:
            deps_str = " ".join(extra)
            await _emit(q, "log", f"Installing new deps: {deps_str}")
            await run_command_async(sandbox_info.sandbox, f"npm install {deps_str}")

        # Merge changed files into current_files
        updated_files = dict(state.get("current_files", {}))
        updated_files.update(changed_files)
        print(f"[DEBUG][apply_patch] merged current_files count={len(updated_files)} | newly patched files={list(changed_files.keys())}")

        await _emit(q, "preview", json.dumps({"url": state.get("preview_url", "")}))
        await _emit_step(q, config, "apply_patch", "Applying changes", "done", f"Updated {len(changed_files)} file(s)")

        return {"current_files": updated_files, "status": "ready"}
    except Exception as e:
        await _emit(q, "error", f"Patch failed: {e}")
        await _emit_step(q, config, "apply_patch", "Applying changes", "error", str(e))
        return {"error": str(e), "status": "error"}


# ─── Graph Construction ──────────────────────────────────────────────


async def summarize_generation(state: AgentState, config: RunnableConfig) -> dict:
    """Generate a brief LLM summary of what was built/changed."""
    q = _get_queue(config)
    await _emit_step(q, config, "summarize", "Generating summary", "running")

    try:
        files = state.get("generated_files", {})
        summary_text = await generate_summary(
            prompt=state["user_prompt"],
            files=files,
            is_followup=state.get("is_followup", False),
        )
        await _emit(q, "summary", json.dumps({"text": summary_text}))
        await _emit_step(q, config, "summarize", "Generating summary", "done", "Summary ready")
    except Exception as e:
        logger.warning(f"Summary generation failed: {e}")
        await _emit_step(q, config, "summarize", "Generating summary", "error", str(e))

    return {}

memory = MemorySaver()


def _build_initial_graph() -> StateGraph:
    """Build the initial generation graph (first prompt)."""
    g = StateGraph(AgentState)

    g.add_node("detect_flow", detect_flow)
    g.add_node("gather_figma_context", gather_figma_context)
    g.add_node("summarize_design", summarize_design)
    g.add_node("analyze_image", analyze_image_node)
    g.add_node("narrate_thinking", narrate_thinking)
    g.add_node("generate_code", generate_code_node)
    g.add_node("validate_output", validate_output)
    g.add_node("deploy_sandbox", deploy_sandbox)
    g.add_node("summarize_generation", summarize_generation)
    # Fullstack PRD nodes
    g.add_node("generate_backend", generate_backend_node)
    g.add_node("generate_frontend_fullstack", generate_frontend_fullstack_node)
    g.add_node("verify_and_repair", verify_and_repair_node)
    g.add_node("deploy_fullstack", deploy_fullstack_node)

    g.add_edge(START, "detect_flow")

    def route_after_detect(state: AgentState) -> str:
        ft = state.get("flow_type", "prompt_only")
        if ft == "prompt_figma_prd":
            return "gather_figma_context_prd"
        elif ft == "prompt_figma":
            return "gather_figma_context"
        elif ft == "prompt_image":
            return "analyze_image"
        return "narrate_thinking"

    g.add_conditional_edges("detect_flow", route_after_detect, {
        "gather_figma_context_prd": "gather_figma_context",
        "gather_figma_context": "gather_figma_context",
        "analyze_image": "analyze_image",
        "narrate_thinking": "narrate_thinking",
    })

    # Existing flows
    g.add_edge("analyze_image", "generate_code")
    g.add_edge("narrate_thinking", "generate_code")
    g.add_edge("generate_code", "validate_output")

    g.add_conditional_edges("validate_output", route_after_validate, {
        "deploy_sandbox": "deploy_sandbox",
        "generate_code": "generate_code",
        END: END,
    })

    g.add_edge("deploy_sandbox", "summarize_generation")
    g.add_edge("summarize_generation", END)

    # Route after gather_figma_context: either to PRD flow or regular flow
    def route_after_figma_context(state: AgentState) -> str:
        if state.get("flow_type") == "prompt_figma_prd":
            return "summarize_design_prd"
        return "summarize_design_regular"

    g.add_conditional_edges("gather_figma_context", route_after_figma_context, {
        "summarize_design_prd": "summarize_design",
        "summarize_design_regular": "summarize_design",
    })

    # Route after summarize_design: either PRD flow or regular code gen
    def route_after_summarize(state: AgentState) -> str:
        if state.get("flow_type") == "prompt_figma_prd":
            return "generate_backend"
        return "generate_code"

    g.add_conditional_edges("summarize_design", route_after_summarize, {
        "generate_backend": "generate_backend",
        "generate_code": "generate_code",
    })

    # Fullstack PRD flow edges
    g.add_edge("generate_backend", "generate_frontend_fullstack")
    g.add_edge("generate_frontend_fullstack", "verify_and_repair")

    g.add_conditional_edges("verify_and_repair", should_retry_verification, {
        "generate_frontend_fullstack": "generate_frontend_fullstack",
        "deploy_fullstack": "deploy_fullstack",
    })

    g.add_edge("deploy_fullstack", "summarize_generation")

    return g


def _build_followup_graph() -> StateGraph:
    """Build the follow-up graph (iterative edits)."""
    g = StateGraph(AgentState)

    g.add_node("narrate_thinking", narrate_thinking)
    g.add_node("generate_patch", generate_patch)
    g.add_node("validate_output", validate_output)
    g.add_node("apply_patch", apply_patch)
    g.add_node("summarize_generation", summarize_generation)

    g.add_edge(START, "narrate_thinking")
    g.add_edge("narrate_thinking", "generate_patch")
    g.add_edge("generate_patch", "validate_output")

    g.add_conditional_edges("validate_output", route_after_validate, {
        "apply_patch": "apply_patch",
        "generate_patch": "generate_patch",
        END: END,
    })

    g.add_edge("apply_patch", "summarize_generation")
    g.add_edge("summarize_generation", END)
    return g


# Compile graphs once at module level
initial_graph = _build_initial_graph().compile(checkpointer=memory)
followup_graph = _build_followup_graph().compile(checkpointer=memory)


# ─── Entry Points ────────────────────────────────────────────────────

async def run_agent(
    prompt: str,
    figma_url: str | None,
    event_queue: asyncio.Queue,
    input_images_b64: list[str] | None = None,
    thread_id: str = "default",
    prd_content: str = "",
) -> AgentState:
    """Execute the initial agent pipeline."""
    _register(thread_id, event_queue)

    state = initial_state(
        prompt=prompt,
        figma_url=figma_url,
        input_images_b64=input_images_b64,
        prd_content=prd_content,
    )

    config = {"configurable": {"thread_id": thread_id}}
    try:
        result = await initial_graph.ainvoke(state, config=config)
    except Exception as e:
        logger.exception("Agent run failed")
        result = dict(state)
        result["error"] = f"Agent error: {e}"
        result["status"] = "error"
        await _emit(event_queue, "error", str(e))

    await _emit(event_queue, "message_end", "")
    await _emit(event_queue, "generation_done", "")
    return result


async def run_followup(
    prompt: str,
    event_queue: asyncio.Queue,
    chat_history: list[dict],
    current_files: dict[str, str],
    sandbox_info: SandboxInfo | None,
    preview_url: str,
    thread_id: str = "default",
    design_summary_text: str = "",
) -> AgentState:
    """Execute the follow-up (incremental patch) pipeline."""
    print(f"[DEBUG][run_followup] thread_id={thread_id!r} | prompt={prompt[:80]!r}")
    print(f"[DEBUG][run_followup] current_files={list(current_files.keys())} | chat_history_len={len(chat_history)}")
    print(f"[DEBUG][run_followup] preview_url={preview_url!r} | sandbox_info present={sandbox_info is not None} | design_summary_text_len={len(design_summary_text)}")
    _register(thread_id, event_queue, sandbox_info)

    state = initial_state(
        prompt=prompt,
        chat_history=chat_history,
        current_files=current_files,
        preview_url=preview_url,
        is_followup=True,
        design_summary_text=design_summary_text,
    )

    config = {"configurable": {"thread_id": thread_id}}
    try:
        result = await followup_graph.ainvoke(state, config=config)
    except Exception as e:
        logger.exception("Followup run failed")
        result = dict(state)
        result["error"] = f"Followup error: {e}"
        result["status"] = "error"
        await _emit(event_queue, "error", str(e))

    await _emit(event_queue, "message_end", "")
    await _emit(event_queue, "generation_done", "")
    return result
