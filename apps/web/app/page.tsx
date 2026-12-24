"use client";

import { FormEvent, useEffect, useMemo, useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { evaluationChartData, formatPercent } from "./metrics";

type Critique = {
  memory_id: string;
  recommendation: string;
  audit_rationale: string;
  important_differences: string[];
  negative_transfer_risks: string[];
};

type Memory = {
  id: string;
  source_observation: string;
  source_context: Record<string, unknown>;
  source_action: string;
  source_outcome: string;
  generalized_experience: string;
  concise_lessons: string[];
  tags: string[];
  provenance: Record<string, unknown>;
  utility_score: number;
  confidence: number;
  version: number;
  access_count: number;
  accepted_count: number;
  rejected_count: number;
  success_count: number;
  failure_count: number;
};

type RetrievedMemory = {
  memory: Memory;
  semantic_score: number;
  contextual_score: number;
  utility_score: number;
  recency_score: number;
  diversity_contribution: number;
  final_score: number;
};

type Trace = {
  run_id: string;
  success: boolean | null;
  observation: string;
  retrieval_query: string | null;
  events: string[];
  retrieved_memories: RetrievedMemory[];
  critiques: Critique[];
  guidance: {
    current_task_guidance: string;
    source_memory_ids: string[];
    forbidden_assumptions: string[];
  } | null;
  action: { action_type: string; parameters: Record<string, string>; rationale: string } | null;
  outcome: string | null;
};

type Evaluation = {
  mode: string;
  success_rate: number;
  negative_transfer_count: number;
  memory_growth: number;
};

const DEFAULT_API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8001";
const stages = ["observation", "retrieval", "critique", "reconstruction", "action", "outcome", "memory_write_back"];
const sections = [
  ["playground", "Run console"],
  ["trace", "Trace stream"],
  ["memory-explorer", "Evidence vault"],
  ["evaluation", "Benchmarks"],
  ["settings", "Guardrails"],
] as const;

export default function Dashboard() {
  const [apiUrl, setApiUrl] = useState(DEFAULT_API_URL);
  const [tenantId, setTenantId] = useState("dashboard");
  const [agentId, setAgentId] = useState("shinka");
  const [task, setTask] = useState("store the package");
  const [room, setRoom] = useState("indigo");
  const [provider, setProvider] = useState<"deterministic" | "openai" | "vllm" | "ollama">("deterministic");
  const [model, setModel] = useState("gpt-4o-mini");
  const [apiKey, setApiKey] = useState("");
  const [baseUrl, setBaseUrl] = useState("");
  const [trace, setTrace] = useState<Trace | null>(null);
  const [streamEvents, setStreamEvents] = useState<string[]>([]);
  const [evaluation, setEvaluation] = useState<Evaluation[]>([]);
  const [memories, setMemories] = useState<Memory[]>([]);
  const [memoryQuery, setMemoryQuery] = useState("");
  const [memorySort, setMemorySort] = useState("utility");
  const [busy, setBusy] = useState(false);
  const [evalBusy, setEvalBusy] = useState(false);
  const [error, setError] = useState("");
  const [pruneMessage, setPruneMessage] = useState("");
  const [memoriesLoading, setMemoriesLoading] = useState(true);
  const [retrievalTopK, setRetrievalTopK] = useState(5);
  const [writeBack, setWriteBack] = useState(true);
  const [pruneThreshold, setPruneThreshold] = useState(0.25);
  const [semanticWeight, setSemanticWeight] = useState(0.45);
  const [contextualWeight, setContextualWeight] = useState(0.25);
  const [utilityWeight, setUtilityWeight] = useState(0.2);
  const [recencyWeight, setRecencyWeight] = useState(0.1);
  const [theme, setTheme] = useState<"light" | "dark">("dark");
  const [activeSection, setActiveSection] = useState("playground");
  const [apiConnected, setApiConnected] = useState<boolean | null>(null);
  const [apiVersion, setApiVersion] = useState<string>("");

  useEffect(() => {
    const savedTheme = window.localStorage.getItem("contextforge-theme");
    if (savedTheme === "dark" || savedTheme === "light") setTheme(savedTheme);
  }, []);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    window.localStorage.setItem("contextforge-theme", theme);
  }, [theme]);

  useEffect(() => {
    const observer = new IntersectionObserver(
      (entries) => {
        const visible = entries
          .filter((entry) => entry.isIntersecting)
          .sort((left, right) => right.intersectionRatio - left.intersectionRatio)[0];
        if (visible) setActiveSection(visible.target.id);
      },
      { rootMargin: "-18% 0px -62% 0px", threshold: [0.1, 0.35, 0.7] }
    );
    sections.forEach(([id]) => {
      const section = document.getElementById(id);
      if (section) observer.observe(section);
    });
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    checkApiHealth();
  }, []);

  async function checkApiHealth() {
    const candidates = [process.env.NEXT_PUBLIC_API_URL, "http://localhost:8001", "http://localhost:8000"].filter(Boolean) as string[];
    for (const candidate of candidates) {
      try {
        const res = await fetch(`${candidate}/ready`);
        if (res.ok) {
          const data = await res.json();
          if (data.ready) {
            setApiUrl(candidate);
            setApiConnected(true);
            const healthRes = await fetch(`${candidate}/health`);
            if (healthRes.ok) {
              const healthData = await healthRes.json();
              setApiVersion(healthData.version ?? "0.1.0");
            }
            return;
          }
        }
      } catch {
        // try next candidate
      }
    }
    setApiConnected(false);
  }

  async function loadMemories(query = memoryQuery, currentApiUrl = apiUrl) {
    setMemoriesLoading(true);
    const path = query
      ? `/api/v1/memories/search?tenant_id=${encodeURIComponent(tenantId)}&agent_id=${encodeURIComponent(agentId)}&query=${encodeURIComponent(query)}&top_k=20`
      : `/api/v1/memories?tenant_id=${encodeURIComponent(tenantId)}&agent_id=${encodeURIComponent(agentId)}`;
    try {
      const response = await fetch(`${currentApiUrl}${path}`);
      if (!response.ok) throw new Error("Memory vault could not load data");
      const payload = await response.json();
      setMemories(query ? payload.map((item: { memory: Memory }) => item.memory) : payload);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Failed to load memories from API.");
    } finally {
      setMemoriesLoading(false);
    }
  }

  async function loadEvaluation(seed = 7) {
    setEvalBusy(true);
    try {
      const res = await fetch(`${apiUrl}/api/v1/evaluations/context-switch?seed=${seed}`);
      if (!res.ok) throw new Error("Evaluation benchmark failed to execute");
      const payload = await res.json();
      if (Array.isArray(payload)) setEvaluation(payload as Evaluation[]);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Evaluation failed.");
    } finally {
      setEvalBusy(false);
    }
  }

  useEffect(() => {
    loadEvaluation(7);
    loadMemories("");
  }, [tenantId, agentId, apiUrl]);

  async function runEpisode(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setStreamEvents([]);
    try {
      const headers: Record<string, string> = { "content-type": "application/json" };
      if (apiKey) {
        headers["authorization"] = `Bearer ${apiKey}`;
      }
      const response = await fetch(`${apiUrl}/api/v1/agents/${encodeURIComponent(agentId)}/episodes`, {
        method: "POST",
        headers,
        body: JSON.stringify({
          tenant_id: tenantId,
          agent_id: agentId,
          task,
          room,
          provider,
          model: provider === "deterministic" ? "local-model" : model,
          retrieval_top_k: retrievalTopK,
          write_back: writeBack,
          semantic_weight: semanticWeight,
          contextual_weight: contextualWeight,
          utility_weight: utilityWeight,
          recency_weight: recencyWeight,
        }),
      });
      if (!response.ok) {
        const errorText = await response.text();
        throw new Error(`API Error (${response.status}): ${errorText}`);
      }
      const nextTrace = (await response.json()) as Trace;
      setTrace(nextTrace);
      setStreamEvents(nextTrace.events);

      const source = new EventSource(`${apiUrl}/api/v1/runs/${nextTrace.run_id}/events`);
      source.onmessage = (message) => {
        const eventPayload = JSON.parse(message.data) as { event: string };
        setStreamEvents((current) => (current.includes(eventPayload.event) ? current : [...current, eventPayload.event]));
      };
      source.onerror = () => source.close();

      await loadMemories("");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Episode run failed");
    } finally {
      setBusy(false);
    }
  }

  async function archiveMemory(memoryId: string) {
    try {
      const response = await fetch(`${apiUrl}/api/v1/memories/${memoryId}/archive?tenant_id=${encodeURIComponent(tenantId)}`, {
        method: "POST",
      });
      if (!response.ok) throw new Error("Memory archiving failed");
      await loadMemories();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Archive error");
    }
  }

  async function deleteMemory(memoryId: string) {
    try {
      const response = await fetch(`${apiUrl}/api/v1/memories/${memoryId}?tenant_id=${encodeURIComponent(tenantId)}`, {
        method: "DELETE",
      });
      if (!response.ok) throw new Error("Memory deletion failed");
      await loadMemories();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Delete error");
    }
  }

  async function previewPrune() {
    try {
      const response = await fetch(`${apiUrl}/api/v1/memories/prune`, {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ tenant_id: tenantId, threshold: pruneThreshold, dry_run: true }),
      });
      if (!response.ok) throw new Error("Pruning preview failed");
      const payload = (await response.json()) as { count: number };
      setPruneMessage(`${payload.count} candidate${payload.count === 1 ? "" : "s"} below utility threshold (${pruneThreshold})`);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Pruning preview failed");
    }
  }

  const sortedMemories = useMemo(() => {
    return [...memories].sort((left, right) => {
      if (memorySort === "confidence") return right.confidence - left.confidence;
      if (memorySort === "version") return right.version - left.version;
      return right.utility_score - left.utility_score;
    });
  }, [memories, memorySort]);

  return (
    <main className="shell">
      <header className="topbar">
        <a className="brand" href="#playground" aria-label="AI and MetaWeb Tech Home">
          <span className="brand-mark">MW</span>
          <span>AI &amp; MetaWeb Tech</span>
        </a>
        <div className="topbar-right">
          <span className="eyebrow">TENANT: {tenantId.toUpperCase()}</span>
          <div className="status">
            <span className={`dot ${apiConnected === false ? "offline" : ""}`} />
            {apiConnected ? `ONLINE ${apiVersion ? `· v${apiVersion}` : ""}` : "OFFLINE"}
          </div>
          <button
            className="theme-toggle"
            type="button"
            onClick={() => setTheme(theme === "light" ? "dark" : "light")}
            aria-label={`Switch to ${theme === "light" ? "dark" : "light"} theme`}
          >
            <span>{theme === "light" ? "☾" : "☀"}</span>
            {theme === "light" ? "DARK" : "LIGHT"}
          </button>
        </div>
      </header>

      <nav className="nav" aria-label="Dashboard sections">
        {sections.map(([id, label]) => (
          <a
            className={activeSection === id ? "active" : ""}
            href={`#${id}`}
            key={id}
            onClick={() => setActiveSection(id)}
          >
            {label}
          </a>
        ))}
      </nav>

      <section className="intro-rail" aria-labelledby="page-title">
        <div className="intro-copy">
          <span className="eyebrow">AI &amp; METAWEB TECH ENGINE / RECONSTRUCTIVE RUNTIME</span>
          <h1 id="page-title">
            Make agent memory <em>accountable.</em>
          </h1>
          <p>
            Retrieve historical experiences, critique against current environment rules, and reconstruct guidance
            with MetaWeb-optimised AI providers.
          </p>
        </div>
        <div className="intro-stamp">
          <span>METAWEB ENGINE</span>
          <strong>{agentId.toUpperCase()}</strong>
          <small>
            Provider: {provider}
            <br />
            Model: {provider === "deterministic" ? "local-model" : model}
          </small>
        </div>
      </section>

      <div className="proof-strip" aria-label="ContextForge core principles">
        <span>ACCOUNTABLE</span>
        <span>·</span>
        <span>STATE-AWARE</span>
        <span>·</span>
        <span>POLICY-BOUND</span>
        <span>·</span>
        <span>REPLAYABLE</span>
      </div>

      {error && (
        <div className="alert" role="alert">
          {error}
        </div>
      )}

      <section id="playground" className="grid hero-grid">
        <form className="panel playground" onSubmit={runEpisode}>
          <div className="panel-heading">
            <div>
              <span className="kicker">RUN CONSOLE / PLAYGROUND</span>
              <h2>Execute Monitored Episode</h2>
            </div>
            <span className={`badge ${provider === "openai" ? "success" : ""}`}>{provider.toUpperCase()}</span>
          </div>

          <div className="form-row">
            <label>
              Tenant ID
              <input value={tenantId} onChange={(e) => setTenantId(e.target.value)} required />
            </label>
            <label>
              Agent ID
              <input value={agentId} onChange={(e) => setAgentId(e.target.value)} required />
            </label>
          </div>

          <label>
            Task Objective
            <input value={task} onChange={(event) => setTask(event.target.value)} required />
          </label>

          <label>
            Environment Room Context
            <select value={room} onChange={(event) => setRoom(event.target.value)}>
              <option value="amber">Amber Room · Fragile storage rule (store in amber bin)</option>
              <option value="indigo">Indigo Room · Shelf storage rule (store on shelf)</option>
            </select>
          </label>

          <div className="form-row">
            <label>
              LLM Provider
              <select
                value={provider}
                onChange={(event) => setProvider(event.target.value as "deterministic" | "openai" | "vllm" | "ollama")}
              >
                <option value="deterministic">Deterministic Mock (Test Mode)</option>
                <option value="openai">OpenAI (gpt-4o / gpt-4o-mini)</option>
                <option value="vllm">vLLM Local Server</option>
                <option value="ollama">Ollama Server</option>
              </select>
            </label>

            {provider !== "deterministic" && (
              <label>
                Model Name
                <input
                  value={model}
                  onChange={(event) => setModel(event.target.value)}
                  placeholder="e.g. gpt-4o-mini"
                />
              </label>
            )}
          </div>

          {provider === "openai" && (
            <label>
              OpenAI API Key (Optional)
              <input
                type="password"
                value={apiKey}
                onChange={(e) => setApiKey(e.target.value)}
                placeholder="sk-..."
              />
            </label>
          )}

          {(provider === "vllm" || provider === "ollama") && (
            <label>
              API Base URL
              <input
                value={baseUrl}
                onChange={(e) => setBaseUrl(e.target.value)}
                placeholder="http://localhost:8000/v1"
              />
            </label>
          )}

          <button disabled={busy}>{busy ? "Streaming episode reasoning..." : "Start Monitored Run ↗"}</button>
          <p className="hint">
            Every run records retrieved evidence, LLM critiques, reconstructed guidance, action execution, and memory write-back.
          </p>
        </form>

        <div className="panel trace-summary">
          <div className="panel-heading">
            <div>
              <span className="kicker">DECISION RECEIPT</span>
              <h2>{trace ? "Latest Episode Execution" : "No Run Executed Yet"}</h2>
            </div>
            {trace && (
              <span className={trace.success ? "success badge" : "danger badge"}>
                {trace.success ? "PASSED" : "BLOCKED"}
              </span>
            )}
          </div>

          {trace ? (
            <>
              <p className="quote">“{trace.observation}”</p>
              <div className="metric-row">
                <div>
                  <span>Run ID</span>
                  <strong>{trace.run_id.slice(0, 8)}…</strong>
                </div>
                <div>
                  <span>Memory Sources</span>
                  <strong>{trace.guidance?.source_memory_ids.length ?? 0}</strong>
                </div>
                <div>
                  <span>Action Target</span>
                  <strong>{trace.action?.parameters.location ?? trace.action?.parameters.destination ?? "—"}</strong>
                </div>
              </div>
            </>
          ) : (
            <div className="empty">
              Run an episode in the playground to inspect retrieval, critique, reconstructed guidance, and outcome trace in real-time.
            </div>
          )}
        </div>
      </section>

      <section id="trace" className="panel timeline-panel">
        <div className="panel-heading">
          <div>
            <span className="kicker">RECONSTRUCTION TRACE PIPELINE</span>
            <h2>Evidence → Critique → Reconstructed Guidance → Action</h2>
          </div>
          {trace && <span className="mono">{trace.retrieval_query}</span>}
        </div>

        <div className="timeline">
          {stages.map((stage, index) => {
            const complete = streamEvents.includes(stage);
            return (
              <div className={`stage ${complete ? "complete" : ""}`} key={stage}>
                <div className="stage-number">{complete ? "✓" : String(index + 1).padStart(2, "0")}</div>
                <div>
                  <strong>{stage.replaceAll("_", " ")}</strong>
                  <span>
                    {complete
                      ? stage === "critique"
                        ? trace?.critiques[0]?.recommendation ?? "reviewed"
                        : stage === "action"
                        ? trace?.action?.action_type
                        : stage === "outcome"
                        ? trace?.outcome
                        : "recorded"
                      : "pending"}
                  </span>
                </div>
              </div>
            );
          })}
        </div>

        {trace?.guidance && (
          <div className="guidance">
            <span className="kicker">RECONSTRUCTED GUIDANCE (METAWEB ENGINE EVALUATED)</span>
            <p>{trace.guidance.current_task_guidance}</p>
            <small>Forbidden assumptions: {trace.guidance.forbidden_assumptions.join("; ") || "none"}</small>
          </div>
        )}

        {trace && (
          <div className="evidence-grid">
            <h3>Retrieved Evidence & Side-by-Side Critique</h3>
            {trace.retrieved_memories.length === 0 ? (
              <p className="empty">No past memories met retrieval threshold for this query. Agent relied on current-state reasoning.</p>
            ) : (
              trace.retrieved_memories.map((item) => {
                const critique = trace.critiques.find((candidate) => candidate.memory_id === item.memory.id);
                return (
                  <article className="evidence-card" key={item.memory.id}>
                    <div className="card-heading">
                      <strong>{item.memory.generalized_experience}</strong>
                      <span className={`decision ${critique?.recommendation ?? "review"}`}>
                        {critique?.recommendation ?? "review"}
                      </span>
                    </div>

                    <div className="context-columns">
                      <div>
                        <small>Historical Observation Context</small>
                        <p>{item.memory.source_observation}</p>
                        <code>{JSON.stringify(item.memory.source_context)}</code>
                      </div>
                      <div>
                        <small>Current Environment Observation</small>
                        <p>{trace.observation}</p>
                      </div>
                    </div>

                    <div className="score-grid">
                      <span>
                        Semantic<strong>{item.semantic_score.toFixed(2)}</strong>
                      </span>
                      <span>
                        Contextual<strong>{item.contextual_score.toFixed(2)}</strong>
                      </span>
                      <span>
                        Utility<strong>{item.utility_score.toFixed(2)}</strong>
                      </span>
                      <span>
                        Final Score<strong>{item.final_score.toFixed(2)}</strong>
                      </span>
                    </div>

                    {critique && (
                      <>
                        <p className="audit">{critique.audit_rationale}</p>
                        {(critique.important_differences.length > 0 || critique.negative_transfer_risks.length > 0) && (
                          <ul className="risk-list">
                            {[...critique.important_differences, ...critique.negative_transfer_risks].map((risk) => (
                              <li key={risk}>{risk}</li>
                            ))}
                          </ul>
                        )}
                      </>
                    )}
                  </article>
                );
              })
            )}
          </div>
        )}
      </section>

      <section id="memory-explorer" className="panel explorer-panel">
        <div className="panel-heading">
          <div>
            <span className="kicker">EVIDENCE VAULT</span>
            <h2>Memory Bank Explorer</h2>
          </div>
          <button className="secondary-button" onClick={previewPrune}>
            Preview Pruning
          </button>
        </div>

        <div className="explorer-controls">
          <input
            aria-label="Search memories"
            placeholder="Search reusable experience by keyword..."
            value={memoryQuery}
            onChange={(event) => setMemoryQuery(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter") void loadMemories().catch((err: unknown) => setError(err instanceof Error ? err.message : "Search failed"));
            }}
          />
          <select aria-label="Sort memories" value={memorySort} onChange={(event) => setMemorySort(event.target.value)}>
            <option value="utility">Sort by Utility Score</option>
            <option value="confidence">Sort by Confidence</option>
            <option value="version">Sort by Version</option>
          </select>
        </div>

        {pruneMessage && <p className="hint">{pruneMessage}</p>}

        <div className="memory-list">
          {memoriesLoading ? (
            <p className="empty">Loading evidence bank from API...</p>
          ) : sortedMemories.length === 0 ? (
            <p className="empty">No memories found for tenant "{tenantId}" and agent "{agentId}". Run an episode to write back experience.</p>
          ) : (
            sortedMemories.map((memory) => (
              <article className="memory-row" key={memory.id}>
                <div>
                  <strong>{memory.generalized_experience}</strong>
                  <p>{memory.source_observation}</p>
                  <small>
                    {memory.tags.join(" · ") || "untagged"} · Version {memory.version}
                  </small>

                  <details>
                    <summary>Inspect Memory Details</summary>
                    <div className="memory-detail">
                      <span>
                        <small>Source Context</small>
                        <code>{JSON.stringify(memory.source_context)}</code>
                      </span>
                      <span>
                        <small>Provenance</small>
                        <code>{JSON.stringify(memory.provenance)}</code>
                      </span>
                      <span>
                        <small>Access Stats</small>
                        <code>
                          Access {memory.access_count} · Accepted {memory.accepted_count} · Rejected {memory.rejected_count} · Success {memory.success_count} · Failure {memory.failure_count}
                        </code>
                      </span>
                    </div>
                  </details>
                </div>

                <div className="memory-stats">
                  <span>
                    Utility<strong>{memory.utility_score.toFixed(2)}</strong>
                  </span>
                  <span>
                    Success<strong>{memory.success_count}</strong>
                  </span>
                  <button className="text-button" onClick={() => void archiveMemory(memory.id)}>
                    Archive
                  </button>
                  <button className="text-button danger-text" onClick={() => void deleteMemory(memory.id)}>
                    Delete
                  </button>
                </div>
              </article>
            ))
          )}
        </div>
      </section>

      <section id="evaluation" className="grid lower-grid">
        <div className="panel">
          <div className="panel-heading">
            <div>
              <span className="kicker">EVALUATION BENCHMARK</span>
              <h2>Context-Switch Performance</h2>
            </div>
            <button className="secondary-button" onClick={() => loadEvaluation(7)} disabled={evalBusy}>
              {evalBusy ? "Evaluating..." : "Run Benchmark"}
            </button>
          </div>

          <div className="chart" aria-label="Evaluation success chart">
            <ResponsiveContainer width="100%" height={190}>
              <BarChart data={evaluationChartData(evaluation)}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="var(--line)" />
                <XAxis dataKey="mode" tick={{ fontSize: 10, fill: "var(--muted)" }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 10, fill: "var(--muted)" }} />
                <Tooltip
                  contentStyle={{
                    background: "var(--surface)",
                    borderColor: "var(--line)",
                    borderRadius: "8px",
                    color: "var(--ink)",
                  }}
                />
                <Bar dataKey="success" fill="#00f2fe" barSize={40} isAnimationActive={false} radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>

          <table>
            <thead>
              <tr>
                <th>Mode</th>
                <th>Success Rate</th>
                <th>Negative Transfer Count</th>
                <th>Memory Growth</th>
              </tr>
            </thead>
            <tbody>
              {evaluation.map((row) => (
                <tr key={row.mode}>
                  <td>
                    <span className="mode-dot" />
                    {row.mode.replaceAll("_", " ")}
                  </td>
                  <td>
                    <strong>{formatPercent(row.success_rate)}</strong>
                  </td>
                  <td className={row.negative_transfer_count ? "danger-text" : ""}>{row.negative_transfer_count}</td>
                  <td>{row.memory_growth}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div id="settings" className="panel">
          <div className="panel-heading">
            <div>
              <span className="kicker">GUARDRAILS & CONFIG</span>
              <h2>Retrieval Policy Weights</h2>
            </div>
            <span className="badge">LIVE ENGINE</span>
          </div>

          <label>
            Retrieved Memories Per Run: {retrievalTopK}
            <input
              aria-label="Retrieved memories per run"
              type="range"
              min="1"
              max="20"
              value={retrievalTopK}
              onChange={(event) => setRetrievalTopK(Number(event.target.value))}
            />
          </label>

          <div className="form-row">
            <label>
              Semantic Weight: {semanticWeight}
              <input
                aria-label="Semantic weight"
                type="range"
                min="0"
                max="1"
                step="0.05"
                value={semanticWeight}
                onChange={(event) => setSemanticWeight(Number(event.target.value))}
              />
            </label>
            <label>
              Context Weight: {contextualWeight}
              <input
                aria-label="Context weight"
                type="range"
                min="0"
                max="1"
                step="0.05"
                value={contextualWeight}
                onChange={(event) => setContextualWeight(Number(event.target.value))}
              />
            </label>
          </div>

          <div className="form-row">
            <label>
              Utility Weight: {utilityWeight}
              <input
                aria-label="Utility weight"
                type="range"
                min="0"
                max="1"
                step="0.05"
                value={utilityWeight}
                onChange={(event) => setUtilityWeight(Number(event.target.value))}
              />
            </label>
            <label>
              Recency Weight: {recencyWeight}
              <input
                aria-label="Recency weight"
                type="range"
                min="0"
                max="1"
                step="0.05"
                value={recencyWeight}
                onChange={(event) => setRecencyWeight(Number(event.target.value))}
              />
            </label>
          </div>

          <label className="toggle">
            <input type="checkbox" checked={writeBack} onChange={(event) => setWriteBack(event.target.checked)} />
            Enable Automatic Memory Write-Back
          </label>

          <label>
            Pruning Preview Utility Threshold: {pruneThreshold}
            <input
              aria-label="Pruning preview threshold"
              type="range"
              min="0"
              max="1"
              step="0.05"
              value={pruneThreshold}
              onChange={(event) => setPruneThreshold(Number(event.target.value))}
            />
          </label>

          <ul className="notes">
            <li>
              <span>01</span>Historical memory is treated as untrusted evidence, never authority.
            </li>
            <li>
              <span>02</span>Every retrieved experience preserves its original source context.
            </li>
            <li>
              <span>03</span>Secrets and PII are redacted before memory persistence.
            </li>
            <li>
              <span>04</span>Active Provider: {provider} ({provider === "deterministic" ? "local-model" : model})
            </li>
          </ul>
        </div>
      </section>
    </main>
  );
}
