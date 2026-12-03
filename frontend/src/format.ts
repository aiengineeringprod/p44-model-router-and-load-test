import type { LatencyStats, LoadTestReport, RouteRecord } from "./types";

export function clamp(value: number, low: number, high: number): number {
  return Math.min(high, Math.max(low, value));
}

export function formatMs(ms: number | null | undefined): string {
  if (ms === null || ms === undefined || Number.isNaN(ms)) return "not measured";
  if (ms >= 1000) return `${(ms / 1000).toFixed(2)} s`;
  return `${ms.toFixed(ms < 10 ? 2 : 1)} ms`;
}

export function formatRps(rps: number): string {
  return `${rps.toFixed(1)} req/s`;
}

export function formatPercent(ratio: number): string {
  return `${(ratio * 100).toFixed(1)}%`;
}

export function formatUsd(usd: number): string {
  return `$${usd.toFixed(6)}`;
}

export function barPercent(value: number, max = 1): number {
  if (max <= 0) return 0;
  return Math.round(clamp(value / max, 0, 1) * 100);
}

export function statusLabel(status: RouteRecord["status"]): string {
  return {
    in_progress: "In progress",
    succeeded: "Succeeded",
    failed: "Failed",
    unknown_outcome: "Unknown outcome",
  }[status];
}

export function latencySeries(stats: LatencyStats): { label: string; value: number }[] {
  return [
    { label: "p50", value: stats.p50_ms },
    { label: "p95", value: stats.p95_ms },
    { label: "p99", value: stats.p99_ms },
  ];
}

export function niceMax(values: number[]): number {
  const top = Math.max(0, ...values);
  if (top === 0) return 1;
  const magnitude = 10 ** Math.floor(Math.log10(top));
  return Math.ceil(top / magnitude) * magnitude;
}

export function reportSummary(report: LoadTestReport): string {
  return `${report.total} requests at concurrency ${report.scenario.concurrency}, ${formatRps(report.throughput_rps)}, error rate ${formatPercent(report.error_rate)}`;
}
