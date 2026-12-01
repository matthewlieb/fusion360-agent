# fusion360-agent

Natural language to real Fusion 360 CAD. A Claude agent plans the work, pulls reference parameters from a small knowledge base, runs deterministic geometry scripts inside a live Fusion session through MCP, then produces a manufacturing drawing and a procurement draft for the part.

## What it does

- **Builds and edits parts from a prompt.** "Make a 100 x 60 x 10 mm plate with four M6 holes" runs as real `adsk.*` Python in the open Fusion document.
- **Grounds engineering specifics in retrieval.** The agent queries a RAG corpus for reference parameters before it builds anything domain-specific.
- **Keeps hard geometry deterministic.** Complex surfaces come from parametrized scripts packaged as Agent Skills. The model picks parameters. It never freehands the math.
- **Generates a native engineering drawing.** Four views, bounding-box dimensions and a title block, exported as PDF from Fusion's drawing workspace.
- **Drafts an RFP or RFI section.** Markdown with the viewport screenshot embedded and the drawing PDF linked.

Every CAD model, drawing and RFP draft is an AI-generated draft that requires engineer review. No code path can actuate physical hardware.

The three-layer pattern applies to any part family: swap the corpus and the skills. The bundled corpus uses only public reference material.

## Architecture

```mermaid
flowchart TD
    subgraph UI[Control panel]
        A[Prompt + live event stream + output viewer]
    end
    subgraph AGENT["Claude Agent SDK"]
        B[ClaudeSDKClient]
        C[allowed_tools]
    end
    subgraph KNOW["Knowledge: RAG (in-process MCP tool)"]
        D[(Chroma by default, pgvector adapter)]
    end
    subgraph SKILL["Skills: .claude/skills/"]
        E[SKILL.md + deterministic scripts]
    end
    subgraph EXEC["Execution: MCP servers"]
        F[Fusion 360 bridge: fusion_execute, fusion_screenshot]
        H[RFP draft tool]
    end
    A --> B --> C
    C --> D
    C --> E
    C --> F
    C --> H
    E --> F
    D --> H
```

| Layer | Agent SDK mechanism | In this repo |
| --- | --- | --- |
| Knowledge (RAG) | In-process MCP tool via `@tool` and `create_sdk_mcp_server` | `agent/tools/rag.py` |
| Skills (deterministic generators) | Agent Skills loaded with `setting_sources=["project"]`, enabled by `"Skill"` in `allowed_tools` | `.claude/skills/` |
| Execution (CAD, documents) | External stdio MCP server (Fusion bridge) plus a custom tool | `agent/tools/cad_fusion.py`, `agent/tools/rfp.py` |

More detail in [`docs/architecture.md`](docs/architecture.md). Planned MBSE (SysML v2) and read-only controls monitoring layers are described in [`docs/roadmap.md`](docs/roadmap.md).

## Prerequisites

- macOS with Python 3.11+ and Node 20+
- Autodesk Fusion 360, installed and signed in (the free personal license works)
- An `ANTHROPIC_API_KEY`
- The [`ndoo/fusion360-mcp-bridge`](https://github.com/ndoo/fusion360-mcp-bridge) add-in (installed by `make fusion-bridge`)

## Quick start

```bash
make install              # venv, Python deps, frontend deps

cp .env.example .env      # then set ANTHROPIC_API_KEY

make fusion-bridge        # clones the bridge into vendor/ and runs its macOS quickstart

# In Fusion 360: Tools > Add-Ins (Shift+S) > FusionMCPBridge > Run
# Check "Run on Startup" so it always loads.

make ingest               # load data/knowledge/ into the vector store
make doctor               # verify the bridge and env
make dev                  # FastAPI backend + React control panel
```

Open <http://localhost:5173>.

`make agent` runs the same agent in a terminal with no UI.

## Things to try

1. `Create a 100 x 60 x 10 mm aluminum plate with a 6 mm hole in each corner.`
2. `Add a 2 mm fillet to the top edges.`
3. `Generate a manufacturing drawing of it.`
4. `What position tolerance notation should the hole pattern use?`
5. `Draft an RFI for machining suppliers and include the drawing.`

## Layout

```
agent/
  main.py             ClaudeSDKClient: MCP config, allowed_tools, skills
  prompts/system.md   system prompt and hard rules
  tools/
    cad_fusion.py     Fusion bridge MCP server config (stdio)
    rag.py            in-process MCP tool: RAG (Chroma, pgvector adapter)
    rfp.py            in-process MCP tool: RFP draft generator
.claude/skills/
  manufacturing-drawing/  native Fusion drawing, exported as PDF
  srf-cavity/             example of a parametric-geometry skill
data/knowledge/       public reference corpus and its provenance manifest
ui/
  backend/            FastAPI: streams agent events over SSE
  frontend/           React control panel (Vite + TypeScript)
scripts/              doctor, smoke test, ingest, RFP to PDF
docs/                 architecture and roadmap
```

## Design rules

- No autonomous control of physical hardware. The agent has no tool that can reach it.
- Generated geometry is never presented as manufacturing-ready.
- GD&T notation comes from the corpus or the user. The agent does not invent it.
- The corpus holds only public, non-confidential material. Each source is listed in `data/knowledge/manifest.md`.

## Related

[nx-agent](https://github.com/matthewlieb/nx-agent) is the Siemens NX counterpart, built on Deep Agents (LangGraph) with a separate read-only QA agent and an automatic repair loop.
