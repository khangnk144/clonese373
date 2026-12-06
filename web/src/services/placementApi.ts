import { ApiError, jsonPost, request } from './api-client';
import type {
  PlacementAnswerInput,
  PlacementBankReport,
  PlacementResultEnvelope,
  PlacementSkill,
  PlacementState,
} from '../types/placement';

// UC-01: every call maps 1:1 to the /api/placement contract. The server owns scoring, branching and bands.
const base = '/api/placement';
const seg = (v: string) => encodeURIComponent(v);
const attemptUrl = (id: string, tail = '') => `${base}/attempts/${seg(id)}${tail}`;

export const placementApi = {
  start: (request_id: string) => request<PlacementState>(`${base}/attempts`, jsonPost({ request_id })),
  get: (id: string) => request<PlacementState>(attemptUrl(id)),
  answer: (id: string, request_id: string, item_id: string, answer: PlacementAnswerInput) =>
    request<PlacementState>(attemptUrl(id, '/answer'), jsonPost({ request_id, item_id, ...answer })),
  submitSection: (id: string, skill: PlacementSkill, request_id: string, text?: string) =>
    request<PlacementState>(
      attemptUrl(id, `/sections/${seg(skill)}/submit`),
      jsonPost({ request_id, confirmed: true, ...(text === undefined ? {} : { text }) }),
    ),
  finalize: (id: string) => request<PlacementResultEnvelope>(attemptUrl(id, '/finalize'), jsonPost()),
  result: (id: string) => request<PlacementResultEnvelope>(attemptUrl(id, '/result')),
  cancel: (id: string, request_id: string) =>
    request<PlacementState>(attemptUrl(id, '/cancel'), jsonPost({ request_id, confirmed: true })),
  trace: (id: string) => request<Record<string, unknown>[]>(attemptUrl(id, '/trace')),
  remove: (id: string) => request<void>(attemptUrl(id), { method: 'DELETE' }),
};

const isRecord = (v: unknown): v is Record<string, unknown> => !!v && typeof v === 'object';
const arr = <T,>(v: unknown): T[] => (Array.isArray(v) ? (v as T[]) : []);

/** The structured 503 bank report, or null when the error is something else. */
export function bankReportOf(e: unknown): PlacementBankReport | null {
  if (!(e instanceof ApiError) || !e.code?.startsWith('placement_bank_') || !isRecord(e.body)) return null;
  const b = e.body;
  const req = isRecord(b.requirements) ? b.requirements : null;
  return {
    code: e.code,
    detail: e.detail,
    requirements: req
      ? {
          cluster_size: Number(req.cluster_size) || 0,
          min_items_per_level: isRecord(req.min_items_per_level)
            ? (req.min_items_per_level as Record<string, number>)
            : {},
        }
      : null,
    missing: arr(b.missing),
    untagged: isRecord(b.untagged) ? (b.untagged as Record<string, number>) : {},
    excluded: arr(b.excluded),
    invalid: arr(b.invalid),
  };
}

/** The result envelope carried by a 502 finalize error, if any. */
export function envelopeOf(e: unknown): PlacementResultEnvelope | null {
  if (!(e instanceof ApiError) || !isRecord(e.body) || !isRecord(e.body.envelope)) return null;
  return e.body.envelope as unknown as PlacementResultEnvelope;
}

export function activeAttemptIdOf(e: unknown): string | null {
  if (!(e instanceof ApiError) || e.code !== 'active_attempt_exists' || !isRecord(e.body)) return null;
  return typeof e.body.attempt_id === 'string' ? e.body.attempt_id : null;
}
