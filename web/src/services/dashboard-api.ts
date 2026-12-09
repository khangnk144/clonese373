import { request } from './api-client';

export interface RunSummary {
  run_id: string;
  status: 'success' | 'failed' | 'unfinished';
  model_calls: number;
  tokens: number;
  cost_usd: number | null;
  latency_ms: number | null;
}

export interface Dashboard {
  runs: { total: number; success: number; failed: number; unfinished: number; success_rate: number | null };
  tokens: { total: number; average: number | null; cost_usd: number | null; top_runs: RunSummary[] };
  latency: { p95_ms: number | null; p50_ms: number | null; measured_runs: number };
  tool_errors: { tool: string; error_type: string; count: number }[];
  control: { guardrail: number; access_denied: number; reviews: { pending: number; done: number } };
}

export const getDashboard = () => request<Dashboard>('/api/dashboard');
