import { useCallback, useRef, useState } from 'react';
import { ApiError } from '../../services/api-client';
import { RESYNC_CODES, describeError } from './placementLabels';

export type PendingStage = 'starting' | 'saving' | 'scoring_cluster' | 'submitting' | 'finalizing' | 'cancelling';
export interface UiError {
  message: string;
  retry?: () => void;
}
export type RunRequest = <T>(
  stage: PendingStage,
  rid: string,
  call: (rid: string) => Promise<T>,
  onOk: (r: T) => void,
  /** Return true when the failure was handled and the generic error banner must not be shown. */
  onFail?: (e: unknown, retry: () => void) => boolean,
) => Promise<void>;

/**
 * One in-flight request at a time (double clicks are ignored). A retry re-sends the SAME request_id,
 * so the server replays the stored response instead of applying the action twice.
 * `onResync` is called for errors that mean the screen no longer matches the server.
 */
export function usePlacementRequest(onResync: (message: string) => void) {
  const [pending, setPending] = useState<PendingStage | null>(null);
  const [error, setError] = useState<UiError | null>(null);
  const busy = useRef(false);
  const resync = useRef(onResync);
  resync.current = onResync;

  const run = useCallback<RunRequest>(async function exec<T>(
    stage: PendingStage,
    rid: string,
    call: (rid: string) => Promise<T>,
    onOk: (r: T) => void,
    onFail?: (e: unknown, retry: () => void) => boolean,
  ): Promise<void> {
    if (busy.current) return;
    busy.current = true;
    setPending(stage);
    setError(null);
    const retry = () => void exec(stage, rid, call, onOk, onFail);
    let result: T;
    try {
      result = await call(rid);
    } catch (e) {
      busy.current = false;
      setPending(null);
      if (onFail?.(e, retry)) return;
      const d = describeError(e);
      if (e instanceof ApiError && e.code && RESYNC_CODES.has(e.code)) resync.current(d.message);
      else setError({ message: d.message, retry: d.retryable ? retry : undefined });
      return;
    }
    busy.current = false;
    setPending(null);
    onOk(result);
  }, []);

  return { pending, error, setError, run };
}
