import { ArrowRight, BookOpen, CheckCircle2, Code2, GitBranch, Layers, ShieldCheck } from "lucide-react";
import { glossary, tools } from "./knowledge-data";

export const sourceModules = [
  "contracts", "config", "errors", "catalog", "execution", "service", "store", "telemetry", "main",
  "routing_base", "routing_policy", "routing_engine", "routing_cost", "routing_latency", "routing_capability",
  "routing_balanced", "providers_base", "providers_fixture", "providers_azure_openai",
  "loadtest_scenario", "loadtest_runner",
] as const;

const moduleCaptions: Record<string, string> = {
  contracts: "Versioned Pydantic contracts with strict fields, bounded values, the decision and record types, and the load-test report schema.",
  config: "Settings from the environment. Keys are parsed and checked for length. Nothing secret is stored in source.",
  errors: "The error taxonomy and the typed exceptions used by adapters. Messages are fixed strings.",
  catalog: "The model catalogue. Fixture endpoints are always present. Azure entries are configured-only.",
  execution: "The bounded executor: deadline, fallback chain, retry-safety rule and the unknown-outcome stop.",
  service: "Scope check, idempotency, the in-progress record, routing, execution and persistence in one orchestrator.",
  store: "SQLAlchemy models and tenant-filtered queries for route records and load-test reports.",
  telemetry: "Prometheus counters and histograms, plus optional OpenTelemetry export.",
  main: "FastAPI routes, authentication, the error envelope, health checks and the source allowlist.",
  routing_base: "Shared scoring helpers: inverted and direct min-max normalisation and a deterministic tie-break.",
  routing_policy: "The deny-by-default gate. Each violated constraint produces one reason string.",
  routing_engine: "Runs the gate, the chosen strategy and builds the decision with the fallback order.",
  routing_cost: "Cost strategy: cheapest eligible model per token.",
  routing_latency: "Latency strategy: lowest declared p50 among eligible models.",
  routing_capability: "Capability strategy: highest declared quality among eligible models.",
  routing_balanced: "Balanced strategy: a weighted blend of cost, latency and quality.",
  providers_base: "The one adapter interface, and the reply type every adapter returns.",
  providers_fixture: "Offline endpoint with declared latency and injected failures for tests and demos.",
  providers_azure_openai: "Azure OpenAI deployment adapter through LangChain. Retries disabled. Live calls not verified.",
  loadtest_scenario: "The declared routing-mix-v1 workload: seeded payloads, strategy mix and injection mix.",
  loadtest_runner: "Asyncio load generator and the nearest-rank percentile report builder.",
};

export function RoutingFlow() {
  const stages = ["Candidates", "Policy gate", "Strategy", "Fallback order"];
  return <figure className="flow-figure card" aria-label="Routing decision flow">
    <svg viewBox="0 0 760 170" role="img" aria-labelledby="routing-flow-title">
      <title id="routing-flow-title">Catalogue candidates pass the policy gate, are ranked by a strategy, and form a fallback chain</title>
      <path className="flow-track" d="M80 85 H690" />
      <path className="flow-pulse" d="M80 85 H690" />
      {stages.map((label, index) => {
        const x = 80 + index * 203;
        return <g key={label} className="flow-node-group" style={{ animationDelay: `${index * 0.35}s` }}>
          <rect x={x - 66} y={62} width={132} height={46} rx={10} className={index === 1 ? "node-back" : "node-step"} />
          <text x={x} y={90} textAnchor="middle" className="svg-label">{label}</text>
        </g>;
      })}
      <text x={380} y={150} textAnchor="middle" className="svg-caption">ineligible models leave at the gate and never reach the ranking</text>
    </svg>
    <figcaption>The gate is deny-by-default. The strategy only orders what the gate let through.</figcaption>
  </figure>;
}

