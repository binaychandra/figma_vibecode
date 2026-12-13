"""E2B sandbox lifecycle management for running generated apps."""

from __future__ import annotations

import asyncio
import os
import pathlib
import logging
import time
from dataclasses import dataclass, field
from functools import partial

from e2b_code_interpreter import Sandbox

from app.config import get_settings


logger = logging.getLogger(__name__)


@dataclass
class SandboxResult:
    stdout: str = ""
    stderr: str = ""
    exit_code: int = 0


@dataclass
class SandboxInfo:
    sandbox: Sandbox
    sandbox_id: str
    preview_url: str = ""


async def create_sandbox() -> SandboxInfo:
    """Create an E2B sandbox with Node.js for running Vite/React apps."""
    return await asyncio.to_thread(_create_sandbox_sync)


def _create_sandbox_sync() -> SandboxInfo:
    """Synchronous sandbox creation — runs in a thread pool."""
    settings = get_settings()

    # E2B SDK reads the API key from E2B_API_KEY env var
    os.environ["E2B_API_KEY"] = settings.e2b_api_key

    sandbox = Sandbox.create(timeout=settings.sandbox_timeout_seconds)
    logger.info(f"Created sandbox: {sandbox.sandbox_id}")

    # Bootstrap: create a Vite React project in the sandbox
    sandbox.commands.run(
        "npm create vite@latest app -- --template react-ts",
        timeout=120,
        request_timeout=120,
    )
    sandbox.commands.run(
        "cd /home/user/app && npm install",
        timeout=120,
        request_timeout=120,
    )

    # Install common packages
    sandbox.commands.run(
        "cd /home/user/app && npm install tailwindcss @tailwindcss/vite lucide-react react-router-dom",
        timeout=120,
        request_timeout=120,
    )

    return SandboxInfo(
        sandbox=sandbox,
        sandbox_id=sandbox.sandbox_id,
    )


def write_file(sandbox: Sandbox, path: str, content: str) -> None:
    """Write a single file to the sandbox filesystem."""
    full_path = f"/home/user/app/{path}" if not path.startswith("/") else path
    sandbox.files.write(full_path, content)


async def write_files_async(sandbox: Sandbox, files: dict[str, str]) -> None:
    """Batch-write multiple files to the sandbox (offloaded to thread)."""
    await asyncio.to_thread(write_files, sandbox, files)


def write_files(sandbox: Sandbox, files: dict[str, str]) -> None:
    """Batch-write multiple files to the sandbox."""
    for path, content in files.items():
        write_file(sandbox, path, content)


async def run_command_async(sandbox: Sandbox, cmd: str, cwd: str = "/home/user/app") -> SandboxResult:
    """Run a shell command in the sandbox (offloaded to thread)."""
    return await asyncio.to_thread(run_command, sandbox, cmd, cwd)


def run_command(sandbox: Sandbox, cmd: str, cwd: str = "/home/user/app") -> SandboxResult:
    """Run a shell command in the sandbox."""
    result = sandbox.commands.run(f"cd {cwd} && {cmd}", timeout=120, request_timeout=120)
    return SandboxResult(
        stdout=result.stdout or "",
        stderr=result.stderr or "",
        exit_code=result.exit_code,
    )


async def patch_vite_config_async(sandbox: Sandbox) -> None:
    """Patch vite config to allow E2B proxy hosts (offloaded to thread)."""
    await asyncio.to_thread(patch_vite_config, sandbox)


def patch_vite_config(sandbox: Sandbox) -> None:
    """Read the existing vite.config and ensure allowedHosts is set."""
    import re

    config_path = "/home/user/app/vite.config.ts"
    try:
        content = sandbox.files.read(config_path)
    except Exception:
        content = ""

    # If it's bytes, decode
    if isinstance(content, bytes):
        content = content.decode("utf-8")

    # If allowedHosts is already present, skip
    if "allowedHosts" in content:
        logger.info("vite.config.ts already has allowedHosts")
        return

    # If there's an existing server config block, inject allowedHosts into it
    if re.search(r'server\s*:\s*\{', content):
        content = re.sub(
            r'(server\s*:\s*\{)',
            r'\1\n    allowedHosts: true,',
            content,
        )
    # If there's defineConfig with no server block, inject one
    elif 'defineConfig(' in content:
        content = re.sub(
            r'(defineConfig\s*\(\s*\{)',
            r'\1\n  server: { allowedHosts: true },',
            content,
        )
    else:
        # Fallback: write a complete config
        content = (
            "import { defineConfig } from 'vite'\n"
            "import react from '@vitejs/plugin-react'\n"
            "\n"
            "export default defineConfig({\n"
            "  plugins: [react()],\n"
            "  server: { allowedHosts: true },\n"
            "})\n"
        )

    sandbox.files.write(config_path, content)
    logger.info("Patched vite.config.ts with allowedHosts: true")


