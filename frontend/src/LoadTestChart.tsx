import { formatMs, formatPercent, formatRps, latencySeries, niceMax, reportSummary } from "./format";
import type { LoadTestReport } from "./types";

const WIDTH = 560;
const HEIGHT = 240;
const PAD = { top: 20, right: 20, bottom: 40, left: 64 };

/** Bar chart of p50, p95 and p99 latency in milliseconds, with the scale taken from the data. */
export default function LoadTestChart({ report }: { report: LoadTestReport }) {
  const series = latencySeries(report.latency_ms);
  const top = niceMax(series.map((item) => item.value));
  const plotWidth = WIDTH - PAD.left - PAD.right;
  const plotHeight = HEIGHT - PAD.top - PAD.bottom;
  const barWidth = 88;
  return <figure className="load-chart card" aria-label="Latency percentiles">
    <svg viewBox={`0 0 ${WIDTH} ${HEIGHT}`} role="img" aria-labelledby="latency-chart-title">
      <title id="latency-chart-title">Latency p50, p95 and p99 in milliseconds for {report.total} requests</title>
      {[0, 0.25, 0.5, 0.75, 1].map((fraction) => {
        const y = PAD.top + plotHeight - fraction * plotHeight;
        return <g key={fraction}>
          <line x1={PAD.left} x2={WIDTH - PAD.right} y1={y} y2={y} className="grid-line" />
          <text x={PAD.left - 8} y={y + 4} textAnchor="end" className="axis-label">{formatMs(top * fraction)}</text>
        </g>;
      })}
      {series.map((item, index) => {
        const height = (item.value / top) * plotHeight;
        const slot = plotWidth / series.length;
        const x = PAD.left + slot * index + (slot - barWidth) / 2;
        const y = PAD.top + plotHeight - height;
        return <g key={item.label} className="latency-bar" style={{ animationDelay: `${index * 0.15}s` }}>
          <rect x={x} y={y} width={barWidth} height={height} rx={6} className={`bar bar-${item.label}`} />
          <text x={x + barWidth / 2} y={y - 8} textAnchor="middle" className="bar-value">{formatMs(item.value)}</text>
          <text x={x + barWidth / 2} y={HEIGHT - 16} textAnchor="middle" className="axis-label">{item.label}</text>
        </g>;
      })}
    </svg>
    <figcaption>{reportSummary(report)}. Nearest-rank percentiles over {report.total} observed latencies.</figcaption>
  </figure>;
}

export function ThroughputTile({ report }: { report: LoadTestReport }) {
  return <div className="throughput-tile">
    <div><span className="eyebrow">THROUGHPUT</span><strong>{formatRps(report.throughput_rps)}</strong>
      <small>{report.total} requests in {report.duration_s.toFixed(2)} s, concurrency {report.scenario.concurrency}</small></div>
    <div><span className="eyebrow">ERROR RATE</span><strong>{formatPercent(report.error_rate)}</strong>
      <small>{report.failed} failed, {report.unknown_outcome} unknown outcome</small></div>
    <div><span className="eyebrow">HARDWARE</span><strong className="small-strong">{report.environment.hardware}</strong>
      <small>Python {report.environment.python}, {report.scenario.mode.replace("_", " ")}</small></div>
  </div>;
}
