import { useCallback, useEffect, useRef, useState } from 'react';
import { envelopeOf, placementApi } from '../../services/placementApi';
import type { PlacementResultEnvelope, PlacementState } from '../../types/placement';
import { describeError } from './placementLabels';
import { newRequestId } from './placementLocalAttempt';
import type { RunRequest, UiError } from './usePlacementRequest';

export const hasResult = (e: PlacementResultEnvelope | null): e is PlacementResultEnvelope =>
  !!e && !!e.result && (e.status === 'ready' || e.status === 'incomplete');

/** Calls finalize once per attempt when the server reports phase "finalizing"; retry is manual. */
export function usePlacementFinalize(
  state: PlacementState | null,
  inRoom: boolean,
  run: RunRequest,
  setError: (e: UiError | null) => void,
) {
  const [envelope, setEnvelope] = useState<PlacementResultEnvelope | null>(null);
  const [failed, setFailed] = useState<PlacementResultEnvelope | null>(null);
  const requestedFor = useRef('');

  const finalize = useCallback(
    (id: string) => {
      setFailed(null);
      void run(
        'finalizing',
        newRequestId(),
        () => placementApi.finalize(id),
        (env) => {
          setFailed(hasResult(env) ? null : env);
          setEnvelope(env);
        },
        (e, retry) => {
          const env = envelopeOf(e);
          if (env) setFailed(env);
          setError({ message: describeError(e).message, retry });
          return true;
        },
      );
    },
    [run, setError],
  );

  useEffect(() => {
    if (state?.phase !== 'finalizing' || !inRoom || requestedFor.current === state.attempt_id) return;
    requestedFor.current = state.attempt_id;
    finalize(state.attempt_id);
  }, [state, inRoom, finalize]);

  const clear = useCallback(() => {
    setEnvelope(null);
    setFailed(null);
    requestedFor.current = '';
  }, []);

  const retry = useCallback(() => {
    if (state) finalize(state.attempt_id);
  }, [state, finalize]);

  return { envelope, setEnvelope, failed, retry, clear };
}
