"""Azure OpenAI LLM service with system prompt for React/Vite code generation."""

from __future__ import annotations

import json
import logging
from typing import AsyncIterator, Union

from langchain_openrouter import ChatOpenRouter
from langchain_openai import AzureChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage, BaseMessage

from app.config import get_settings

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are an expert React/TypeScript developer. The user will describe a web application they want to build.

You MUST respond with a valid JSON object containing the files to create. Do NOT include markdown fences or any text outside the JSON.

Response format:
{
  "files": [
    { "path": "src/App.tsx", "content": "..." },
    { "path": "src/components/Header.tsx", "content": "..." }
  ],
  "dependencies": ["package-name@version"]
}

Rules:
1. Generate a complete React + TypeScript application using Vite as the bundler.
2. The project already has a Vite scaffold at /home/user/app with react, react-dom, typescript, tailwindcss, lucide-react, and react-router-dom installed.
3. Use Tailwind CSS for all styling — import it in src/index.css with @import "tailwindcss".
4. Always include these files at minimum:
   - src/main.tsx (entry point with ReactDOM.createRoot)
   - src/App.tsx (main app component)
   - src/index.css (Tailwind imports)
   - index.html (Vite HTML entry)
   - vite.config.ts (with @tailwindcss/vite plugin)
5. Use modern React patterns: functional components, hooks, TypeScript types.
6. Make the UI visually polished — use proper spacing, colors, and icons from lucide-react.
7. If the user mentions pages or routes, use react-router-dom.
8. CRITICAL — dependency rule: The sandbox has ONLY these npm packages pre-installed:
   react, react-dom, typescript, tailwindcss, @tailwindcss/vite, lucide-react, react-router-dom, @vitejs/plugin-react, vite.
   If your code imports ANY package not in the list above, you MUST include it in the "dependencies" array.
   Double-check every import statement — a missing dependency will crash the app.
9. All file paths must be relative to the project root (e.g., "src/App.tsx", not "/home/user/app/src/App.tsx").
10. Ensure index.html has <div id="root"></div> and a script tag pointing to /src/main.tsx.

When Figma design context is provided:
- Study the DESIGN SUMMARY carefully — it shows the component hierarchy, layout modes (HORIZONTAL/VERTICAL), spacing, padding, colors (hex), font families, sizes, and text content.
- Study the SCREENSHOT IMAGES — they show the exact visual appearance of each frame.
- Match layout: map Figma HORIZONTAL layouts to flex-row, VERTICAL to flex-col.
- Match colors exactly using the hex codes from the summary.
- Match typography: use the font families and sizes from the summary.
- Match spacing: use the gap and padding values.
- Reproduce text content exactly as shown.
- Create a component for each major Frame in the hierarchy."""


def get_llm() -> AzureChatOpenAI:
    """Create an Azure OpenAI chat model instance."""
    settings = get_settings()
    
    return ChatOpenRouter(
        api_key=settings.openrouter_api_key,
        model=settings.openrouter_model,
        streaming=True,
    )
    
    # return AzureChatOpenAI(
    #     azure_endpoint=settings.azure_openai_endpoint,
    #     api_key=settings.azure_openai_api_key,
    #     azure_deployment=settings.azure_openai_deployment,
    #     api_version=settings.azure_openai_api_version,
    #     streaming=True,
    # )


async def generate_code_streaming(
    prompt: str,
    context: str = "",
    images_b64: list[dict] | None = None,
) -> AsyncIterator[str]:
    """Stream LLM response tokens for code generation.

    images_b64: optional list of {"node_id": str, "b64": str} for vision input.
    """
    llm = get_llm()

    messages: list[BaseMessage] = [SystemMessage(content=SYSTEM_PROMPT)]
    if context:
        messages.append(HumanMessage(content=f"## DESIGN SUMMARY\n\n{context}"))

    # Build content parts: images first, then text prompt
    content_parts: list[Union[str, dict]] = []
    if images_b64:
        for img in images_b64:
            content_parts.append({
                "type": "image_url",
                "image_url": {
                    "url": f"data:image/png;base64,{img['b64']}",
                    "detail": "high",
                },
            })
    content_parts.append({"type": "text", "text": prompt})
    messages.append(HumanMessage(content=content_parts))

    async for chunk in llm.astream(messages):
        if chunk.content:
            yield chunk.content


PATCH_SYSTEM_PROMPT = """You are an expert React/TypeScript developer. The user has an existing React + Vite + Tailwind CSS application.
They will ask you to make changes. You MUST respond with a valid JSON object containing ONLY the files that need to change.

