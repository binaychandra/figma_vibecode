"""TypeScript verify & repair helpers for frontend code quality.

Ported from the working notebook pipeline (figma_agent_front_back_v2.ipynb Cell 8).
Three-layer approach:
  1. Deterministic auto-fix (no LLM) — fast import/export mismatch resolution
  2. LLM repair fallback — for issues deterministic fix can't handle
  3. Vite build + runtime health checks — catch esbuild-specific errors
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import re
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage

from app.services.llm_service import get_llm, parse_generated_files

logger = logging.getLogger(__name__)

# ─── Regex patterns ──────────────────────────────────────────────────

_TS_NAMED_IMPORT_RE = re.compile(
    r"import\s+(?:type\s+)?(?:(?:\w+|\*\s+as\s+\w+)\s*,\s*)?\{([^}]+)\}\s*from\s*['\"](\.[^'\"]+)['\"]"
)
_TS_EXPORT_DECL_RE = re.compile(
    r"export\s+(?:default\s+)?"
    r"(?:const|function|class|type|interface|enum|abstract\s+class)\s+(\w+)"
)
_TS_EXPORT_BRACE_RE = re.compile(r"export\s+(?:type\s+)?\{([^}]+)\}")
_TS_DEFAULT_EXPORT_RE = re.compile(r"export\s+default\s+")
_TS_ALL_FROM_RE = re.compile(r"from\s+['\"](\.[^'\"]+)['\"]")
_IMPORT_VALUE_PATTERN = re.compile(
    r"(import\s+)(\{[^}]+\})\s*(from\s*['\"](\.[^'\"]+)['\"])"
)


# ─── Export analysis ─────────────────────────────────────────────────

def ts_get_exports(content: str) -> set[str]:
    exports: set[str] = set()
    for m in _TS_EXPORT_DECL_RE.finditer(content):
        exports.add(m.group(1).strip())
    for m in _TS_EXPORT_BRACE_RE.finditer(content):
        for part in m.group(1).split(","):
            actual = part.strip().split(" as ")[0].strip()
            if actual:
                exports.add(actual)
    if _TS_DEFAULT_EXPORT_RE.search(content):
        exports.add("__default__")
    return exports


def ts_resolve_path(importing_file: str, spec: str, files: dict) -> str | None:
    if not spec.startswith("."):
        return None
    base = os.path.dirname(importing_file)
    joined = os.path.normpath(os.path.join(base, spec)).replace("\\", "/")
    for ext in (".tsx", ".ts", ".jsx", ".js", "/index.tsx", "/index.ts"):
        if joined + ext in files:
            return joined + ext
    return joined if joined in files else None


# ─── Static import check ────────────────────────────────────────────

def ts_check_imports(files: dict) -> list[str]:
    ts_files = {p: c for p, c in files.items() if p.endswith((".ts", ".tsx", ".js", ".jsx"))}
    all_exports = {p: ts_get_exports(c) for p, c in ts_files.items()}
    issues: list[str] = []
    for path, content in ts_files.items():
        for m in _TS_NAMED_IMPORT_RE.finditer(content):
            names_raw, spec = m.group(1), m.group(2)
            target = ts_resolve_path(path, spec, files)
            if target is None:
                base = os.path.dirname(path)
                resolved = os.path.normpath(os.path.join(base, spec)).replace("\\", "/")
                if not any(k.startswith(resolved) for k in files):
                    issues.append(
                        f"MISSING FILE: {path!r} imports from {spec!r} "
                        f"(-> {resolved!r}) -- file not generated"
                    )
                continue
            exported = all_exports.get(target, set())
            for part in names_raw.split(","):
                actual = part.strip().split(" as ")[0].strip()
                if actual.startswith("type "):
                    actual = actual[5:].strip()
                if actual and actual not in exported:
                    issues.append(
                        f"MISSING EXPORT: {path!r} imports {actual!r} from "
                        f"{spec!r} but {target!r} does not export it. "
                        f"Available: {sorted(exported - {'__default__'})}"
                    )
        for m in _TS_ALL_FROM_RE.finditer(content):
            spec = m.group(1)
            if ts_resolve_path(path, spec, files) is None:
                base = os.path.dirname(path)
                resolved = os.path.normpath(os.path.join(base, spec)).replace("\\", "/")
                if not any(k.startswith(resolved) for k in files):
                    issues.append(
                        f"MISSING FILE: {path!r} imports from {spec!r} "
                        f"(-> {resolved!r}) -- file not in generated files"
                    )
    return list(dict.fromkeys(issues))


# ─── Layer 1: Deterministic auto-fixer ───────────────────────────────

def _extract_type_block(content: str, type_name: str) -> str | None:
    pattern = re.compile(
        rf"(export\s+)?(?:interface|type)\s+{re.escape(type_name)}\s*"
        rf"(?:extends\s+[\w\s,<>]+?)?\s*(?:=\s*)?\{{",
    )
    match = pattern.search(content)
    if not match:
        return None
    start = match.start()
    brace_count = 0
    for i in range(match.end() - 1, len(content)):
        if content[i] == "{":
            brace_count += 1
        elif content[i] == "}":
            brace_count -= 1
            if brace_count == 0:
                block = content[start : i + 1].strip()
                if not block.startswith("export"):
                    block = "export " + block
                return block
    return None


def deterministic_fix_imports(files: dict[str, str]) -> tuple[dict[str, str], list[str]]:
    """Zero-LLM fix for import/export mismatches."""
    files = dict(files)
    fixes: list[str] = []

    types_key = next((k for k in files if k.endswith("types.ts")), None)
    if types_key is None:
        types_key = "src/types.ts"
        files[types_key] = "// Auto-generated shared types\n"
        fixes.append(f"Created missing {types_key}")

    needed_types: set[str] = set()
    for path, content in files.items():
        if not path.endswith((".ts", ".tsx")):
            continue
        for m in _TS_NAMED_IMPORT_RE.finditer(content):
            names_raw, spec = m.group(1), m.group(2)
            target = ts_resolve_path(path, spec, files)
            if target == types_key:
                for part in names_raw.split(","):
                    actual = part.strip().split(" as ")[0].strip()
                    if actual.startswith("type "):
                        actual = actual[5:].strip()
                    if actual:
                        needed_types.add(actual)

    if not needed_types:
        return files, fixes

    current_exports = ts_get_exports(files[types_key])
    missing_exports = needed_types - current_exports - {"__default__"}

    if not missing_exports:
        return files, fixes

    additions: list[str] = []
    for sym in sorted(missing_exports):
        # Defined in types.ts but not exported?
        if re.search(rf"(?:interface|type)\s+{re.escape(sym)}\b", files[types_key]):
            lines = files[types_key].split("\n")
            for idx, line in enumerate(lines):
                if re.match(rf"\s*(?:interface|type)\s+{re.escape(sym)}\b", line):
                    lines[idx] = "export " + line.lstrip()
                    fixes.append(f"Added 'export' to {sym} in {types_key}")
                    break
            files[types_key] = "\n".join(lines)
            continue

        # Defined in another file?
        found = False
        for other_path, other_content in files.items():
            if other_path == types_key or not other_path.endswith((".ts", ".tsx")):
                continue
            block = _extract_type_block(other_content, sym)
            if block:
                additions.append(block)
                fixes.append(f"Copied {sym} from {other_path} to {types_key}")
                found = True
                break

        if not found:
            additions.append(
                f"export interface {sym} {{\n"
                f"  [key: string]: any;\n"
                f"}}"
            )
            fixes.append(f"Added placeholder interface {sym} to {types_key}")

    if additions:
        files[types_key] = (
            files[types_key].rstrip() + "\n\n" + "\n\n".join(additions) + "\n"
        )

    return files, fixes


def _is_type_only_file(content: str) -> bool:
    for line in content.split("\n"):
        stripped = line.strip()
        if not stripped.startswith("export"):
            continue
        rest = stripped[7:]
        if rest.startswith("default "):
            rest = rest[8:]
        if rest.startswith(("type ", "interface ")):
            continue
        if re.match(r"(?:type\s+)?\{", rest):
            continue
        return False
    return True


def auto_fix_type_imports(files: dict[str, str]) -> tuple[dict[str, str], list[str]]:
    """Convert `import { X }` -> `import type { X }` for type-only source files."""
    files = dict(files)
    fixes: list[str] = []

    type_only: set[str] = set()
    for path, content in files.items():
        if path.endswith(".ts") and _is_type_only_file(content):
            type_only.add(path)

    if not type_only:
        return files, fixes

    for path, content in list(files.items()):
        if not path.endswith((".ts", ".tsx")):
            continue
        new_content = content
        changed = False
        for m in _IMPORT_VALUE_PATTERN.finditer(content):
            prefix = m.group(1)
            names = m.group(2)
            frm = m.group(3)
            spec = m.group(4)
            if "type" in prefix:
                continue
            target = ts_resolve_path(path, spec, files)
            if target in type_only:
                old_stmt = m.group(0)
                new_stmt = f"import type {names} {frm}"
                new_content = new_content.replace(old_stmt, new_stmt, 1)
                changed = True
                fixes.append(f"import -> import type in {path} for {spec}")
        if changed:
            files[path] = new_content

    return files, fixes


# ─── Layer 2: Vite build check ──────────────────────────────────────

def _run_vite_build_check(sandbox: Any) -> list[str]:
    result = sandbox.commands.run(
        "cd /home/user/app && npx vite build 2>&1 || true",
        timeout=120, request_timeout=120,
    )
    output = ((result.stdout or "") + "\n" + (result.stderr or "")).strip()
    if not output:
        return []
    errors: list[str] = []
    keywords = (
        "error", "does not provide", "not found", "syntaxerror",
        "unexpected token", "could not resolve", "failed to resolve",
    )
    for line in output.splitlines():
        lower = line.lower()
        if any(kw in lower for kw in keywords) and "warning" not in lower:
            errors.append(line.strip())
    return errors


# ─── Layer 3: Runtime health check ──────────────────────────────────

def _runtime_health_check(sandbox: Any) -> tuple[bool, list[str]]:
    issues: list[str] = []

    result = sandbox.commands.run(
        "cat /tmp/vite.log 2>/dev/null | tail -50 || true",
        timeout=10, request_timeout=10,
    )
    vite_log = result.stdout or ""
    error_phrases = [
        "does not provide an export named",
        "SyntaxError",
        "Failed to resolve import",
        "Could not resolve",
        "Pre-transform error",
        "Internal server error",
    ]
    for phrase in error_phrases:
        for line in vite_log.splitlines():
            if phrase.lower() in line.lower():
                issues.append(f"VITE_LOG: {line.strip()}")

    result = sandbox.commands.run(
        "curl -s -m 10 http://localhost:5173/ 2>&1 || true",
        timeout=15, request_timeout=15,
    )
    html = (result.stdout or "").strip()
    if html and "vite-error-overlay" in html.lower():
        issues.append("RUNTIME: Vite error overlay detected in served HTML")

    result = sandbox.commands.run(
        "curl -s -m 10 http://localhost:5173/src/main.tsx 2>&1 || true",
        timeout=15, request_timeout=15,
    )
    main_resp = (result.stdout or "").strip()
    if "does not provide an export" in main_resp.lower():
        issues.append("RUNTIME: main.tsx response contains export error")

    return (len(issues) == 0), issues


# ─── LLM repair fallback ────────────────────────────────────────────

async def _repair_frontend_llm(issues: list[str], files: dict) -> dict | None:
    llm = get_llm()

    affected: set[str] = set()
    for issue in issues:
        for p in files:
            if p in issue:
                affected.add(p)

    context_keys = affected | {"src/types.ts", "src/App.tsx", "src/main.tsx"}
    context_blocks = "\n\n".join(
        f"--- {p} ---\n{c[:3000]}{'...[truncated]' if len(c) > 3000 else ''}"
        for p, c in files.items() if p in context_keys
    )
    all_imports_summary = "\n".join(
        f"  {p}: imports from {sorted({m.group(2) for m in _TS_NAMED_IMPORT_RE.finditer(c)})}"
        for p, c in files.items() if p.endswith((".ts", ".tsx"))
    )

    error_list = "\n".join(f"  - {i}" for i in issues)
    prompt = (
        "Fix the following TypeScript import/export errors in a React application.\n\n"
        f"ERRORS:\n{error_list}\n\n"
        f"CURRENT IMPORTS ACROSS ALL FILES:\n{all_imports_summary}\n\n"
        f"RELEVANT FILE CONTENTS:\n{context_blocks}\n\n"
        "=== MANDATORY FIX STRATEGY ===\n"
        "STEP 1 — Create / update src/types.ts with ALL shared interfaces.\n"
        "STEP 2 — Fix every consumer file to import from '../types' instead of component files.\n"
        "STEP 3 — Remove stale type exports from component files.\n\n"
        "RULES:\n"
        "- Return EVERY file you changed\n"
        "- Do NOT fix only one side of the import\n"
        "- Keep all existing component logic intact\n\n"
        '{ "files": [{ "path": "src/types.ts", "content": "..." }], "dependencies": [] }'
    )
    messages = [
        SystemMessage(content=(
            "You are an expert TypeScript/React developer. "
            "Centralise all shared types in src/types.ts and update every import site. "
            "Output ONLY valid JSON -- no markdown, no commentary."
        )),
        HumanMessage(content=prompt),
    ]
    full_response = ""
    async for chunk in llm.astream(messages):
        if chunk.content:
            full_response += chunk.content
    if len(full_response) < 50:
        return None
    try:
        fixed, _ = parse_generated_files(full_response)
        return fixed or None
    except Exception as e:
        logger.warning(f"Repair parse error: {e}")
        return None


# ─── TSC + sandbox helpers ───────────────────────────────────────────

def _run_tsc_check(sandbox: Any) -> list[str]:
    result = sandbox.commands.run(
        "cd /home/user/app && npx tsc --noEmit 2>&1 || true",
        timeout=60, request_timeout=60,
    )
    output = (result.stdout or "").strip()
    if not output:
        return []
    return [l for l in output.splitlines() if "error TS" in l]


def _read_sandbox_file(sandbox: Any, path: str) -> str | None:
    try:
        content = sandbox.files.read(path)
        return content.decode("utf-8") if isinstance(content, bytes) else content
    except Exception:
        return None


async def tsc_repair_loop(sandbox: Any, frontend_files: dict, max_passes: int = 2) -> dict:
    files = dict(frontend_files)
    for pass_num in range(1, max_passes + 1):
        logger.info(f"tsc check (pass {pass_num}/{max_passes})...")
        errors = await asyncio.to_thread(_run_tsc_check, sandbox)
        if not errors:
            logger.info("tsc --noEmit passed")
            return files
        logger.info(f"{len(errors)} TypeScript error(s)")
        if pass_num == max_passes:
            logger.info("Max tsc repair passes reached -- proceeding")
            break
        affected: set[str] = set()
        for err in errors:
            for p in files:
                if os.path.basename(p) in err or p in err:
                    affected.add(p)
        sandbox_versions: dict[str, str] = {}
        for p in affected:
            c = await asyncio.to_thread(_read_sandbox_file, sandbox, f"/home/user/app/{p}")
            if c:
                sandbox_versions[p] = c
        ctx_files = {**{p: c for p, c in files.items() if p in affected}, **sandbox_versions}
        context_blk = "\n\n".join(
            f"--- {p} ---\n{c[:3000]}{'...[truncated]' if len(c) > 3000 else ''}"
            for p, c in ctx_files.items()
        )
        error_block = "\n".join(errors[:40])
        prompt = (
            "Fix the following TypeScript compiler errors.\n\n"
            f"TSC ERRORS:\n{error_block}\n\n"
            f"CURRENT FILES:\n{context_blk}\n\n"
            "STRATEGY: if any error is 'does not provide an export named X':\n"
            "  1. Ensure X is exported from src/types.ts\n"
            "  2. Update ALL files that import X from the wrong location\n"
            "  3. Return BOTH src/types.ts AND every consumer file\n\n"
            '{ "files": [{ "path": "src/types.ts", "content": "..." }], "dependencies": [] }'
        )
        llm = get_llm()
        messages = [
            SystemMessage(content="Expert TypeScript developer. Fix compiler errors. Output ONLY valid JSON."),
            HumanMessage(content=prompt),
        ]
        full_response = ""
        async for chunk in llm.astream(messages):
            if chunk.content:
                full_response += chunk.content
        try:
            fixed, _ = parse_generated_files(full_response)
            if not fixed:
                break
            for p, content in fixed.items():
                await asyncio.to_thread(sandbox.files.write, f"/home/user/app/{p}", content)
                files[p] = content
        except Exception as e:
            logger.warning(f"tsc repair parse error: {e}")
            break
    return files


async def vite_build_repair_loop(sandbox: Any, frontend_files: dict, max_passes: int = 2) -> dict:
    files = dict(frontend_files)
    for pass_num in range(1, max_passes + 1):
        logger.info(f"vite build check (pass {pass_num}/{max_passes})...")
        errors = await asyncio.to_thread(_run_vite_build_check, sandbox)
        if not errors:
            logger.info("vite build passed")
            return files
        logger.info(f"{len(errors)} vite build error(s)")

        # Attempt deterministic fix first
        sandbox_files: dict[str, str] = {}
        for p in files:
            c = await asyncio.to_thread(_read_sandbox_file, sandbox, f"/home/user/app/{p}")
            if c:
                sandbox_files[p] = c
        if sandbox_files:
            sandbox_files, d_fixes = deterministic_fix_imports(sandbox_files)
            sandbox_files, t_fixes = auto_fix_type_imports(sandbox_files)
            if d_fixes or t_fixes:
                logger.info(f"Applied {len(d_fixes) + len(t_fixes)} deterministic fix(es)")
                for p, content in sandbox_files.items():
                    if files.get(p) != content:
                        await asyncio.to_thread(sandbox.files.write, f"/home/user/app/{p}", content)
                        files[p] = content
                continue  # Retry vite build

        if pass_num == max_passes:
            logger.info("Max vite build repair passes reached -- proceeding")
            break
    return files
