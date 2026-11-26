// Only the attempt id is kept in the browser; all answers and drafts live on the server or in memory.
const KEY = 'uc01.attemptId';

export function loadAttemptId(): string | null {
  try {
    return window.localStorage.getItem(KEY);
  } catch {
    return null;
  }
}

export function saveAttemptId(id: string): void {
  try {
    window.localStorage.setItem(KEY, id);
  } catch {
    /* storage unavailable: resume simply will not survive a reload */
  }
}

export function clearAttemptId(): void {
  try {
    window.localStorage.removeItem(KEY);
  } catch {
    /* ignore */
  }
}

/** Client UUID matching the contract pattern ^[A-Za-z0-9_-]{8,64}$. */
export function newRequestId(): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') return crypto.randomUUID();
  return `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 12)}`;
}