Response format:
{
  "files": [
    { "path": "src/App.tsx", "content": "...full updated content..." }
  ],
  "dependencies": ["new-package@version"]
}

Rules:
1. Output ONLY the files that changed. Do NOT include unchanged files.
2. Each file must contain the COMPLETE updated content, not a diff.
3. Do NOT include markdown fences or any text outside the JSON.
4. Preserve existing functionality unless explicitly asked to change it.
5. The sandbox has these packages pre-installed: react, react-dom, typescript, tailwindcss, @tailwindcss/vite, lucide-react, react-router-dom, @vitejs/plugin-react, vite. Plus any previously added dependencies.
6. If your code imports ANY new package, include it in "dependencies".
"""


# ─── Fullstack PRD Prompts ───────────────────────────────────────────

BACKEND_SYSTEM_PROMPT = """\
You are an expert Python / FastAPI developer. Generate a complete, production-quality
FastAPI backend from the PRD specification below.

You MUST respond with ONLY a valid JSON object -- no markdown fences, no commentary.

Response format:
{
  "files": [
    { "path": "main.py",   "content": "..." },
    { "path": "db.py",     "content": "..." },
    { "path": "models.py", "content": "..." }
  ],
  "dependencies": ["fastapi>=0.110", "uvicorn[standard]>=0.29"]
}

=== SANDBOX ENVIRONMENT ===
- Python is available at /usr/bin/python3
- The SQLite database is ALREADY uploaded at: /home/user/db/courses.db
- Backend files will be written to: /home/user/backend/
- Started with: cd /home/user/backend && uvicorn main:app --host 0.0.0.0 --port 8000

=== RULES ===
1. Parameterized SQL ONLY -- never f-strings in SQL strings
2. course_outcomes arrives from DB as a string -- parse it server-side before returning
3. No auth, no sessions, no write endpoints
4. Output exactly 3 files: main.py, db.py, models.py
5. CORS: allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
6. Always include GET /api/v1/health -> {"status": "ok"}
"""


FRONTEND_FULLSTACK_PROMPT = """\
You are an expert React/TypeScript developer who converts Figma designs into pixel-perfect code.

You MUST respond with ONLY a valid JSON object -- no markdown fences, no commentary.

Response format:
{
  "files": [
    { "path": "src/types.ts",                  "content": "..." },
    { "path": "src/App.tsx",                   "content": "..." },
    { "path": "src/pages/HomePage.tsx",        "content": "..." }
  ],
  "dependencies": []
}

=== MANDATORY FILES ===
Always include AT MINIMUM:
  - src/types.ts          (ALL shared TypeScript types)
  - src/main.tsx          (ReactDOM.createRoot + BrowserRouter wrapper)
  - src/App.tsx           (routing shell with Navbar + Routes + Footer)
  - src/index.css         (Tailwind: @import "tailwindcss")
  - index.html            (Vite entry)
  - vite.config.ts        (with @tailwindcss/vite plugin + server config)

=== TYPESCRIPT TYPES (CRITICAL) ===
ALL shared TypeScript interfaces and types MUST be defined in src/types.ts ONLY.
NEVER define or export types from component files.
Import rules:
  - Pages import types with:   import { ... } from '../types';
  - Components import types with: import { ... } from '../types';
  - NEVER import types from component files

=== SANDBOX ENVIRONMENT ===
Pre-installed npm packages (DO NOT add to dependencies array):
  react, react-dom, typescript, tailwindcss, @tailwindcss/vite,
  lucide-react, react-router-dom, @vitejs/plugin-react, vite

=== VITE CONFIG (CRITICAL) ===
The vite.config.ts MUST include BOTH:
  server: {
    allowedHosts: true,
    proxy: { '/api': 'http://localhost:8000' }
  }