async def start_dev_server_async(sandbox: Sandbox) -> str:
    """Start the Vite dev server (offloaded to thread)."""
    return await asyncio.to_thread(start_dev_server, sandbox)


def start_dev_server(sandbox: Sandbox) -> str:
    """Start the Vite dev server and return the preview URL."""
    import time

    # Write a startup script that launches the dev server in a detached process.
    # This avoids using background=True (gRPC streaming) which can fail behind proxies.
    startup_script = (
        "#!/bin/bash\n"
        "cd /home/user/app\n"
        "nohup npm run dev -- --host 0.0.0.0 > /tmp/vite.log 2>&1 &\n"
        "echo $!\n"
    )
    sandbox.files.write("/home/user/start_dev.sh", startup_script)

    result = sandbox.commands.run(
        "chmod +x /home/user/start_dev.sh && /home/user/start_dev.sh",
        timeout=30,
        request_timeout=30,
    )
    logger.info(f"Dev server started, PID: {(result.stdout or '').strip()}")

    # Give the Vite server a moment to bind the port
    time.sleep(3)

    # Get the public URL for port 5173
    preview_url = f"https://{sandbox.get_host(5173)}"
    logger.info(f"Preview URL: {preview_url}")
    return preview_url


def cleanup_sandbox(sandbox: Sandbox) -> None:
    """Tear down a sandbox."""
    try:
        sandbox.kill()
        logger.info(f"Killed sandbox: {sandbox.sandbox_id}")
    except Exception as e:
        logger.warning(f"Failed to kill sandbox: {e}")


async def read_all_files_async(sandbox: Sandbox, root: str = "/home/user/app") -> dict[str, str]:
    """Read all files from the sandbox app directory (offloaded to thread)."""
    return await asyncio.to_thread(read_all_files, sandbox, root)


def read_all_files(sandbox: Sandbox, root: str = "/home/user/app") -> dict[str, str]:
    """Recursively read all text files from the sandbox, skipping node_modules."""
    from e2b import FileType

    SKIP_DIRS = {"node_modules", ".git", "dist", ".cache"}
    SKIP_EXTENSIONS = {".lock", ".png", ".jpg", ".jpeg", ".gif", ".ico", ".svg", ".woff", ".woff2", ".ttf", ".eot"}

    files: dict[str, str] = {}

    def walk(directory: str) -> None:
        try:
            entries = sandbox.files.list(directory, request_timeout=30)
        except Exception as e:
            logger.warning(f"Failed to list {directory}: {e}")
            return

        for entry in entries:
            if entry.type == FileType.DIR:
                if entry.name in SKIP_DIRS:
                    continue
                walk(entry.path)
            elif entry.type == FileType.FILE:
                # Skip binary/large files
                ext = os.path.splitext(entry.name)[1].lower()
                if ext in SKIP_EXTENSIONS:
                    continue
                try:
                    content = sandbox.files.read(entry.path, request_timeout=15)
                    if isinstance(content, bytes):
                        content = content.decode("utf-8", errors="replace")
                    # Store relative to root
                    rel_path = entry.path[len(root):].lstrip("/")
                    files[rel_path] = content
                except Exception as e:
                    logger.warning(f"Failed to read {entry.path}: {e}")

    walk(root)
    logger.info(f"Read {len(files)} files from sandbox")
    return files


# ─── Backend deploy helpers (fullstack PRD flow) ─────────────────────

# Path to the bundled courses.db file
COURSES_DB_PATH = pathlib.Path(__file__).resolve().parent.parent / "db" / "courses.db"


