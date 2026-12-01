"""In-process MCP tool: draft a markdown RFP / procurement spec section from the corpus.

The tool is intentionally narrow: the operator names a topic and a list of requirement
areas to cover; the tool retrieves grounding passages from the RAG store and asks the
agent's caller to write the prose against them. The marker "AI-generated draft" is
attached by the tool itself so the agent can't accidentally drop it.

If the agent passes ``image_path`` pointing at a PNG under ``data/screenshots/``, the
tool embeds it via the backend's /api/screenshots/ static mount so the React panel can
render the figure inline. The agent is expected to capture the image first via
``fusion_execute`` (``app.activeViewport.saveAsImageFile(<repo>/data/screenshots/<name>.png, w, h)``).
"""
from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path

from claude_agent_sdk import tool

from .rag import get_store

REPO_ROOT = Path(__file__).resolve().parents[2]
SCREENSHOT_DIR = REPO_ROOT / "data" / "screenshots"
DRAWINGS_DIR = REPO_ROOT / "data" / "drawings"
SCREENSHOT_URL_PREFIX = "/api/screenshots"
DRAWINGS_URL_PREFIX = "/api/drawings"
DRAFT_MARKER = "⚠️ **AI-generated draft — requires engineer review.**"


def _safe_url(path: str | None, allowed_dir: Path, url_prefix: str) -> str | None:
    """Map a path under ``allowed_dir`` to a UI-renderable URL.

    Returns None if the path is missing, doesn't resolve under ``allowed_dir``, or
    doesn't exist on disk. We refuse anything outside the allowed directory so a stray
    ``../`` can't surface secrets.
    """
    if not path:
        return None
    p = Path(path).expanduser()
    if not p.is_absolute():
        p = (REPO_ROOT / p).resolve()
    else:
        p = p.resolve()
    try:
        rel = p.relative_to(allowed_dir.resolve())
    except ValueError:
        return None
    if not p.exists():
        return None
    return f"{url_prefix}/{rel.as_posix()}"


def _image_url(image_path: str | None) -> str | None:
    return _safe_url(image_path, SCREENSHOT_DIR, SCREENSHOT_URL_PREFIX)


def _drawing_url(pdf_path: str | None) -> str | None:
    return _safe_url(pdf_path, DRAWINGS_DIR, DRAWINGS_URL_PREFIX)

SECTION_TEMPLATE = """# {topic}

> {marker}
> Generated {timestamp}. All values, tolerances, and references below must be reviewed by a qualified engineer before use in a procurement document.
{image_block}{drawing_block}
## Scope

{scope}

## Requirements

{requirements_block}

## Quality / Documentation

Suppliers shall provide the following with each delivery:

- Material certifications (heat numbers, mill test reports) traceable to ASTM / ASME standards as applicable.
- Dimensional inspection reports with CMM data for all critical features.
- Surface-finish measurements at the locations called out on the drawings.
- Cleanliness and packaging documentation appropriate to vacuum or cryogenic service.

## Submittals

- Detailed proposal addressing each requirement above.
- Reference list of comparable production for accelerator or vacuum-system clients.
- Lead-time and pricing schedule for the quantities listed in Section A.

## Citations (from the non-confidential corpus)

{citations}

---

> {marker}
"""


def _render_requirements(requirements: list[str]) -> str:
    if not requirements:
        return "_Requirements to be specified by the engineer._"
    lines = []
    for i, req in enumerate(requirements, start=1):
        lines.append(f"### R{i}. {req}\n\n_Acceptance criteria: TBD — engineer to specify._\n")
    return "\n".join(lines)


@tool(
    "draft_rfp_section",
    "Draft a markdown RFP / procurement spec section on a given topic with a list of "
    "requirement areas. Grounds the draft in the non-confidential corpus and attaches the "
    "'AI-generated draft' marker. Optional args: `image_path` for a viewport screenshot "
    "(under data/screenshots/) and `drawing_pdf_path` for a manufacturing drawing PDF "
    "(under data/drawings/) — the tool embeds them in the markdown. Use this for "
    "procurement asks like 'draft an RFI for SRF cavity suppliers' or 'draft a materials/"
    "QA requirements section'.",
    {
        "topic": str,
        "requirements": list,
        "scope": str,
        "image_path": str,
        "drawing_pdf_path": str,
    },
)
async def draft_rfp_section(args: dict) -> dict:
    topic: str = args["topic"]
    requirements: list[str] = list(args.get("requirements") or [])
    scope: str = args.get("scope") or (
        "Procurement of the components and services described below in support of "
        "an accelerator-driven system program."
    )
    image_url = _image_url(args.get("image_path"))
    image_block = (
        f"\n![Design preview]({image_url})\n*Figure 1. Design preview captured from Fusion 360.*\n"
        if image_url
        else ""
    )
    drawing_url = _drawing_url(args.get("drawing_pdf_path"))
    drawing_block = (
        f"\n📐 **Manufacturing drawing (PDF):** [`{Path(args['drawing_pdf_path']).name}`]({drawing_url})  \n"
        f"*Native Fusion 360 drawing — 4 views, scaled, with title block. AI-generated draft; "
        f"GD&T tolerances referenced to ASME Y14.5 and must be reviewed by a qualified engineer.*\n"
        if drawing_url
        else ""
    )

    store = get_store()
    grounding = store.query(topic, k=4)
    citations = "\n".join(
        f"- [{i + 1}] {p.source} (similarity {p.score:.2f}): "
        f"{p.text[:160].rstrip()}{'…' if len(p.text) > 160 else ''}"
        for i, p in enumerate(grounding)
    ) or "_No corpus passages retrieved — run `make ingest` and retry._"

    body = SECTION_TEMPLATE.format(
        topic=topic,
        marker=DRAFT_MARKER,
        timestamp=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        scope=scope,
        image_block=image_block,
        drawing_block=drawing_block,
        requirements_block=_render_requirements(requirements),
        citations=citations,
    )
    return {"content": [{"type": "text", "text": body}]}
