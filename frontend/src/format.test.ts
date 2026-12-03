import { describe, expect, it } from "vitest";
import { barPercent, clamp, formatMs, formatPercent, formatRps, formatUsd, latencySeries, niceMax, statusLabel } from "./format";

describe("formatting", () => {
  it("formats milliseconds and seconds with a clear unit", () => {
    expect(formatMs(5)).toBe("5.00 ms");
    expect(formatMs(240.04)).toBe("240.0 ms");
    expect(formatMs(1500)).toBe("1.50 s");
    expect(formatMs(null)).toBe("not measured");
  });

  it("formats rates, percentages and small dollar amounts", () => {
    expect(formatRps(49.95)).toBe("50.0 req/s");
    expect(formatPercent(0.1)).toBe("10.0%");
    expect(formatUsd(0.00123)).toBe("$0.001230");
  });

  it("clamps bar widths to 0 through 100 percent", () => {
    expect(barPercent(2, 1)).toBe(100);
    expect(barPercent(-1, 1)).toBe(0);
    expect(barPercent(0.5, 1)).toBe(50);
    expect(barPercent(1, 0)).toBe(0);
    expect(clamp(9, 0, 5)).toBe(5);
  });

  it("labels every route status", () => {
    expect(statusLabel("unknown_outcome")).toBe("Unknown outcome");
    expect(statusLabel("succeeded")).toBe("Succeeded");
  });

  it("orders the chart series p50, p95, p99 and picks a round axis maximum", () => {
    const series = latencySeries({ p50_ms: 1, p95_ms: 2, p99_ms: 3, mean_ms: 1, min_ms: 0, max_ms: 3 });
    expect(series.map((item) => item.label)).toEqual(["p50", "p95", "p99"]);
    expect(niceMax([12, 480, 830])).toBe(900);
    expect(niceMax([])).toBe(1);
  });
});
