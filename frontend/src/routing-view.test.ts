import { describe, expect, it } from "vitest";
import { candidateRole, chainFor, eligibleCount, reasonText, revealDelay, scorePercent } from "./routing-view";
import type { CandidateScore, RoutingDecision } from "./types";

const base = (id: string, eligible: boolean, reasons: string[] = []): CandidateScore => ({
  model_id: id, tier: "standard", provider: "fixture", cost_per_1k_tokens: 0.001, p50_latency_ms: 100,
  quality: 0.7, capabilities: ["chat"], eligible, reasons, scores: { total: 0.5 }, rank: eligible ? 1 : null,
});

const decision: RoutingDecision = {
  strategy: "cost", policy_version: "v", candidates: [base("a", true), base("b", true), base("c", false, ["not_configured"])],
  chosen: "a", fallbacks: ["b"], explanation: "cost chose a",
};

describe("routing view", () => {
  it("assigns the chosen, fallback and ineligible roles", () => {
    expect(candidateRole(base("a", true), "a")).toBe("chosen");
    expect(candidateRole(base("b", true), "a")).toBe("fallback");
    expect(candidateRole(base("c", false), "a")).toBe("ineligible");
  });

  it("builds the fallback chain in the order the router will try it", () => {
    expect(chainFor(decision)).toEqual([{ id: "a", position: 0 }, { id: "b", position: 1 }]);
    expect(chainFor({ ...decision, chosen: null, fallbacks: [] })).toEqual([]);
  });

  it("staggers reveals, and removes the stagger when motion is reduced", () => {
    expect(revealDelay(3, false)).toBe("360ms");
    expect(revealDelay(3, true)).toBe("0ms");
  });

  it("clamps scores to a whole percentage and treats missing values as zero", () => {
    expect(scorePercent(0.7349)).toBe(73);
    expect(scorePercent(4)).toBe(100);
    expect(scorePercent(undefined)).toBe(0);
    expect(scorePercent(Number.NaN)).toBe(0);
  });

  it("counts eligible candidates and explains reasons in plain language", () => {
    expect(eligibleCount(decision)).toBe(2);
    expect(reasonText("not_configured")).toBe("not configured in this deployment");
    expect(reasonText("missing_capability:json")).toBe("missing json capability");
    expect(reasonText("over_cost_ceiling")).toBe("above the cost ceiling");
  });
});
