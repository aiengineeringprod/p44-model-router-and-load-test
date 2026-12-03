import type { CandidateScore, RoutingDecision } from "./types";

export type CandidateRole = "chosen" | "fallback" | "eligible" | "ineligible";

export function candidateRole(candidate: CandidateScore, chosen: string | null): CandidateRole {
  if (!candidate.eligible) return "ineligible";
  if (candidate.model_id === chosen) return "chosen";
  return "fallback";
}

/** The fallback chain as the router will try it: chosen first, then each fallback in order. */
export function chainFor(decision: RoutingDecision): { id: string; position: number }[] {
  const ids = decision.chosen ? [decision.chosen, ...decision.fallbacks] : [];
  return ids.map((id, position) => ({ id, position }));
}

/** Staggered reveal delay so candidates animate in one after another. Reduced motion skips it. */
export function revealDelay(index: number, reducedMotion: boolean, stepMs = 120): string {
  return reducedMotion ? "0ms" : `${index * stepMs}ms`;
}

export function scorePercent(value: number | undefined): number {
  if (value === undefined || Number.isNaN(value)) return 0;
  return Math.round(Math.min(1, Math.max(0, value)) * 100);
}

export function eligibleCount(decision: RoutingDecision): number {
  return decision.candidates.filter((candidate) => candidate.eligible).length;
}

export function reasonText(reason: string): string {
  if (reason === "not_configured") return "not configured in this deployment";
  if (reason === "tier_not_allowed") return "tier not allowed by policy";
  if (reason === "over_cost_ceiling") return "above the cost ceiling";
  if (reason === "over_latency_ceiling") return "above the latency ceiling";
  if (reason.startsWith("missing_capability:")) return `missing ${reason.split(":")[1]} capability`;
  return reason;
}
