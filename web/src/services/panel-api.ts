import type { TraceEvent } from '../types';
import type { PanelRun, PanelRunResult } from '../types/usecases';
import { ApiError, jsonPost, request } from './api-client';

const key = (k: string) => encodeURIComponent(k);

/** UC-07: hội đồng chấm hai giám khảo. Band, độ lệch, quyết định moderator do máy chủ tính. */
export const panelApi = {
  run: (item_id: string, essay: string) =>
    request<PanelRunResult>('/api/panel/runs', jsonPost({ item_id, essay })),
  /** Reuse the item and essay of an existing UC-02 attempt. */
  runFromAttempt: (from_attempt_id: string) =>
    request<PanelRunResult>('/api/panel/runs', jsonPost({ from_attempt_id })),
  get: (id: string) => request<PanelRun>(`/api/panel/runs/${key(id)}`),
  trace: (id: string) => request<TraceEvent[]>(`/api/panel/runs/${key(id)}/trace`),
};

/** The run saved by the server when the panel failed (HTTP 502 body `{detail, run, events}`). */
export function failedRun(error: unknown): { run: PanelRun; events: TraceEvent[] } | null {
  if (!(error instanceof ApiError) || error.status !== 502) return null;
  const body = error.body as { run?: PanelRun; events?: TraceEvent[] } | undefined;
  return body?.run ? { run: body.run, events: body.events ?? [] } : null;
}
