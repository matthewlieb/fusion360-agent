"""Fusion 360 MCP bridge configuration.

The bridge itself lives in ``vendor/fusion360-mcp-bridge`` (cloned by ``make fusion-bridge``).
We register it as an external stdio MCP server with the Claude Agent SDK; this module just
builds the config dict.

The bridge exposes two tools at the protocol level:

    fusion_execute     - run arbitrary Python with full adsk.* API access inside Fusion
    fusion_screenshot  - capture viewport as a base64 PNG

The Agent SDK namespaces external MCP tools as ``mcp__<server>__<tool>``, so we surface
the two allowed tool names alongside the config to keep them in sync.
"""
from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

SERVER_NAME = "fusion360"

ALLOWED_TOOLS = [
    f"mcp__{SERVER_NAME}__fusion_execute",
    f"mcp__{SERVER_NAME}__fusion_screenshot",
]


def _bridge_python(bridge_path: Path) -> str:
    """Prefer the bridge's own venv (~/venv) so its requirements are satisfied."""
    home_venv = Path.home() / "venv" / "bin" / "python3"
    if home_venv.exists():
        return str(home_venv)
    return shutil.which("python3") or sys.executable


def fusion_mcp_config() -> dict:
    """Return the SDK mcp_servers entry for the Fusion bridge.

    Resolves the bridge path from FUSION_MCP_BRIDGE_PATH (set in .env) or the default
    vendor location. Raises FileNotFoundError early so the operator gets a clear message
    instead of a cryptic SDK failure.
    """
    raw_path = os.environ.get("FUSION_MCP_BRIDGE_PATH", "./vendor/fusion360-mcp-bridge")
    bridge_path = Path(raw_path).expanduser().resolve()
    server_py = bridge_path / "mcp-server" / "server.py"
    if not server_py.exists():
        raise FileNotFoundError(
            f"Fusion MCP bridge not found at {server_py}. "
            "Run `make fusion-bridge` to install it."
        )
    env = {"FUSION_MCP_PORT": os.environ.get("FUSION_MCP_PORT", "7654")}
    return {
        "type": "stdio",
        "command": _bridge_python(bridge_path),
        "args": [str(server_py)],
        "env": env,
    }
