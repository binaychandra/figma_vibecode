"""Tools for the code generation agent: web search, Figma context extraction."""

from __future__ import annotations

import base64
import logging
import re
from urllib.parse import urlparse, parse_qs

import httpx
from langchain_core.tools import tool
from tavily import TavilyClient

from app.config import get_settings

logger = logging.getLogger(__name__)


# ─── Web Search ──────────────────────────────────────────────────────

@tool
def search_web(query: str) -> str:
    """Search the web for documentation, libraries, or design patterns relevant to building the app."""
    settings = get_settings()
    if not settings.tavily_api_key:
        return "Web search unavailable — no Tavily API key configured."

    client = TavilyClient(api_key=settings.tavily_api_key)
    results = client.search(query, max_results=5)

    snippets = []
    for r in results.get("results", []):
        snippets.append(f"**{r['title']}**\n{r['url']}\n{r.get('content', '')[:500]}")
    return "\n\n---\n\n".join(snippets) if snippets else "No results found."


# ─── Figma URL Helper ────────────────────────────────────────────────

def extract_figma_key(url: str) -> tuple[str | None, str | None]:
    """Extract the file key and optional node-id from a Figma URL.

    Returns:
        (file_key, node_id) — node_id uses Figma's colon format (e.g. "1:3").
    """
    match = re.search(r"figma\.com/(?:design|file)/([a-zA-Z0-9]+)", url)
    if not match:
        return None, None

    file_key = match.group(1)

    # Parse node-id from query string (Figma uses "1-3" in URLs, API uses "1:3")
    node_id = None
    try:
        parsed = urlparse(url)
        qs = parse_qs(parsed.query)
        raw = qs.get("node-id", [None])[0]
        if raw:
            node_id = raw.replace("-", ":")
    except Exception:
        pass

    return file_key, node_id


# ─── Figma Data Fetching ─────────────────────────────────────────────

def _figma_headers() -> dict[str, str]:
    settings = get_settings()
    return {"X-Figma-Token": settings.figma_access_token}


def fetch_figma_data(file_key: str, node_ids: list[str] | None = None) -> dict:
    """Fetch Figma file JSON.

    If *node_ids* is provided, uses the ``/v1/files/:key/nodes`` endpoint
    to fetch only the targeted sub-trees (no depth limit).  Otherwise
    falls back to the full-file endpoint with ``depth=3``.
    """
    with httpx.Client(timeout=30) as client:
        if node_ids:
            # /nodes endpoint returns full sub-tree for each requested node
            resp = client.get(
                f"https://api.figma.com/v1/files/{file_key}/nodes",
                headers=_figma_headers(),
                params={"ids": ",".join(node_ids)},
            )
            resp.raise_for_status()
            raw = resp.json()
            # Normalise into the same shape as the full-file response so
            # downstream code (extract_design_context, _collect_frame_ids)
            # works unchanged.  The /nodes response has:
            #   {"nodes": {"<id>": {"document": {...}, "components": ...}}}
            nodes_map = raw.get("nodes", {})
            children = [entry["document"] for entry in nodes_map.values() if "document" in entry]
            return {
                "name": raw.get("name", "Untitled"),
                "document": {"type": "DOCUMENT", "children": children},
            }
        else:
            resp = client.get(
                f"https://api.figma.com/v1/files/{file_key}",
                headers=_figma_headers(),
                params={"depth": 3},
            )
            resp.raise_for_status()
            return resp.json()


def _collect_frame_ids(node: dict, collected: list[str] | None = None) -> list[str]:
    """Recursively walk the node tree and collect IDs of renderable frames."""
    if collected is None:
        collected = []
    node_type = node.get("type", "")
    if node_type in ("FRAME", "COMPONENT", "COMPONENT_SET", "INSTANCE"):
        collected.append(node["id"])
        # Don't recurse into children — the parent screenshot covers them
        return collected
    for child in node.get("children", []):
        _collect_frame_ids(child, collected)
    return collected