export function FallbackFlow() {
  const steps = ["Attempt", "Failed?", "Retry-safe?", "Deadline left?", "Next model"];
  return <figure className="flow-figure card" aria-label="Fallback decision loop">
    <svg viewBox="0 0 760 170" role="img" aria-labelledby="fallback-flow-title">
      <title id="fallback-flow-title">Attempt a model, then fall back only if the failure is retryable and the deadline allows</title>
      <path className="flow-track" d="M70 85 H690" />
      <path className="flow-pulse" d="M70 85 H690" />
      {steps.map((label, index) => {
        const x = 70 + index * 155;
        return <g key={label} className="flow-node-group" style={{ animationDelay: `${index * 0.3}s` }}>
          <rect x={x - 56} y={62} width={112} height={46} rx={10} className={index === 4 ? "node-back" : "node-step"} />
          <text x={x} y={90} textAnchor="middle" className="svg-label">{label}</text>
        </g>;
      })}
      <path className="flow-return" d="M690 118 C690 160 70 160 70 118" />
      <text x={380} y={156} textAnchor="middle" className="svg-caption">a timeout on a non-retry-safe endpoint stops here as unknown_outcome</text>
    </svg>
    <figcaption>Fallback is bounded by max_fallbacks and by the route deadline. Unknown outcomes are never retried.</figcaption>
  </figure>;
}

export function Architecture() {
  return <div className="architecture" aria-label="Request passes authentication, policy, a strategy and the bounded executor">
    {[["01", "Authenticate", "Key sets tenant and role"], ["02", "Gate", "Deny by default"],
      ["03", "Rank", "One strategy module"], ["04", "Execute", "Bounded fallback"]].map(
      ([number, title, caption], index) => <div className="arch-pair" key={number}>
        <div className={`arch-node node-${index}`}><span>{number}</span><strong>{title}</strong><small>{caption}</small></div>
        {index < 3 && <ArrowRight className="flow-arrow" size={18} />}
      </div>,
    )}
  </div>;
}

export default function Knowledge({ page, module, setModule, source }: {
  page: string; module: string; setModule: (module: string) => void; source: string;
}) {
  return <section className="fade-in">
    <div className="section-heading"><span className="eyebrow">KNOWLEDGE BASE / P44</span>
      <h1>{page}</h1><p>Choose the model per request, prove the choice, and measure what it costs in latency.</p></div>
    {page === "About this Project" && <>
      <article className="hero knowledge-hero"><div><span className="pill">CHAPTER 35 / PERFORMANCE</span>
        <h2>Pick the model.<br />Explain the pick.<br />Measure the tail.</h2>
        <p>A router applies hard policy first, ranks what remains by one strategy, and falls back in a bounded chain. A load test with a declared workload reports p50, p95 and p99.</p></div>
        <GitBranch size={100} strokeWidth={1} /></article>
      <Architecture />
      <RoutingFlow />
      <FallbackFlow />
      <div className="knowledge-grid">
        <article className="card"><BookOpen className="teal" /><h2>Policy before ranking</h2>
          <p>Cost ceilings, latency ceilings, required capabilities and allowed tiers remove models first. A strategy never sees a model the policy excluded.</p></article>
        <article className="card"><Layers className="teal" /><h2>One strategy per file</h2>
          <p>Cost, latency, capability and balanced are separate modules with one rank function each. Adding a strategy does not touch the gate or the executor.</p></article>
        <article className="card"><ShieldCheck className="teal" /><h2>Unknown is not success</h2>
          <p>A timeout on a non-retry-safe endpoint stops the route as unknown_outcome. It is not retried and it never counts as a success.</p></article>
        <article className="card"><CheckCircle2 className="teal" /><h2>Latency from a run, not a claim</h2>
          <p>The load tool records the scenario, seed, hardware and every sample. The percentiles are nearest-rank values from that run only.</p></article>
      </div></>}
    {page === "Term Glossary" && <div className="glossary-grid">{glossary.map(([term, definition], index) =>
      <article className="card" key={term}><span className="term-number">{String(index + 1).padStart(2, "0")}</span>
        <h2>{term}</h2><p>{definition}</p></article>)}</div>}
    {page === "Tools & Frameworks" && <div className="tools-grid">{tools.map(([name, description, tag]) =>
      <article className="card tool-card" key={name}><span className="tag">{tag}</span><Layers size={24} className="teal" />
        <h2>{name}</h2><p>{description}</p></article>)}</div>}
    {page === "Code Explained" && <>
      <div className="card code-intro"><Code2 className="teal" /><div><h2>Read the code that is actually running</h2>
        <p>These are allowlisted backend modules, read from the API container. Configuration, keys and environment files are never exposed.</p></div></div>
      <div className="tabs module-tabs">{sourceModules.map((name) =>
        <button key={name} className={module === name ? "selected" : ""} onClick={() => setModule(name)}>{name.replace("_", "/")}.py</button>)}</div>
      <div className="code-caption">{moduleCaptions[module]}</div>
      <pre className="source-code"><code>{source || "Connect to the API to load source."}</code></pre>
    </>}
  </section>;
}
