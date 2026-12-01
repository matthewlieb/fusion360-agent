#!/usr/bin/env python3
"""Single-prompt smoke test for the live agent path.

Usage:
    .venv/bin/python scripts/smoke_test.py "Create a 60x60x10 mm plate at the origin."

Streams every SDK event to stdout so any failure surfaces clearly.
"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from claude_agent_sdk import (  # noqa: E402
    AssistantMessage,
    ClaudeSDKClient,
    ResultMessage,
    TextBlock,
    ToolResultBlock,
    ToolUseBlock,
)

from agent.main import build_options  # noqa: E402


def _print(*args, **kwargs):
    """Wrap print so streaming output appears live even when stdout is piped."""
    print(*args, **kwargs, flush=True)


async def run_prompts(prompts: list[str]) -> int:
    """Run a sequence of prompts in a SINGLE session so modify-style follow-ups work."""
    options = build_options()
    total_cost = 0.0
    async with ClaudeSDKClient(options=options) as client:
        for i, prompt in enumerate(prompts, start=1):
            print(f"\n\n========== prompt {i}/{len(prompts)} ==========\n{prompt}\n=================================")
            await client.query(prompt)
            async for msg in client.receive_response():
                if isinstance(msg, AssistantMessage):
                    for block in msg.content:
                        if isinstance(block, TextBlock):
                            print(f"\n[assistant] {block.text}")
                        elif isinstance(block, ToolUseBlock):
                            inp = str(block.input)
                            if len(inp) > 1200:
                                inp = inp[:1200] + "…(truncated)"
                            print(f"\n[tool_use] {block.name}  input={inp}")
                        elif isinstance(block, ToolResultBlock):
                            content = block.content
                            if isinstance(content, list):
                                content = " | ".join(
                                    str(c.get("text", "")) if isinstance(c, dict) else str(c)
                                    for c in content
                                )
                            text = str(content)
                            if len(text) > 600:
                                text = text[:600] + "…(truncated)"
                            print(f"\n[tool_result] {text}")
                elif isinstance(msg, ResultMessage):
                    cost = float(getattr(msg, "total_cost_usd", 0.0) or 0.0)
                    total_cost += cost
                    print(
                        f"\n[done #{i}] error={msg.is_error}  cost=${cost:.4f}"
                    )
                    if msg.is_error:
                        print(f"[done.result] {msg.result}")
                        return 1
                    break
    print(f"\n\n==> all done. total cost=${total_cost:.4f}")
    return 0


if __name__ == "__main__":
    if len(sys.argv) > 1:
        prompts = sys.argv[1:]
    else:
        prompts = [
            "Create a 60x60x10 mm plate centered on the origin.",
            "Add a 4x4 grid of 6 mm through-holes on the plate, spaced 12 mm apart, centered on the plate.",
            "Resize the plate to 80x80 mm and shell it out 2 mm from the bottom.",
        ]
    sys.exit(asyncio.run(run_prompts(prompts)))
