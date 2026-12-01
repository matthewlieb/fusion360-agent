# Architecture

## The three layers (concept → Agent SDK primitive → file)

| Concept layer | Agent SDK mechanism | In this repo |
| --- | --- | --- |
| **Knowledge** (RAG) | In-process MCP tool via `@tool` + `create_sdk_mcp_server` | `agent/tools/rag.py` |
| **Skills** (deterministic generators) | Agent Skills: `SKILL.md` + bundled `scripts/`, loaded via `setting_sources`, enabled by `"Skill"` in `allowed_tools` | `.claude/skills/srf-cavity/` |
| **Execution** (CAD, RFP) | External MCP server (Fusion bridge) + custom tools | `agent/tools/cad_fusion.py`, `agent/tools/rfp.py` |

## Diagram

```mermaid
flowchart TD
    subgraph UI[Thin UI / control panel]
        A[Natural-language prompt + output viewer]
    end
    subgraph AGENT["Claude Agent SDK (agent loop, context mgmt, HITL hooks)"]
        B[ClaudeSDKClient]
        C[allowed_tools + permission hooks]
    end
    subgraph KNOW["KNOWLEDGE LAYER — RAG (in-process MCP tool)"]
        D[(Vector store: Chroma default / pgvector adapter)]
    end
    subgraph SKILL["SKILLS LAYER — Agent Skills (.claude/skills/)"]
        E[SKILL.md + scripts/ : deterministic generators]
    end
    subgraph EXEC["EXECUTION LAYER — MCP servers"]
        F[Fusion MCP -> CAD]
        G[SysON / SysML v2 REST -> MBSE  ROADMAP]
        H[RFP generator -> draft  custom tool]
    end
    A --> B --> C
    C --> D
    C --> E
    C --> F
    C --> H
    C -.roadmap.-> G
    E --> F
    D --> H
```

## What's live vs. roadmap in this build

- **Live:** UI → Agent SDK → (RAG tool + cavity Skill) → Fusion MCP (CAD) and RFP tool.
- **Roadmap (architecture only):** SysON / SysML v2 MBSE leg, controls monitoring dashboard. See `roadmap.md`.

## Why this split is real, not aspirational

- The **RAG** layer is a real in-process MCP server registered with the SDK via `create_sdk_mcp_server` — not a hand-rolled context-injection hack. It earns its own `@tool` so the agent decides when to call it.
- The **cavity** generator is an **Agent Skill** under `.claude/skills/`, discoverable through `setting_sources=["project"]` and gated by `"Skill"` in `allowed_tools`. Claude reads the `SKILL.md` frontmatter `description` and auto-invokes the Skill when a cavity request appears. The deterministic Python (`scripts/srf_cavity.py`) ships into Fusion via `fusion_execute` — geometry is **never freehanded by the LLM**.
- **Fusion** is an external stdio MCP server (`ndoo/fusion360-mcp-bridge`) registered in the SDK's MCP config. It exposes `fusion_execute` and `fusion_screenshot`.

## Acceptance criteria

- [ ] `README.md` lets a fresh clone start each component with documented commands.
- [ ] Architecture diagram renders and is screen-shareable.
- [ ] Agent uses Claude Agent SDK with all three layers wired: RAG in-process MCP tool, cavity Agent Skill from `.claude/skills/`, external Fusion MCP server registered and reachable.
- [ ] Phase 1: three natural-language commands reliably drive Fusion end-to-end from a cold start.
- [ ] Phase 2 (if built): cavity Skill is auto-invoked by Claude, is deterministic and parametrized, and its output is labeled simplified/illustrative; RAG demonstrably injects at least one retrieved parameter.
- [ ] Phase 3 (if built): RFP draft generates from the knowledge base with the AI-draft marker.
- [ ] No code path can issue a physical-control/actuation command.
- [ ] All knowledge sources are non-confidential and listed in the manifest.
