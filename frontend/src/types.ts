export type Strategy = "cost" | "latency" | "capability" | "balanced";
export type Tier = "economy" | "standard" | "premium";
export type Capability = "chat" | "json" | "reasoning";
export type Scenario = "none" | "primary_error" | "primary_rate_limit" | "primary_timeout" | "all_fail";
export type RouteStatus = "in_progress" | "succeeded" | "failed" | "unknown_outcome";
export type AttemptOutcome = "succeeded" | "failed" | "unknown_outcome";

export interface Session {
  tenant_id: string;
  caller_id: string;
  role: "engineer" | "operator";
}

export interface ModelSpec {
  id: string;
  provider: "fixture" | "azure_openai";
  tier: Tier;
  cost_per_1k_tokens: number;
  p50_latency_ms: number;
  quality: number;
  capabilities: Capability[];
  retry_safe: boolean;
  configured: boolean;
  description: string;
}

export interface CandidateScore {
  model_id: string;
  tier: Tier;
  provider: ModelSpec["provider"];
  cost_per_1k_tokens: number;
  p50_latency_ms: number;
  quality: number;
  capabilities: Capability[];
  eligible: boolean;
  reasons: string[];
  scores: Record<string, number>;
  rank: number | null;
}

export interface RoutingDecision {
  strategy: Strategy;
  policy_version: string;
  candidates: CandidateScore[];
  chosen: string | null;
  fallbacks: string[];
  explanation: string;
}

export interface Attempt {
  number: number;
  model_id: string;
  outcome: AttemptOutcome;
  category: string | null;
  code: string | null;
  latency_ms: number;
  retryable: boolean;
}

export interface ErrorInfo {
  category: string;
  code: string;
  message: string;
  retryable: boolean;
}

export interface Usage {
  estimated_input_tokens: number;
  output_tokens: number;
  total_tokens: number;
  estimated_cost_usd: number;
  price_note: string;
}

export interface RouteRecord {
  id: string;
  tenant_id: string;
  caller_id: string;
  purpose: string;
  idempotency_key: string;
  status: RouteStatus;
  strategy: Strategy;
  deadline_ms: number;
  max_fallbacks: number;
  scenario: Scenario;
  decision: RoutingDecision | null;
  chosen_model: string | null;
  output: string | null;
  attempts: Attempt[];
  usage: Usage | null;
  latency_ms: number | null;
  error: ErrorInfo | null;
  request_fingerprint: string;
  request_id: string;
  trace_id: string;
  created_at: string;
  completed_at: string | null;
}

export interface PolicyInput {
  strategy: Strategy;
  max_cost_per_1k_tokens: number | null;
  max_latency_ms: number | null;
  required_capabilities: Capability[];
  allowed_tiers: Tier[];
}

export interface RouteInput {
  tenant_id: string;
  caller_id: string;
  purpose: string;
  prompt: string;
  policy: PolicyInput;
  deadline_ms: number;
  max_fallbacks: number;
  scenario: Scenario;
  contract_version: "p44.v1";
}

export interface LatencyStats {
  p50_ms: number;
  p95_ms: number;
  p99_ms: number;
  mean_ms: number;
  min_ms: number;
  max_ms: number;
}

export interface LoadTestReport {
  schema_version: "p44.loadtest.v1";
  id: string;
  scenario: {
    name: string;
    description: string;
    concurrency: number;
    requests: number;
    seed: number;
    strategy_mix: Record<string, number>;
    injection_mix: Record<string, number>;
    mode: "in_process" | "http";
  };
  environment: { hardware: string; python: string; platform: string };
  started_at: string;
  finished_at: string;
  duration_s: number;
  total: number;
  succeeded: number;
  failed: number;
  unknown_outcome: number;
  error_rate: number;
  throughput_rps: number;
  latency_ms: LatencyStats;
  by_strategy: Record<string, number>;
  by_model: Record<string, number>;
}

export interface TaxonomyEntry {
  category: string;
  retryable: boolean;
  http_status: number;
  meaning: string;
}

export interface ApiOperation {
  path: string;
  method: string;
  summary: string;
}
