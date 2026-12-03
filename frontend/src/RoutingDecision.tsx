import { Ban, CheckCircle2, GitBranch, Route } from "lucide-react";
import { formatMs } from "./format";
import { candidateRole, chainFor, eligibleCount, reasonText, revealDelay, scorePercent } from "./routing-view";
import type { RoutingDecision as Decision } from "./types";

export function prefersReducedMotion(): boolean {
  return typeof window !== "undefined" && typeof window.matchMedia === "function"
    && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

/**
 * Animated routing decision. Candidates reveal one by one, each score bar grows to its value, the
 * chosen model is highlighted, and the fallback chain draws in order. Changing `runKey` replays it.
 */
export default function RoutingDecision({ decision, runKey }: { decision: Decision | null; runKey: string }) {
  if (!decision) return <article className="card decision-panel">
    <div className="card-heading"><div><span className="eyebrow">ROUTING DECISION</span><h2>Nothing decided yet</h2></div></div>
    <div className="empty"><Route size={40} strokeWidth={1.2} /><h3>Preview or route a request.</h3>
      <p>The candidates, their scores, the chosen model and the fallback chain appear here.</p></div>
  </article>;
  const reduced = prefersReducedMotion();
  const chain = chainFor(decision);
  return <article className="card decision-panel" key={runKey} aria-label="Routing decision">
    <div className="card-heading"><div><span className="eyebrow">ROUTING DECISION / {decision.strategy.toUpperCase()}</span>
      <h2>{decision.chosen ? `Chosen: ${decision.chosen}` : "Denied by policy"}</h2></div>
      <span className="tag">{eligibleCount(decision)} of {decision.candidates.length} eligible</span></div>
    <p className="outcome-sentence">{decision.explanation}</p>
    <ol className="candidate-list">{decision.candidates.map((candidate, index) => {
      const role = candidateRole(candidate, decision.chosen);
      const total = scorePercent(candidate.scores.total);
      return <li key={candidate.model_id} className={`candidate ${role}`} style={{ animationDelay: revealDelay(index, reduced) }}>
        <div className="candidate-head">
          <strong>{candidate.model_id}</strong>
          <span className={`role-pill ${role}`}>{role === "chosen" ? "chosen" : role === "fallback" ? `fallback #${candidate.rank ? candidate.rank - 1 : "-"}` : role === "ineligible" ? "ineligible" : "eligible"}</span>
        </div>
        <small>{candidate.tier} tier, {formatMs(candidate.p50_latency_ms)} p50, ${candidate.cost_per_1k_tokens.toFixed(4)} per 1k tokens, quality {candidate.quality.toFixed(2)}</small>
        {candidate.eligible ? <>
          <div className="score-bar" role="meter" aria-label={`${candidate.model_id} score`} aria-valuemin={0} aria-valuemax={100} aria-valuenow={total}>
            <span style={{ width: `${total}%`, animationDelay: revealDelay(index, reduced, 120) }} />
          </div>
          <div className="score-parts">{Object.entries(candidate.scores).filter(([key]) => key !== "total").map(([key, value]) =>
            <span key={key}>{key} {scorePercent(value)}</span>)}<b>total {total}</b></div>
        </> : <p className="reason-line"><Ban size={13} /> {candidate.reasons.map(reasonText).join("; ")}</p>}
      </li>;
    })}</ol>
    <h3 className="panel-subheading"><GitBranch size={14} /> Fallback chain</h3>
    {chain.length === 0 ? <p className="muted small">No chain: the route is denied before any call.</p> :
      <div className="chain" aria-label="Fallback chain">{chain.map((item, index) => <span key={item.id} className="chain-item">
        <span className={`chain-node ${index === 0 ? "first" : ""}`} style={{ animationDelay: revealDelay(index, reduced, 220) }}>
          {index === 0 && <CheckCircle2 size={13} />}{item.id}</span>
        {index < chain.length - 1 && <span className="chain-arrow" aria-hidden="true">then</span>}
      </span>)}</div>}
  </article>;
}

