import { useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

type AgentEvent =
  | { type: "assistant_text"; text: string }
  | { type: "tool_use"; name: string; input: Record<string, unknown>; id: string }
  | { type: "tool_result"; tool_use_id?: string; is_error?: boolean; text: string }
  | { type: "done"; is_error: boolean; result: string; cost_usd: number }
  | { type: "error"; error: string };

type Health = {
  anthropic_key_set: boolean;
  model: string;
  fusion_bridge_installed: boolean;
  fusion_addin_responding: boolean;
  rag_backend: string;
};

const PRESETS: { tag: string; prompt: string }[] = [
  { tag: "CAD", prompt: "Create a 60 × 60 × 10 mm mounting plate centered on the origin." },
  { tag: "CAD", prompt: "Add a 4×4 grid of 6 mm through-holes spaced 12 mm apart on the plate." },
  { tag: "CAD", prompt: "Resize the plate to 80 × 80 mm and shell it out 2 mm." },
  { tag: "Cavity", prompt: "Generate a 3-cell SRF cavity tuned near 1.3 GHz." },
  { tag: "Drawing", prompt: "Generate a manufacturing drawing of the current body with bounding-box dimensions." },
  {
    tag: "RFP",
    prompt:
      "Draft an RFI section for the current Fusion body — include an isometric preview and a manufacturing drawing PDF, with material grade, surface finish, dimensional tolerance, and QA documentation requirements. Use ASME Y14.5 conventions for any GD&T callouts.",
  },
  { tag: "Vision", prompt: "Take an isometric screenshot of the current design." },
];

function HealthRail({ health }: { health: Health | null }) {
  if (!health) return null;
  const tile = (label: string, value: string, ok: boolean) => (
    <div className="tile">
      <div className="h">{label}</div>
      <div className={`v ${ok ? "ok" : "warn"}`}>{value}</div>
    </div>
  );
  return (
    <>
      <h2>System</h2>
      {tile("API key", health.anthropic_key_set ? "set" : "missing", health.anthropic_key_set)}
      {tile("Model", health.model, true)}
      {tile(
        "Fusion bridge",
        health.fusion_bridge_installed ? "installed" : "not installed",
        health.fusion_bridge_installed,
      )}
      {tile(
        "Fusion add-in",
        health.fusion_addin_responding ? "responding" : "offline",
        health.fusion_addin_responding,
      )}
      {tile("RAG backend", health.rag_backend, true)}
      <h2 style={{ marginTop: 18 }}>Controls monitor (roadmap)</h2>
      <div className="tile" style={{ opacity: 0.6 }}>
        <div className="h">Read-only view</div>
        <div className="v">— not wired —</div>
        <div style={{ fontSize: 11, color: "var(--muted)", marginTop: 6 }}>
          MBSE + plant historian are roadmap. See <code>docs/roadmap.md</code>.
        </div>
      </div>
    </>
  );
}

function EventView({ event }: { event: AgentEvent }) {
  if (event.type === "assistant_text") {
    return (
      <div className="event assistant_text">
        <div className="label">assistant</div>
        <div className="body markdown">
          <ReactMarkdown remarkPlugins={[remarkGfm]}>{event.text}</ReactMarkdown>
        </div>
      </div>
    );
  }
  if (event.type === "tool_use") {
    return (
      <div className="event tool_use">
        <div className="label">→ tool: {event.name}</div>
        <div className="body">{JSON.stringify(event.input, null, 2)}</div>
      </div>
    );
  }
  if (event.type === "tool_result") {
    return (
      <div className={`event tool_result ${event.is_error ? "error" : ""}`}>
        <div className="label">← result{event.is_error ? " (error)" : ""}</div>
        <div className="body">{event.text}</div>
      </div>
    );
  }
  if (event.type === "done") {
    return (
      <div className="event done">
        <div className="body">
          done {event.is_error ? "(error: " + event.result + ")" : ""} · ${event.cost_usd.toFixed(4)}
        </div>
      </div>
    );
  }
  return (
    <div className="event error">
      <div className="label">error</div>
      <div className="body">{event.error}</div>
    </div>
  );
}

export function App() {
  const [prompt, setPrompt] = useState("");
  const [events, setEvents] = useState<AgentEvent[]>([]);
  const [running, setRunning] = useState(false);
  const [health, setHealth] = useState<Health | null>(null);
  const eventsRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    fetch("/api/health")
      .then((r) => r.json())
      .then(setHealth)
      .catch(() => setHealth(null));
  }, []);

  useEffect(() => {
    if (eventsRef.current) {
      eventsRef.current.scrollTop = eventsRef.current.scrollHeight;
    }
  }, [events]);

  async function run(p?: string) {
    const text = (p ?? prompt).trim();
    if (!text || running) return;
    setRunning(true);
    setEvents((e) => [...e, { type: "assistant_text", text: `**you:** ${text}` }]);

    try {
      const resp = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ prompt: text }),
      });
      if (!resp.body) throw new Error("no stream body");
      const reader = resp.body.getReader();
      const decoder = new TextDecoder();
      let buf = "";
      // eslint-disable-next-line no-constant-condition
      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buf += decoder.decode(value, { stream: true });
        const lines = buf.split("\n\n");
        buf = lines.pop() ?? "";
        for (const chunk of lines) {
          const dataLine = chunk.split("\n").find((l) => l.startsWith("data:"));
          if (!dataLine) continue;
          try {
            const evt = JSON.parse(dataLine.slice(5).trim()) as AgentEvent;
            setEvents((e) => [...e, evt]);
          } catch {
            // ignore malformed
          }
        }
      }
    } catch (e) {
      setEvents((ev) => [...ev, { type: "error", error: String(e) }]);
    } finally {
      setRunning(false);
      setPrompt("");
    }
  }

  return (
    <div className="app">
      <div className="header">
        <div>
          <h1>Fusion 360 Agent · Agentic Engineering Automation</h1>
          <div className="sub">Three layers: knowledge · skills · execution</div>
        </div>
        <div className="health">
          <span>
            <span
              className={`dot ${
                health?.anthropic_key_set && health?.fusion_addin_responding
                  ? "ok"
                  : health?.anthropic_key_set
                    ? "warn"
                    : "err"
              }`}
            />
            {health?.fusion_addin_responding ? "Fusion online" : "Fusion offline"}
          </span>
        </div>
      </div>

      <div className="sidebar">
        <h2>Preset prompts</h2>
        {PRESETS.map((p, i) => (
          <button key={i} className="preset" onClick={() => run(p.prompt)} disabled={running}>
            <span className="tag">{p.tag}</span>
            {p.prompt}
          </button>
        ))}
      </div>

      <div className="main">
        <div className="events" ref={eventsRef}>
          {events.length === 0 ? (
            <div style={{ color: "var(--muted)", fontSize: 13 }}>
              Pick a preset on the left, or type a prompt below. The agent will plan, call tools
              (Fusion CAD, RAG, RFP drafter, or the SRF cavity skill), and stream the result here.
            </div>
          ) : (
            events.map((e, i) => <EventView key={i} event={e} />)
          )}
        </div>
        <div className="prompt-bar">
          <textarea
            placeholder="Ask the agent to model a part, retrieve a spec, generate a cavity, or draft an RFP section..."
            value={prompt}
            disabled={running}
            onChange={(e) => setPrompt(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) {
                e.preventDefault();
                run();
              }
            }}
          />
          <button onClick={() => run()} disabled={running || !prompt.trim()}>
            {running ? "…" : "Run"}
          </button>
        </div>
      </div>

      <div className="rail">
        <HealthRail health={health} />
      </div>
    </div>
  );
}