=== IMAGE / THUMBNAIL RENDERING (CRITICAL) ===
Figma designs show image placeholders as gray rectangles. You MUST NOT replicate
gray boxes -- always render actual images from the API data with <img> tags.
If the URL is null, show a styled fallback with an icon (e.g. lucide-react ImageOff).
NEVER use a plain <div> with bg-gray-* as an image substitute.

=== UI RULES ===
1. Use Tailwind CSS for ALL styling -- no inline style objects
2. Loading state: show a spinner or "Loading..." text
3. Error state: show a user-friendly error message if fetch fails
4. Use lucide-react icons where Figma shows icons
5. Extract reusable components: Navbar, Footer, etc.
6. Use modern React patterns: functional components, hooks, TypeScript types
7. ALWAYS use <img src={...}> for image URLs -- never gray divs

=== FIGMA FIDELITY RULES ===
- Map Figma HORIZONTAL layouts -> flex flex-row
- Map Figma VERTICAL layouts   -> flex flex-col
- Use exact hex colors from the DESIGN SUMMARY
- Use exact font families and sizes from the DESIGN SUMMARY
- Use exact gap and padding values from the DESIGN SUMMARY
"""

async def generate_backend_streaming(prd_content: str) -> AsyncIterator[str]:
    """Stream LLM response for FastAPI backend generation from PRD."""
    llm = get_llm()
    prompt_with_prd = BACKEND_SYSTEM_PROMPT + f"\n=== EXACT PRD SPECIFICATION ===\n\n{prd_content}"
    messages: list[BaseMessage] = [
        SystemMessage(content=prompt_with_prd),
        HumanMessage(content=(
            "Generate the complete FastAPI backend exactly as specified.\n"
            "Output ONLY the JSON object -- no explanation, no markdown fences."
        )),
    ]
    async for chunk in llm.astream(messages):
        if chunk.content:
            yield chunk.content


async def generate_frontend_fullstack_streaming(
    prompt: str,
    context: str = "",
    images_b64: list[dict] | None = None,
    prd_content: str = "",
) -> AsyncIterator[str]:
    """Stream LLM response for fullstack frontend generation with PRD API awareness."""
    llm = get_llm()

    # Build the system prompt with PRD-specific API contract
    system = FRONTEND_FULLSTACK_PROMPT
    if prd_content:
        system += f"\n=== PRD SPECIFICATION (for API contract and page mapping) ===\n\n{prd_content}"

    messages: list[BaseMessage] = [SystemMessage(content=system)]

    if context:
        summary_limit = 8000
        truncated = context[:summary_limit] + ("\n... [truncated]" if len(context) > summary_limit else "")
        messages.append(HumanMessage(content=f"## FIGMA DESIGN SUMMARY\n\n{truncated}"))

    # Build content parts: images first, then text prompt
    content_parts: list[Union[str, dict]] = []
    if images_b64:
        for img in images_b64[:4]:  # Max 4 frames
            content_parts.append({
                "type": "image_url",
                "image_url": {
                    "url": f"data:image/png;base64,{img['b64']}",
                    "detail": "low",
                },
            })

    content_parts.append({
        "type": "text",
        "text": (
            f"{prompt}\n\n"
            "Generate all required files as a single JSON object. "
            "Output ONLY the JSON -- no explanation, no markdown fences."
        ),
    })
    messages.append(HumanMessage(content=content_parts))

    async for chunk in llm.astream(messages):
        if chunk.content:
            yield chunk.content


async def summarize_design_context(raw_tree: str) -> AsyncIterator[str]:
    """Stream a human-friendly summary of a Figma design tree (GPT-5.3)."""
    llm = get_llm()
    messages: list[BaseMessage] = [
        SystemMessage(content=(
            "You are a UI/UX design analyst. Given a Figma design tree, produce a concise, "
            "developer-friendly summary that covers: component hierarchy, layout modes, "
            "colors (hex), typography, spacing, and key UI patterns. Keep it structured but brief."
        )),
        HumanMessage(content=f"Analyze this Figma design tree:\n\n{raw_tree}"),
    ]
    async for chunk in llm.astream(messages):
        if chunk.content:
            yield chunk.content


async def analyze_image(image_b64: str, prompt: str) -> AsyncIterator[str]:
    """Stream GPT-5.3 vision analysis of a user-uploaded screenshot."""
    llm = get_llm()
    messages: list[BaseMessage] = [
        SystemMessage(content=(
            "You are a UI/UX design analyst. The user has uploaded a screenshot of a design. "
            "Describe the visual layout, components, colors, typography, and any patterns you see. "
            "Be concise and developer-focused — this will be used to generate matching React code."
        )),
        HumanMessage(content=[
            {
                "type": "image_url",
                "image_url": {
                    "url": f"data:image/png;base64,{image_b64}",
                    "detail": "high",
                },
            },
            {"type": "text", "text": prompt},
        ]),
    ]
    async for chunk in llm.astream(messages):
        if chunk.content:
            yield chunk.content


async def generate_thinking_narration(prompt: str, context: str = "") -> AsyncIterator[str]:
    """Stream a brief AI narration explaining the approach (GPT-5.3)."""
    llm = get_llm()
    user_content = f"User request: {prompt}"
    if context:
        user_content += f"\n\nAvailable context:\n{context[:2000]}"
    messages: list[BaseMessage] = [
        SystemMessage(content=(
            "You are an AI coding assistant explaining your approach. In 2-4 sentences, "
            "briefly describe how you will build what the user asked for. Mention key components, "
            "layout approach, and any notable design decisions. Be conversational and concise."
        )),
        HumanMessage(content=user_content),
    ]
    async for chunk in llm.astream(messages):
        if chunk.content:
            yield chunk.content


async def generate_patch_streaming(
    chat_history: list[dict],
    current_files: dict[str, str],
    instruction: str,
    design_summary: str = "",
) -> AsyncIterator[str]:
    """Stream incremental code changes for follow-up edits (GPT-5.3)."""
    llm = get_llm()

    # Build a compact representation of current files
    file_listing = ""
    for path, content in current_files.items():
        file_listing += f"\n--- {path} ---\n{content}\n"

    messages: list[BaseMessage] = [SystemMessage(content=PATCH_SYSTEM_PROMPT)]

    # Include recent chat history (last 5 exchanges max).
    # Exclude the last message — it is the current instruction, already in CHANGE REQUEST below.
    history_to_include = chat_history[:-1] if chat_history else []
    recent = history_to_include[-10:] if len(history_to_include) > 10 else history_to_include
    for msg in recent:
        role = msg.get("role", "user")
        content_text = msg.get("content", "")
        if role == "user":
            messages.append(HumanMessage(content=content_text))
        else:
            messages.append(AIMessage(content=content_text[:1000]))

    # Include Figma design summary if available
    design_section = ""
    if design_summary:
        design_section = f"## ORIGINAL FIGMA DESIGN CONTEXT\n{design_summary}\n\n"

    messages.append(HumanMessage(content=(
        f"{design_section}"
        f"## CURRENT FILES\n{file_listing}\n\n"
        f"## CHANGE REQUEST\n{instruction}\n\n"
        "Output ONLY the changed files as JSON."
    )))

    async for chunk in llm.astream(messages):
        if chunk.content:
            yield chunk.content


def parse_generated_files(raw_response: str) -> tuple[dict[str, str], list[str]]:
    """Parse the LLM JSON response into files dict and dependencies list."""
    # Strip markdown fences if present
    text = raw_response.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else text[3:]
    if text.endswith("```"):
        text = text[:-3]
    text = text.strip()

    data = json.loads(text)
    files = {f["path"]: f["content"] for f in data.get("files", [])}
    deps = data.get("dependencies", [])
    return files, deps


async def generate_summary(
    prompt: str,
    files: dict[str, str],
    is_followup: bool = False,
) -> str:
    """Generate a brief summary of what was built/changed."""
    llm = get_llm()
    file_list = ", ".join(files.keys()) if files else "no files"
    action = "modified" if is_followup else "built"

    messages: list[BaseMessage] = [
        SystemMessage(content=(
            "You are a concise technical writer. Summarize what was just built or changed in 2-3 sentences. "
            "Mention the key components, technologies, and notable features. Be specific but brief."
        )),
        HumanMessage(content=(
            f"User request: {prompt}\n\n"
            f"Action: {action}\n"
            f"Files: {file_list}\n\n"
            "Write a 2-3 sentence summary."
        )),
    ]

    response = await llm.ainvoke(messages)
    return response.content if response.content else ""