def fetch_figma_images(
    file_key: str,
    figma_data: dict,
    target_node_ids: list[str] | None = None,
) -> list[dict]:
    """Fetch frame screenshots as base64 PNGs for GPT-4o vision.

    If *target_node_ids* is provided (e.g. from the URL's ``node-id``),
    those specific nodes are rendered.  Otherwise the full tree is
    searched recursively for FRAME / COMPONENT / INSTANCE nodes.

    Returns: [{"node_id": "1:2", "b64": "<base64>"}]
    """
    if target_node_ids:
        frame_ids = list(target_node_ids)
    else:
        frame_ids = _collect_frame_ids(figma_data.get("document", {}))

    if not frame_ids:
        logger.info("No frames found to screenshot")
        return []

    with httpx.Client(timeout=60) as client:
        resp = client.get(
            f"https://api.figma.com/v1/images/{file_key}",
            headers=_figma_headers(),
            params={"ids": ",".join(frame_ids), "format": "png", "scale": 2},
        )
        resp.raise_for_status()
        image_urls = resp.json().get("images", {})

    results = []
    for node_id, url in image_urls.items():
        if url:
            img_bytes = httpx.get(url, timeout=30).content
            b64 = base64.b64encode(img_bytes).decode("ascii")
            results.append({"node_id": node_id, "b64": b64})
            logger.info(f"Frame {node_id}: {len(img_bytes)} bytes")

    return results


# ─── Design Context Extraction ───────────────────────────────────────

def _rgba_to_hex(color: dict) -> str:
    r = int(color.get("r", 0) * 255)
    g = int(color.get("g", 0) * 255)
    b = int(color.get("b", 0) * 255)
    return f"#{r:02X}{g:02X}{b:02X}"


def _get_fill_color(node: dict) -> str | None:
    for fill in node.get("fills", []):
        if fill.get("type") == "SOLID" and fill.get("color"):
            return _rgba_to_hex(fill["color"])
    return None


def _get_text_info(node: dict) -> str:
    style = node.get("style", {})
    parts = []
    if style.get("fontFamily"):
        parts.append(style["fontFamily"])
    if style.get("fontSize"):
        parts.append(f"{style['fontSize']}px")
    if style.get("fontWeight") and style["fontWeight"] != 400:
        parts.append(f"weight={style['fontWeight']}")
    return " ".join(parts)


def extract_design_context(node: dict, indent: int = 0) -> str:
    """Recursively walk the Figma node tree → lean text summary."""
    lines = []
    prefix = "  " * indent
    connector = "├─" if indent > 0 else ""

    node_type = node.get("type", "UNKNOWN")
    name = node.get("name", "Untitled")
    box = node.get("absoluteBoundingBox", {})
    w, h = box.get("width"), box.get("height")
    dims = f" ({int(w)}x{int(h)})" if w and h else ""
    fill = _get_fill_color(node)
    fill_str = f" {fill}" if fill else ""

    if node_type == "TEXT":
        chars = node.get("characters", "")
        text_info = _get_text_info(node)
        preview = chars[:60] + ("…" if len(chars) > 60 else "")
        lines.append(f'{prefix}{connector} Text "{preview}" {text_info}{fill_str}')
    elif node_type == "INSTANCE":
        lines.append(f'{prefix}{connector} Instance "{name}"{dims}{fill_str}')
    elif node_type in ("FRAME", "GROUP", "COMPONENT", "COMPONENT_SET", "SECTION"):
        layout = ""
        if node.get("layoutMode"):
            mode = node["layoutMode"]
            gap = node.get("itemSpacing", 0)
            pad = node.get("paddingLeft", 0)
            layout = f" [layout={mode} gap={gap} pad={pad}]"
        lines.append(f'{prefix}{connector} {node_type.title()}: "{name}"{dims}{fill_str}{layout}')
    elif node_type in ("DOCUMENT", "CANVAS"):
        lines.append(f"{prefix}{name} ({node_type})")
    else:
        lines.append(f'{prefix}{connector} {node_type} "{name}"{dims}{fill_str}')

    for child in node.get("children", []):
        lines.append(extract_design_context(child, indent + 1))

    return "\n".join(lines)


ALL_TOOLS = [search_web]
