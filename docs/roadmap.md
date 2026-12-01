# Roadmap (Phase 4 — architecture only, not built live)

The live build proves the **execution + knowledge + skills** layers. This document describes the two layers we intentionally **did not** wire up to live tools: **MBSE** and **controls monitoring**. Both are real engineering tracks with concrete tooling — they are deferred for credibility and safety reasons, not because the architecture is hand-wavy.

---

## 1. MBSE — SysON + SysML v2

**Track:** systems-of-systems modeling for an accelerator-driven system's interlocking subsystems (accelerator, target/blanket, primary loop, secondary loop, generation, controls, balance-of-plant).

**Tooling we'd use:**

- **SysON** (the open-source SysML v2 web app from Mbeddr / Eclipse) — runs in Docker, serves on `localhost:8080`, persists models in Postgres.
- **SysML v2 REST API** — the canonical query/mutation surface for SysML v2 models; SysON exposes it natively.
- **MCP wrapper** — a thin MCP server around the SysML v2 REST API, exposing read tools (`query_model`, `list_blocks`, `get_block_definition`) and a single, scoped write tool (`propose_change`) that returns a diff the engineer approves out-of-band.
- **FreeCAD ↔ SysML v2** — proof that CAD models can be linked into SysML blocks already exists (the FreeCAD SysML workbench). This is the integration we'd extend so a CAD change in Fusion bumps a parameter on the corresponding SysML block via the MCP wrapper.

**What this unlocks:**

- A natural-language interface over the live system model: *"Show me every block whose thermal budget depends on the primary-loop pump flow rate"* — answered against the model, not from the LLM's head.
- A loop where a CAD change request comes in, the agent fetches the affected SysML block, the engineer reviews the proposed change in SysON, and only then does the agent regenerate the Fusion artifact.

**Why it isn't built yet:** SysON requires Docker + Postgres + a real model authored by engineers. A toy MBSE setup wouldn't credibly represent a real system, and an expert audience would see through it.

---

## 2. Controls monitoring dashboard — read-only, HITL

**Track:** the operator-facing view onto the running plant. **Not** an autonomous-control loop.

**Tooling we'd use:**

- **Data sources:** the existing plant data historian / OPC UA / EPICS layer (whichever the site standardizes on).
- **Streaming layer:** a small read-only service that subscribes to the historian, fans out to the UI via WebSockets.
- **MCP wrapper:** an MCP server that exposes **only read tools** (`get_signal`, `recent_anomalies`, `list_alarms`). No write tools. No tool that can emit a control command. This boundary is enforced in the MCP server itself, not just at the prompt layer.
- **Anomaly flagging:** a separate detector (statistical, eventually ML) that publishes flags into the same read stream; the agent surfaces them but cannot act on them.
- **Human-approved actions:** if/when actions become appropriate, they go through a separate, audited workflow tool — not as an MCP write from the agent.

**What this unlocks:**

- An operator dashboard that lets a physicist ask *"why did the secondary loop pump cavitate at 03:14?"* and get a synthesised answer grounded in historian data and recent alarm context — without ever giving the agent the ability to actuate.
- A clean separation between **observability** (the agent helps with) and **control** (the agent never does).

**Why it isn't built yet:** the only safe version of this is one with a hard architectural prohibition on write access, and a meaningful demo requires real plant data. We surface the architecture and the prohibition as the artifact instead.

---

## Non-goals (still hard, still permanent)

- No autonomous control of physical hardware in any phase. Ever.
- No write tools on the controls MCP server. Read-only by construction.
- No claim that any AI-generated geometry is manufacturing-ready.
- No confidential, proprietary, or export-controlled data anywhere in the system.
