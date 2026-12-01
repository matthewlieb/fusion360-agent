#!/usr/bin/env python3
"""Pre-flight check: env vars, Python deps, Fusion bridge, Chroma store, Fusion add-in running."""
from __future__ import annotations

import os
import socket
import sys
from pathlib import Path

from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[1]

OK = "✓"
WARN = "!"
FAIL = "✗"


def line(symbol: str, label: str, detail: str = "") -> None:
    pad = " " * max(1, 36 - len(label))
    print(f"  {symbol}  {label}{pad}{detail}")


def check_env() -> int:
    load_dotenv(REPO_ROOT / ".env")
    fails = 0
    if os.environ.get("ANTHROPIC_API_KEY", "").startswith("sk-"):
        line(OK, "ANTHROPIC_API_KEY", "set")
    else:
        line(FAIL, "ANTHROPIC_API_KEY", "missing — copy .env.example to .env and fill in")
        fails += 1
    line(OK, "CLAUDE_MODEL", os.environ.get("CLAUDE_MODEL", "claude-sonnet-4-6"))
    line(OK, "RAG_BACKEND", os.environ.get("RAG_BACKEND", "chroma"))
    return fails


def check_python_deps() -> int:
    fails = 0
    for mod in ("claude_agent_sdk", "chromadb", "fastapi", "uvicorn"):
        try:
            __import__(mod)
            line(OK, f"import {mod}")
        except ImportError as e:
            line(FAIL, f"import {mod}", str(e))
            fails += 1
    return fails


def check_bridge_path() -> int:
    bridge = Path(os.environ.get("FUSION_MCP_BRIDGE_PATH", "./vendor/fusion360-mcp-bridge"))
    bridge = bridge.expanduser().resolve()
    server = bridge / "mcp-server" / "server.py"
    if server.exists():
        line(OK, "Fusion bridge server.py", str(server))
        return 0
    line(FAIL, "Fusion bridge server.py", f"not found at {server} — run `make fusion-bridge`")
    return 1


def check_fusion_running() -> int:
    port = int(os.environ.get("FUSION_MCP_PORT", "7654"))
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        try:
            s.connect(("127.0.0.1", port))
            line(OK, f"Fusion add-in on :{port}", "responding (TCP open)")
            return 0
        except OSError:
            line(
                WARN,
                f"Fusion add-in on :{port}",
                "not reachable — open Fusion + Tools > Add-Ins > FusionMCPBridge > Run",
            )
            return 0  # warning, not a hard fail


def check_chroma() -> int:
    persist_dir = Path(os.environ.get("CHROMA_DIR", "./data/.chroma")).resolve()
    line(OK if persist_dir.exists() else WARN, "Chroma persist dir", str(persist_dir))
    return 0


def main() -> int:
    print("fusion360-agent: doctor\n")
    fails = 0
    fails += check_env()
    fails += check_python_deps()
    fails += check_bridge_path()
    fails += check_fusion_running()
    fails += check_chroma()
    print()
    if fails:
        print(f"  {FAIL} {fails} hard check(s) failed.")
        return 1
    print(f"  {OK} all hard checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
