import { jsonPost, request } from './api-client';

export type Role = 'learner' | 'teacher';

export interface AuthClass {
  class_id: string;
  name: string;
}

/** Profile of the logged-in account (GET /api/auth/me, POST /api/auth/login). */
export interface AuthUser {
  user_id: string;
  username: string;
  display_name: string;
  role: Role;
  class_ids: string[];
  classes: AuthClass[];
  /** False when the server runs with AUTH_REQUIRED=0 (local demo/tests). */
  auth_required: boolean;
}

export type BandSource = 'ai_estimate' | 'teacher_approved' | 'teacher_adjusted' | 'pending_review' | 'rejected';

/** One score record as a learner may see it: `visible_band` is null while pending or rejected. */
export interface MyRecord {
  record_id: string;
  skill: 'listening' | 'reading' | 'writing' | 'speaking';
  uc: string;
  task: string | null;
  created_at: number;
  visible_band: number | null;
  band_source: BandSource;
  label: string;
  criteria: Record<string, number | null> | null;
  weaknesses: string[];
  review_status: 'not_required' | 'pending' | 'approved' | 'adjusted' | 'rejected';
  teacher_note: string | null;
  estimate_disclaimer: string;
}

export interface MyRecords {
  estimate_disclaimer: string;
  records: MyRecord[];
}

export interface DeleteMyDataResult {
  deleted: Record<string, number>;
  warnings?: string[];
}

export const authApi = {
  me: () => request<AuthUser>('/api/auth/me'),
  login: (username: string, password: string) =>
    request<AuthUser>('/api/auth/login', jsonPost({ username, password })),
  /** Learner self-registration; logs in immediately (same cookie as login). 409 = username taken, 422 = invalid field. */
  register: (username: string, display_name: string, password: string) =>
    request<AuthUser>('/api/auth/register', jsonPost({ username, display_name, password })),
  logout: () => request<{ ok: boolean }>('/api/auth/logout', jsonPost()),
  /** Learner only; the server deletes the caller's own data in every store. */
  deleteMyData: () =>
    request<DeleteMyDataResult>('/api/me/data', {
      method: 'DELETE',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ confirm: true }),
    }),
  myRecords: () => request<MyRecords>('/api/me/records'),
};