def upload_db_to_sandbox(sandbox: Sandbox) -> None:
    """Upload courses.db from the server to the sandbox."""
    if not COURSES_DB_PATH.exists():
        logger.warning(f"courses.db not found at {COURSES_DB_PATH}")
        return
    db_bytes = COURSES_DB_PATH.read_bytes()
    sandbox.commands.run("mkdir -p /home/user/db", timeout=10, request_timeout=10)
    sandbox.files.write("/home/user/db/courses.db", db_bytes)
    logger.info(f"Uploaded courses.db ({len(db_bytes):,} bytes) -> /home/user/db/courses.db")


async def upload_db_to_sandbox_async(sandbox: Sandbox) -> None:
    await asyncio.to_thread(upload_db_to_sandbox, sandbox)


def deploy_backend_to_sandbox(sandbox: Sandbox, backend_files: dict[str, str]) -> None:
    """Write backend files and start uvicorn in the sandbox."""
    sandbox.commands.run("mkdir -p /home/user/backend", timeout=10, request_timeout=10)
    for path, content in backend_files.items():
        sandbox.files.write(f"/home/user/backend/{path}", content)
        logger.info(f"Wrote /home/user/backend/{path}")

    result = sandbox.commands.run(
        'pip install fastapi "uvicorn[standard]" pydantic --quiet',
        timeout=120, request_timeout=120,
    )
    if result.stderr and "error" in (result.stderr or "").lower():
        logger.warning(f"pip stderr: {result.stderr[:300]}")

    startup = (
        "#!/bin/bash\n"
        "cd /home/user/backend\n"
        "nohup python -m uvicorn main:app --host 0.0.0.0 --port 8000 "
        "> /tmp/backend.log 2>&1 &\n"
        "echo $!\n"
    )
    sandbox.files.write("/home/user/start_backend.sh", startup)
    result = sandbox.commands.run(
        "chmod +x /home/user/start_backend.sh && /home/user/start_backend.sh",
        timeout=30, request_timeout=30,
    )
    logger.info(f"uvicorn PID: {(result.stdout or '').strip()}")


async def deploy_backend_to_sandbox_async(sandbox: Sandbox, backend_files: dict[str, str]) -> None:
    await asyncio.to_thread(deploy_backend_to_sandbox, sandbox, backend_files)


def wait_for_backend_health(sandbox: Sandbox, timeout_sec: int = 40) -> bool:
    """Poll backend health endpoint until it responds 200."""
    deadline = time.time() + timeout_sec
    attempt = 0
    while time.time() < deadline:
        attempt += 1
        try:
            result = sandbox.commands.run(
                "curl -s -o /dev/null -w '%{http_code}' "
                "http://localhost:8000/api/v1/health || true",
                timeout=8, request_timeout=8,
            )
            code = (result.stdout or "").strip()
            if code == "200":
                logger.info(f"Backend healthy (attempt {attempt})")
                return True
            logger.info(f"Attempt {attempt}: HTTP {code or 'no-response'}")
        except Exception as exc:
            logger.info(f"Attempt {attempt}: poll error ({exc})")
        time.sleep(3)
    # Log backend output on failure
    try:
        log = sandbox.commands.run("cat /tmp/backend.log || true", timeout=5, request_timeout=5)
        logger.warning(f"Backend log:\n{(log.stdout or '')[-600:]}")
    except Exception:
        pass
    return False


async def wait_for_backend_health_async(sandbox: Sandbox, timeout_sec: int = 40) -> bool:
    return await asyncio.to_thread(wait_for_backend_health, sandbox, timeout_sec)


def patch_vite_config_with_proxy(sandbox: Sandbox) -> None:
    """Write vite.config.ts with both allowedHosts and /api proxy."""
    config_path = "/home/user/app/vite.config.ts"
    new_config = (
        "import { defineConfig } from 'vite'\n"
        "import react from '@vitejs/plugin-react'\n"
        "import tailwindcss from '@tailwindcss/vite'\n\n"
        "export default defineConfig({\n"
        "  plugins: [react(), tailwindcss()],\n"
        "  server: {\n"
        "    allowedHosts: true,\n"
        "    proxy: {\n"
        "      '/api': { target: 'http://localhost:8000', changeOrigin: true },\n"
        "    },\n"
        "  },\n"
        "})\n"
    )
    sandbox.files.write(config_path, new_config)
    logger.info("Patched vite.config.ts (allowedHosts + /api proxy)")


async def patch_vite_config_with_proxy_async(sandbox: Sandbox) -> None:
    await asyncio.to_thread(patch_vite_config_with_proxy, sandbox)
