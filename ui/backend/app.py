"""FastAPI backend.

Routes:
    GET  /api/health          - doctor-lite check (env + bridge file present, fusion port open)
    POST /api/chat            - run a prompt; stream SDK events back as Server-Sent Events

The UI (React panel) connects to /api/chat via fetch + ReadableStream. Each SSE event is a
small JSON object describing one transition (assistant_text, tool_use, tool_result, done).
This keeps the event format stable even if we switch SDKs later.
"""
from __future__ import annotations

import json
import os
import socket
from pathlib import Path

from claude_agent_sdk import (
    AssistantMessage,
    ResultMessage,
    TextBlock,
    ToolResultBlock,
    ToolUseBlock,
)
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

# Load .env before the agent module is imported so ANTHROPIC_API_KEY is available
# to anything that reads from os.environ at import time.
load_dotenv()

from agent.main import stream_events  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[2]

app = FastAPI(title="fusion360-agent backend", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve viewport screenshots and manufacturing-drawing PDFs so the React panel can
# render them inline in the RFP markdown via /api/screenshots/* and /api/drawings/*.
SCREENSHOT_DIR = REPO_ROOT / "data" / "screenshots"
DRAWINGS_DIR = REPO_ROOT / "data" / "drawings"
SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
DRAWINGS_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/api/screenshots", StaticFiles(directory=str(SCREENSHOT_DIR)), name="screenshots")
app.mount("/api/drawings", StaticFiles(directory=str(DRAWINGS_DIR)), name="drawings")


class ChatRequest(BaseModel):
    prompt: str


def _fusion_port_open() -> bool:
    port = int(os.environ.get("FUSION_MCP_PORT", "7654"))
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.4)
        try:
            s.connect(("127.0.0.1", port))
            return True
        except OSError:
            return False


@app.get("/api/health")
def health() -> dict:
    bridge_path = Path(
        os.environ.get("FUSION_MCP_BRIDGE_PATH", "./vendor/fusion360-mcp-bridge")
    ).expanduser().resolve()
    return {
        "ok": True,
        "anthropic_key_set": bool(os.environ.get("ANTHROPIC_API_KEY", "").startswith("sk-")),
        "model": os.environ.get("CLAUDE_MODEL", "claude-sonnet-4-6"),
        "fusion_bridge_installed": (bridge_path / "mcp-server" / "server.py").exists(),
        "fusion_addin_responding": _fusion_port_open(),
        "rag_backend": os.environ.get("RAG_BACKEND", "chroma"),
    }


def _sse(event: dict) -> str:
    return f"data: {json.dumps(event, default=str)}\n\n"


@app.post("/api/chat")
async def chat(req: ChatRequest):
    async def gen():
        try:
            async for msg in stream_events(req.prompt):
                if isinstance(msg, AssistantMessage):
                    for block in msg.content:
                        if isinstance(block, TextBlock):
                            yield _sse({"type": "assistant_text", "text": block.text})
                        elif isinstance(block, ToolUseBlock):
                            yield _sse(
                                {
                                    "type": "tool_use",
                                    "name": block.name,
                                    "input": block.input,
                                    "id": block.id,
                                }
                            )
                        elif isinstance(block, ToolResultBlock):
                            content = block.content
                            if isinstance(content, list):
                                # Extract text blocks; truncate large payloads (e.g. base64 PNGs)
                                parts = []
                                for c in content:
                                    if isinstance(c, dict) and c.get("type") == "text":
                                        parts.append(c.get("text", ""))
                                    elif isinstance(c, dict) and c.get("type") == "image":
                                        parts.append("[image returned]")
                                content = "\n".join(parts)
                            text = str(content)
                            if len(text) > 4000:
                                text = text[:4000] + "…(truncated)"
                            yield _sse(
                                {
                                    "type": "tool_result",
                                    "tool_use_id": getattr(block, "tool_use_id", None),
                                    "is_error": getattr(block, "is_error", False),
                                    "text": text,
                                }
                            )
                elif isinstance(msg, ResultMessage):
                    yield _sse(
                        {
                            "type": "done",
                            "is_error": bool(msg.is_error),
                            "result": str(msg.result) if msg.result else "",
                            "cost_usd": float(getattr(msg, "total_cost_usd", 0.0) or 0.0),
                        }
                    )
        except Exception as e:
            yield _sse({"type": "error", "error": repr(e)})

    return StreamingResponse(gen(), media_type="text/event-stream")
