"""Agent loop entry point.

Wires together:

    * external MCP server: Fusion 360 bridge (CAD execution)
    * in-process MCP server: rag_search + draft_rfp_section
    * Agent Skills loaded from .claude/skills/ via setting_sources=["project"]
    * the system prompt from agent/prompts/system.md

Exposes:

    build_options()           - constructs ClaudeAgentOptions
    run_once(prompt) -> str   - convenience: run a single prompt, return final text
    stream_events(prompt)     - async generator of SDK messages for the UI
    main()                    - CLI entry: read prompts from stdin in a loop
"""
from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ClaudeSDKClient,
    ResultMessage,
    TextBlock,
    ToolUseBlock,
    create_sdk_mcp_server,
)
from dotenv import load_dotenv

from .tools import cad_fusion
from .tools.rag import rag_search
from .tools.rfp import draft_rfp_section

REPO_ROOT = Path(__file__).resolve().parents[1]
SYSTEM_PROMPT = (
    (REPO_ROOT / "agent" / "prompts" / "system.md")
    .read_text(encoding="utf-8")
    .replace("{{REPO_ROOT}}", str(REPO_ROOT))
)
ENG_TOOLS_SERVER_NAME = "eng_tools"


def build_options() -> ClaudeAgentOptions:
    load_dotenv()

    eng_tools = create_sdk_mcp_server(
        name=ENG_TOOLS_SERVER_NAME,
        version="0.1.0",
        tools=[rag_search, draft_rfp_section],
    )

    mcp_servers: dict = {ENG_TOOLS_SERVER_NAME: eng_tools}
    allowed: list[str] = [
        "Skill",  # enables Agent Skills from .claude/skills/
        f"mcp__{ENG_TOOLS_SERVER_NAME}__rag_search",
        f"mcp__{ENG_TOOLS_SERVER_NAME}__draft_rfp_section",
    ]

    try:
        mcp_servers[cad_fusion.SERVER_NAME] = cad_fusion.fusion_mcp_config()
        allowed.extend(cad_fusion.ALLOWED_TOOLS)
    except FileNotFoundError as e:
        print(f"[agent] WARNING: Fusion bridge not registered — {e}", file=sys.stderr)

    return ClaudeAgentOptions(
        model=os.environ.get("CLAUDE_MODEL", "claude-sonnet-4-6"),
        system_prompt=SYSTEM_PROMPT,
        mcp_servers=mcp_servers,
        allowed_tools=allowed,
        # Load Agent Skills (and any project-scoped settings) from this repo
        setting_sources=["project"],
        cwd=str(REPO_ROOT),
    )


async def stream_events(prompt: str):
    """Yield raw SDK messages so the UI can render plan/tool-call/result transitions."""
    options = build_options()
    async with ClaudeSDKClient(options=options) as client:
        await client.query(prompt)
        async for msg in client.receive_response():
            yield msg


async def run_once(prompt: str) -> str:
    """Run a single prompt to completion, return concatenated final assistant text."""
    parts: list[str] = []
    async for msg in stream_events(prompt):
        if isinstance(msg, AssistantMessage):
            for block in msg.content:
                if isinstance(block, TextBlock):
                    parts.append(block.text)
                elif isinstance(block, ToolUseBlock):
                    print(f"[tool] {block.name} {block.input}", file=sys.stderr)
        elif isinstance(msg, ResultMessage) and msg.is_error:
            parts.append(f"\n\n[error] {msg.result}")
    return "".join(parts).strip()


async def repl():
    print("fusion360-agent. Ctrl-D / Ctrl-C to exit.\n")
    options = build_options()
    async with ClaudeSDKClient(options=options) as client:
        while True:
            try:
                prompt = input("you> ").strip()
            except (EOFError, KeyboardInterrupt):
                print()
                return
            if not prompt:
                continue
            await client.query(prompt)
            async for msg in client.receive_response():
                if isinstance(msg, AssistantMessage):
                    for block in msg.content:
                        if isinstance(block, TextBlock):
                            sys.stdout.write(block.text)
                            sys.stdout.flush()
                        elif isinstance(block, ToolUseBlock):
                            print(f"\n  [tool: {block.name}] {block.input}", file=sys.stderr)
                elif isinstance(msg, ResultMessage):
                    print()
                    if msg.is_error:
                        print(f"[error] {msg.result}", file=sys.stderr)
                    break


def main() -> None:
    asyncio.run(repl())


if __name__ == "__main__":
    main()
