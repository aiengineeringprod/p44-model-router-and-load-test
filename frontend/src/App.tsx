import { useCallback, useEffect, useState } from "react";
import type { FormEvent } from "react";
import {
  Activity, ArrowDown, BookOpen, Braces, Check, ChevronRight, CircleHelp, Code2, ExternalLink, Gauge,
  GitBranch, Info, Layers, LogOut, Play, Route, Send, ShieldCheck, X,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import Knowledge, { Architecture } from "./Knowledge";
import LoadTestChart, { ThroughputTile } from "./LoadTestChart";
import Quiz from "./Quiz";
import BookLink from "./BookLink";
import { QrCode } from "lucide-react";
import RoutingDecision from "./RoutingDecision";
import { formatMs, formatUsd, statusLabel } from "./format";
import type {
  ApiOperation, Capability, LoadTestReport, ModelSpec, RouteInput, RouteRecord, RoutingDecision as Decision,
  Scenario, Session, Strategy, TaxonomyEntry, Tier,
} from "./types";

const knowledgePages = ["About this Project", "From the Book", "Code Explained", "Tools & Frameworks", "Term Glossary", "API Explorer"];
const workspacePages = ["Route Workbench", "Load Test Lab"];
const strategies: Strategy[] = ["balanced", "cost", "latency", "capability"];
const tiers: Tier[] = ["economy", "standard", "premium"];
const scenarios: Scenario[] = ["none", "primary_error", "primary_rate_limit", "primary_timeout", "all_fail"];

function StatusBadge({ status }: { status: RouteRecord["status"] }) {
  return <span className={`status status-${status}`}><span />{statusLabel(status)}</span>;
}

export default function App() {
  const [page, setPage] = useState("Route Workbench");
  const [key, setKey] = useState("");
  const [keyDraft, setKeyDraft] = useState("");
  const [session, setSession] = useState<Session | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [models, setModels] = useState<ModelSpec[]>([]);
  const [taxonomy, setTaxonomy] = useState<TaxonomyEntry[]>([]);
  const [routes, setRoutes] = useState<RouteRecord[]>([]);
  const [selectedId, setSelectedId] = useState("");
  const [preview, setPreview] = useState<Decision | null>(null);
  const [runKey, setRunKey] = useState("initial");
  const [prompt, setPrompt] = useState("Summarise why deadlines matter for model calls.");
  const [purpose, setPurpose] = useState("Compare routing strategies on one prompt");
  const [strategy, setStrategy] = useState<Strategy>("balanced");
  const [maxCost, setMaxCost] = useState("");
  const [maxLatency, setMaxLatency] = useState("");
  const [needJson, setNeedJson] = useState(false);
  const [needReasoning, setNeedReasoning] = useState(false);
  const [allowedTiers, setAllowedTiers] = useState<Tier[]>(tiers);
  const [deadline, setDeadline] = useState(5000);
  const [maxFallbacks, setMaxFallbacks] = useState(2);
  const [scenario, setScenario] = useState<Scenario>("none");
  const [concurrency, setConcurrency] = useState(8);
  const [requests, setRequests] = useState(200);
  const [seed, setSeed] = useState(7);
  const [reports, setReports] = useState<LoadTestReport[]>([]);
  const [reportId, setReportId] = useState("");
  const [module, setModule] = useState("contracts");
  const [source, setSource] = useState("");
  const [operations, setOperations] = useState<ApiOperation[]>([]);
  const [swagger, setSwagger] = useState(false);

  const api = useCallback(async <T,>(path: string, init?: RequestInit): Promise<T> => {
    const response = await fetch(path, {
      ...init,
      headers: { "Content-Type": "application/json", "X-API-Key": key, ...init?.headers },
    });
    const data = await response.json();
    if (!response.ok) throw new Error(`${data.error?.code || response.status}: ${data.error?.message || "Request failed"}`);
    return data;
  }, [key]);

  useEffect(() => {
    if (!session) return;
    let disposed = false;
    void Promise.all([
      api<ModelSpec[]>("/api/v1/models"), api<TaxonomyEntry[]>("/api/v1/taxonomy"),
      api<RouteRecord[]>("/api/v1/routes"), api<LoadTestReport[]>("/api/v1/loadtests"),
    ]).then(([modelList, taxonomyList, routeList, reportList]) => {
      if (disposed) return;
      setModels(modelList); setTaxonomy(taxonomyList); setRoutes(routeList); setReports(reportList);
      setReportId(reportList[0]?.id ?? "");
    }).catch((failure: unknown) => {
      if (!disposed) setError(failure instanceof Error ? failure.message : "Loading failed");
    });
    return () => { disposed = true; };
  }, [api, session]);

  useEffect(() => {
    if (page !== "Code Explained" || !session) return;
    let disposed = false;
    setSource("");
    api<{ source: string }>(`/api/v1/code/${module}`).then((result) => {
      if (!disposed) setSource(result.source);
    }).catch((failure: unknown) => {
      if (!disposed) setError(failure instanceof Error ? failure.message : "Source loading failed");
    });
    return () => { disposed = true; };
  }, [api, module, page, session]);

  useEffect(() => {
    if (page !== "API Explorer") return;
    let disposed = false;
    fetch("/openapi.json").then((response) => response.json()).then((schema: { paths: Record<string, Record<string, { summary?: string }>> }) => {
      if (!disposed) setOperations(Object.entries(schema.paths).flatMap(([path, methods]) =>
        Object.entries(methods).filter(([method]) => ["get", "post"].includes(method))
          .map(([method, operation]) => ({ path, method, summary: operation.summary || path }))));
    }).catch((failure: unknown) => {
      if (!disposed) setError(failure instanceof Error ? failure.message : "OpenAPI loading failed");
    });
    return () => { disposed = true; };
  }, [page]);

  const connect = async (event: FormEvent) => {
    event.preventDefault(); setBusy(true); setError("");
    try {
      const response = await fetch("/api/v1/session", { headers: { "X-API-Key": keyDraft } });
      const result = await response.json();
      if (!response.ok) throw new Error(result.error?.message || "Connection failed");
      setKey(keyDraft); setKeyDraft(""); setSession(result);
    } catch (failure) { setError(failure instanceof Error ? failure.message : "Connection failed"); }
    finally { setBusy(false); }
  };

  const buildBody = (): RouteInput => ({
    tenant_id: session?.tenant_id ?? "learning-lab",
    caller_id: session?.caller_id ?? "local-engineer",
    purpose,
    prompt,
    policy: {
      strategy,
      max_cost_per_1k_tokens: maxCost ? Number(maxCost) : null,
      max_latency_ms: maxLatency ? Number(maxLatency) : null,
      required_capabilities: [...(needJson ? ["json" as Capability] : []), ...(needReasoning ? ["reasoning" as Capability] : [])],
      allowed_tiers: allowedTiers,
    },
    deadline_ms: deadline,
    max_fallbacks: maxFallbacks,
    scenario,
    contract_version: "p44.v1",
  });

  const runPreview = async () => {
    setBusy(true); setError("");
    try {
      const decision = await api<Decision>("/api/v1/routing/preview", { method: "POST", body: JSON.stringify(buildBody()) });
      setPreview(decision); setRunKey(crypto.randomUUID());
    } catch (failure) { setError(failure instanceof Error ? failure.message : "Preview failed"); }
    finally { setBusy(false); }
  };

  const routeRequest = async () => {
    setBusy(true); setError("");
    try {
      const record = await api<RouteRecord>("/api/v1/routes", {
        method: "POST", headers: { "Idempotency-Key": crypto.randomUUID() }, body: JSON.stringify(buildBody()),
      });
      setSelectedId(record.id); setPreview(record.decision); setRunKey(crypto.randomUUID());
      setRoutes((previous) => [record, ...previous.filter((item) => item.id !== record.id)]);
    } catch (failure) { setError(failure instanceof Error ? failure.message : "Routing failed"); }
    finally { setBusy(false); }
  };

  const runLoadTest = async () => {
    setBusy(true); setError("");
    try {
      const report = await api<LoadTestReport>("/api/v1/loadtests", {
        method: "POST", body: JSON.stringify({ concurrency, requests, seed }),
      });
      setReports((previous) => [report, ...previous]); setReportId(report.id);
    } catch (failure) { setError(failure instanceof Error ? failure.message : "Load test failed"); }
    finally { setBusy(false); }
  };

  const selected = routes.find((item) => item.id === selectedId) ?? routes[0];
  const report = reports.find((item) => item.id === reportId) ?? reports[0];
  const nav = (label: string, Icon: LucideIcon, sub = false) => <button key={label}
    className={`nav-item ${page === label ? "active" : ""} ${sub ? "sub" : ""}`}
    aria-current={page === label ? "page" : undefined} onClick={() => setPage(label)}>
    <Icon size={17} /><span>{label}</span>{page === label && <span className="nav-indicator" />}</button>;

  return <div className="app-shell">
    <aside className="sidebar">
      <div className="brand"><div className="brand-icon"><Layers size={23} /></div><div>AGENT<span>ENGINEERING LABS</span></div></div>
      <div className="project-switch"><span className="project-icon">44</span><div>Model Router<small>Volume 05 / Project 44</small></div><ChevronRight size={15} /></div>
      <nav aria-label="Main navigation">
        <span className="nav-label">WORKSPACE</span>
        {workspacePages.map((label, index) => nav(label, [Route, QrCode, Gauge][index]))}
        <span className="nav-label knowledge-label"><BookOpen size={13} /> KNOWLEDGE BASE</span>
        {knowledgePages.map((label, index) => nav(label, [Info, QrCode, Code2, Layers, BookOpen, Braces][index], true))}
      </nav>
      <div className="sidebar-bottom">
        {nav("Check My Understanding", CircleHelp)}
        <div className="environment"><span className={`connection-dot ${session ? "online" : ""}`} />
          <div>{session ? "Connected workspace" : "Workspace disconnected"}<small>{session ? session.tenant_id : "Connect with your API key"}</small></div>
          {session && <button className="icon-button" aria-label="Disconnect" onClick={() => {
            setKey(""); setSession(null); setModels([]); setRoutes([]); setReports([]); setPreview(null); setSource("");
          }}><LogOut size={15} /></button>}</div>
      </div>
    </aside>
    <div className="main-shell">
      <header className="topbar"><div>Projects <ChevronRight size={13} /> <span>P44</span><ChevronRight size={13} /><strong>{page}</strong></div>
        <span className="top-label"><ShieldCheck size={14} /> Deny-by-default policy</span></header>
      <main>
        {error && <div className="error-banner" role="alert">{error}<button aria-label="Dismiss error" onClick={() => setError("")}><X size={16} /></button></div>}
        {!session && <form className="connection-card card" onSubmit={(event) => { void connect(event); }}>
          <div><strong>Connect to your routing workspace</strong><p>Use P44_API_KEY from your local .env. The key stays in memory and is cleared on refresh.</p></div>
          <label className="sr-only" htmlFor="api-key">API key</label>
          <input id="api-key" type="password" autoComplete="off" placeholder="Enter your API key" value={keyDraft} onChange={(event) => setKeyDraft(event.target.value)} required />
          <button className="primary" disabled={busy}>{busy ? "Connecting..." : "Connect"}</button>
        </form>}

        {page === "Route Workbench" && <section className="fade-in">
          <div className="page-title"><div><span className="eyebrow">PROJECT 44 / ROUTING</span><h1>Route a request. See the decision.</h1>
            <p>Policy removes models first. The strategy ranks what remains. The fallback chain shows what runs if the first choice fails.</p></div>
            <span className="chapter-tag"><Route size={14} /> Chapter 35</span></div>
          <div className="stat-grid">
            {[["CATALOGUE", String(models.length).padStart(2, "0"), "Fixture and configured Azure entries", Layers],
              ["ELIGIBLE NOW", String(preview?.candidates.filter((c) => c.eligible).length ?? 0).padStart(2, "0"), "After the policy gate", ShieldCheck],
              ["ROUTES STORED", String(routes.length).padStart(2, "0"), "Latest 50 in this tenant", Activity],
              ["STRATEGY", strategy, "Ranks eligible models only", GitBranch]].map(([label, value, caption, Icon]) => {
                const MetricIcon = Icon as LucideIcon;
                return <article className="stat-card" key={String(label)}><span>{String(label)}<MetricIcon size={16} /></span><strong>{String(value)}</strong><small>{String(caption)}</small></article>;
              })}
          </div>
          <div className="lab-grid">
            <article className="card configuration">
              <div className="card-heading"><div><span className="eyebrow">01 / POLICY AND PROMPT</span><h2>Request</h2></div><Send size={20} className="teal" /></div>
              <label className="purpose-label">Prompt<textarea aria-label="Prompt" rows={3} maxLength={4000} value={prompt} onChange={(event) => setPrompt(event.target.value)} /></label>
              <div className="form-grid">
                <label>Strategy<select aria-label="Strategy" value={strategy} onChange={(event) => setStrategy(event.target.value as Strategy)}>
                  {strategies.map((item) => <option key={item} value={item}>{item}</option>)}</select></label>
                <label>Injected scenario<select aria-label="Injected scenario" value={scenario} onChange={(event) => setScenario(event.target.value as Scenario)}>
                  {scenarios.map((item) => <option key={item} value={item}>{item}</option>)}</select></label>
                <label>Max cost per 1k tokens<input aria-label="Max cost per 1k tokens" type="number" min={0.0001} max={1} step={0.0001} placeholder="no ceiling" value={maxCost} onChange={(event) => setMaxCost(event.target.value)} /></label>
                <label>Max p50 latency (ms)<input aria-label="Max p50 latency (ms)" type="number" min={10} max={60000} placeholder="no ceiling" value={maxLatency} onChange={(event) => setMaxLatency(event.target.value)} /></label>
                <label>Deadline (ms)<input aria-label="Deadline (ms)" type="number" min={50} max={30000} value={deadline} onChange={(event) => setDeadline(Number(event.target.value))} /></label>
                <label>Max fallbacks<input aria-label="Max fallbacks" type="number" min={0} max={3} value={maxFallbacks} onChange={(event) => setMaxFallbacks(Number(event.target.value))} /></label>
              </div>
              <fieldset className="checks">
                <legend>Required capabilities and tiers</legend>
                <label className="check"><input type="checkbox" checked={needJson} onChange={(event) => setNeedJson(event.target.checked)} /> JSON output</label>
                <label className="check"><input type="checkbox" checked={needReasoning} onChange={(event) => setNeedReasoning(event.target.checked)} /> Reasoning</label>
                {tiers.map((tier) => <label className="check" key={tier}><input type="checkbox" checked={allowedTiers.includes(tier)}
                  onChange={(event) => setAllowedTiers(event.target.checked ? [...allowedTiers, tier] : allowedTiers.filter((item) => item !== tier))} /> {tier} tier</label>)}
              </fieldset>
              <label className="purpose-label">Purpose<input value={purpose} minLength={5} maxLength={200} onChange={(event) => setPurpose(event.target.value)} /></label>
              <p className="muted small">Fixture endpoints answer offline. Azure entries show as not configured until a deployment is set. Injected failures apply to the primary attempt.</p>
              <div className="button-row">
                <button className="secondary" disabled={!session || busy || allowedTiers.length === 0} onClick={() => { void runPreview(); }}>Preview decision</button>
                <button className="primary send-button" disabled={!session || busy || !prompt.trim() || allowedTiers.length === 0} onClick={() => { void routeRequest(); }}>
                  <Play size={13} /> {busy ? "Working..." : "Route request"}</button>
              </div>
            </article>
            <div className="stack">
              <RoutingDecision decision={preview} runKey={runKey} />
              <article className="card evidence-panel">
                <div className="card-heading"><div><span className="eyebrow">EXECUTION EVIDENCE</span><h2>{selected ? selected.chosen_model ?? "No model called" : "No route yet"}</h2></div>
                  {selected && <StatusBadge status={selected.status} />}</div>
                {!selected ? <div className="empty"><ShieldCheck size={36} strokeWidth={1.2} /><h3>Nothing routed yet.</h3><p>Route a request to see the attempts, usage and any error.</p></div> : <>
                  <div className="mini-metrics">
                    <div><strong>{formatMs(selected.latency_ms)}</strong><span>end-to-end</span></div>
                    <div><strong>{selected.attempts.length}</strong><span>attempts</span></div>
                    <div><strong>{selected.usage ? formatUsd(selected.usage.estimated_cost_usd) : "$0"}</strong><span>est. cost</span></div>
                  </div>
                  {selected.output && <pre className="output-block" aria-label="Output">{selected.output}</pre>}
                  <h3 className="panel-subheading">Attempts</h3>
                  <ol className="evidence-list">{selected.attempts.map((attempt) => <li key={attempt.number}>
                    <span className="step-check"><Check size={12} /></span>
                    <div>{attempt.number}. {attempt.model_id}: {attempt.outcome}{attempt.code ? ` (${attempt.code})` : ""} in {formatMs(attempt.latency_ms)}</div></li>)}</ol>
                  {selected.error && <div className="error-card" role="status"><strong>{selected.error.category}</strong><code>{selected.error.code}</code>
                    <p>{selected.error.message}</p><small>Retryable: {selected.error.retryable ? "yes" : "no"}.</small></div>}
                  <div className="receipt-footer"><span>Trace {selected.trace_id.slice(0, 16)}</span><span>Key {selected.idempotency_key.slice(0, 10)}</span></div>
                </>}
              </article>
            </div>
          </div>
          {routes.length > 0 && <article className="card history-table">
            <table><thead><tr><th>Route</th><th>Strategy</th><th>Chosen</th><th>Attempts</th><th>Status</th></tr></thead>
              <tbody>{routes.slice(0, 10).map((item) => <tr key={item.id}>
                <td><button className="text-button" onClick={() => { setSelectedId(item.id); setPreview(item.decision); setRunKey(item.id); }}>{item.id.slice(0, 8)}</button></td>
                <td>{item.strategy}</td><td>{item.chosen_model ?? "none"}</td><td>{item.attempts.length}</td><td><StatusBadge status={item.status} /></td>
              </tr>)}</tbody></table></article>}
          <div className="section-subheading"><div><span className="eyebrow">ONE GATE / ONE STRATEGY PER FILE</span><h2>The routing path</h2></div></div>
          <Architecture />
        </section>}

        {page === "Load Test Lab" && <section className="fade-in">
          <div className="page-title"><div><span className="eyebrow">PERFORMANCE / DECLARED WORKLOAD</span><h1>Load test the router</h1>
            <p>Runs routing-mix-v1 in process with an asyncio generator. Each report records the seed, concurrency, hardware and nearest-rank percentiles from the samples it measured.</p></div></div>
          <div className="lab-grid">
            <article className="card configuration">
              <div className="card-heading"><div><span className="eyebrow">01 / RUN</span><h2>Scenario</h2></div><Gauge size={20} className="teal" /></div>
              <div className="form-grid">
                <label>Concurrency<input aria-label="Concurrency" type="number" min={1} max={64} value={concurrency} onChange={(event) => setConcurrency(Number(event.target.value))} /></label>
                <label>Requests<input aria-label="Requests" type="number" min={10} max={1000} value={requests} onChange={(event) => setRequests(Number(event.target.value))} /></label>
                <label>Seed<input aria-label="Seed" type="number" min={0} value={seed} onChange={(event) => setSeed(Number(event.target.value))} /></label>
              </div>
              <p className="muted small">Mix: 40% balanced, 20% each cost, latency and capability. 30% need JSON. About 10% inject a primary failure. Requires the operator role.</p>
              <button className="primary send-button" disabled={!session || busy} onClick={() => { void runLoadTest(); }}>
                <Play size={13} /> {busy ? "Running..." : "Run load test"}</button>
              {reports.length > 0 && <label className="purpose-label">Report<select aria-label="Report" value={report?.id} onChange={(event) => setReportId(event.target.value)}>
                {reports.map((item) => <option key={item.id} value={item.id}>{item.total} req, c={item.scenario.concurrency}, seed {item.scenario.seed}</option>)}</select></label>}
            </article>
            <article className="card evidence-panel">
              {!report ? <div className="empty"><Gauge size={40} strokeWidth={1.2} /><h3>No report yet.</h3><p>Run the scenario to see p50, p95 and p99 latency and throughput.</p></div> : <>
                <LoadTestChart report={report} />
                <ThroughputTile report={report} />
                <h3 className="panel-subheading">Latency summary (ms)</h3>
                <table className="taxonomy"><thead><tr><th>p50</th><th>p95</th><th>p99</th><th>mean</th><th>min</th><th>max</th></tr></thead>
                  <tbody><tr><td>{report.latency_ms.p50_ms}</td><td>{report.latency_ms.p95_ms}</td><td>{report.latency_ms.p99_ms}</td>
                    <td>{report.latency_ms.mean_ms}</td><td>{report.latency_ms.min_ms}</td><td>{report.latency_ms.max_ms}</td></tr></tbody></table>
                <p className="muted small">By strategy: {Object.entries(report.by_strategy).map(([k, v]) => `${k} ${v}`).join(", ")}. Models: {Object.entries(report.by_model).map(([k, v]) => `${k} ${v}`).join(", ")}.</p>
              </>}
            </article>
          </div>
        </section>}

        {page === "API Explorer" && <section className="fade-in">
          <div className="page-title"><div><span className="eyebrow">VERSIONED CONTRACTS / OPENAPI 3.1</span><h1>API Explorer</h1><p>Every endpoint below is loaded from the running backend's OpenAPI schema.</p></div>
            <a className="secondary" href="/docs" target="_blank" rel="noreferrer">Open Swagger <ExternalLink size={14} /></a></div>
          <div className="notice">Send X-API-Key on protected routes. POST /api/v1/routes also requires Idempotency-Key. Tenant and caller must match the credential. Swagger authorization is separate and is not persisted.</div>
          <div className="api-list">{operations.map((operation) => <article className="card api-row" key={`${operation.method}${operation.path}`}>
            <span className={`http-method ${operation.method}`}>{operation.method.toUpperCase()}</span><div><code>{operation.path}</code><p>{operation.summary}</p></div><Braces size={18} className="muted" />
          </article>)}</div>
          <button className="primary" onClick={() => setSwagger(!swagger)}>{swagger ? "Hide" : "Show"} interactive Swagger <ArrowDown size={15} /></button>
          {swagger && <iframe className="swagger-frame" title="Interactive Swagger API documentation" src="/docs" />}
          <div className="knowledge-grid api-examples">
            <article className="card"><h2>Error taxonomy</h2>
              <table className="taxonomy"><thead><tr><th>Category</th><th>Retry</th><th>Meaning</th></tr></thead><tbody>{taxonomy.map((entry) =>
                <tr key={entry.category}><td><code>{entry.category}</code></td><td>{entry.retryable ? "yes" : "no"}</td><td>{entry.meaning}</td></tr>)}</tbody></table></article>
            <article className="card"><h2>Route a request</h2><pre>{JSON.stringify({
              tenant_id: session?.tenant_id || "learning-lab", caller_id: session?.caller_id || "local-engineer",
              purpose: "Compare routing strategies on one prompt", prompt: "Summarise why deadlines matter.",
              policy: { strategy: "latency", max_latency_ms: 500, required_capabilities: ["json"], allowed_tiers: ["economy", "standard", "premium"] },
              deadline_ms: 5000, max_fallbacks: 2, scenario: "none", contract_version: "p44.v1",
            }, null, 2)}</pre></article>
          </div>
        </section>}

        {knowledgePages.filter((label) => label !== "API Explorer" && label !== "From the Book").includes(page) &&
          <Knowledge page={page} module={module} setModule={setModule} source={source} />}
        {page === "From the Book" && <BookLink />}
        {page === "Check My Understanding" && <Quiz />}
        <footer><span>P44 / Model Router and Load Test</span><span>Fixture endpoints by default. Live Azure not verified. Learning project.</span></footer>
      </main>
    </div>
  </div>;
}

