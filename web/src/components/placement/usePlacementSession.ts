import { useCallback, useEffect, useRef, useState } from 'react';
import { ApiError } from '../../services/api-client';
import { useAuth } from '../auth/AuthGate';
import { activeAttemptIdOf, bankReportOf, placementApi } from '../../services/placementApi';
import type {
  PlacementAnswerInput,
  PlacementBankReport,
  PlacementSkill,
  PlacementState,
  PlacementTransition,
} from '../../types/placement';
import { clearAttemptId, loadAttemptId, newRequestId, saveAttemptId } from './placementLocalAttempt';
import { describeError } from './placementLabels';
import { usePlacementRequest } from './usePlacementRequest';
import { usePlacementFinalize } from './usePlacementFinalize';
import { pickScreen } from './placementScreen';

export type { PendingStage, UiError } from './usePlacementRequest';
export type { PlacementScreen } from './placementScreen';

/** Owns all server-driven UC-01 state. Every busy label comes from a real in-flight request. */
export function usePlacementSession() {
  const { isAuthenticated, promptLogin } = useAuth();
  const [state, setState] = useState<PlacementState | null>(null);
  const [bankError, setBankError] = useState<PlacementBankReport | null>(null);
  const [conflictId, setConflictId] = useState<string | null>(null);
  const [booting, setBooting] = useState(() => loadAttemptId() !== null);
  const [inRoom, setInRoom] = useState(false);
  const [counting, setCounting] = useState(false);
  const [transition, setTransition] = useState<PlacementTransition | null>(null);
  const [deadlineMs, setDeadlineMs] = useState<number | null>(null);
  const stateRef = useRef<PlacementState | null>(null);
  const deadlineFor = useRef('');

  const applyState = useCallback((s: PlacementState) => {
    if (s.phase === 'cancelled') {
      stateRef.current = null;
      clearAttemptId();
      setState(null);
      setInRoom(false);
      return;
    }
    stateRef.current = s;
    saveAttemptId(s.attempt_id);
    setState(s);
    if (s.transition) setTransition(s.transition);
    if (deadlineFor.current !== s.attempt_id) {
      deadlineFor.current = s.attempt_id;
      setDeadlineMs(Date.now() + (s.suggested_duration_seconds - (s.server_time - s.started_at)) * 1000);
    }
  }, []);

  // Server truth wins: re-read the attempt, then tell the learner why the screen changed.
  const resyncRef = useRef<(message: string) => void>(() => {});
  const { pending, error, setError, run } = usePlacementRequest((m) => resyncRef.current(m));

  const fin = usePlacementFinalize(state, inRoom, run, setError, isAuthenticated, promptLogin);
  const { envelope, setEnvelope, clear: clearFinalize } = fin;

  // Completed attempts carry a result: fetch it before applying so the screen never lands on an empty exam.
  const readAttempt = useCallback(async (id: string) => {
    const s = await placementApi.get(id);
    return { s, env: s.phase === 'completed' && isAuthenticated ? await placementApi.result(id) : null };
  }, [isAuthenticated]);

  resyncRef.current = (message) => {
    const id = stateRef.current?.attempt_id;
    if (!id) return setError({ message });
    readAttempt(id)
      .then(({ s, env }) => {
        applyState(s);
        if (env) setEnvelope(env);
        setError(s.phase === 'completed' || s.phase === 'cancelled' ? null : { message });
      })
      .catch((e) => setError({ message: describeError(e).message }));
  };

  const resetAll = useCallback(() => {
    stateRef.current = null;
    clearAttemptId();
    setState(null);
    clearFinalize();
    setTransition(null);
    setInRoom(false);
    setCounting(false);
    setError(null);
    setConflictId(null);
  }, [clearFinalize, setError]);

  const load = useCallback(
    async (id: string, enter: boolean) => {
      try {
        const { s, env } = await readAttempt(id);
        applyState(s);
        if (env) setEnvelope(env);
        if (enter && s.phase !== 'cancelled') setInRoom(true);
      } catch (e) {
        if (e instanceof ApiError && e.status === 404) resetAll();
        else setError({ message: describeError(e).message });
      }
    },
    [readAttempt, applyState, resetAll, setEnvelope, setError],
  );

  useEffect(() => {
    const id = loadAttemptId();
    if (id) void load(id, false).finally(() => setBooting(false));
  }, [load]);

  const start = useCallback(() => {
    void run(
      'starting',
      newRequestId(),
      placementApi.start,
      (s) => {
        setBankError(null);
        setConflictId(null);
        clearFinalize();
        setTransition(null);
        applyState(s);
        setInRoom(true);
        setCounting(true);
      },
      (e) => {
        const bank = bankReportOf(e);
        const active = activeAttemptIdOf(e);
        if (bank) setBankError(bank);
        if (active) setConflictId(active);
        return !!bank || !!active;
      },
    );
  }, [run, applyState, clearFinalize]);

  const activeAttemptId = state?.attempt_id ?? conflictId;

  const cancel = useCallback(
    (then?: () => void) => {
      const id = activeAttemptId;
      if (!id) return;
      void run('cancelling', newRequestId(), (rid) => placementApi.cancel(id, rid), () => {
        resetAll();
        then?.();
      });
    },
    [activeAttemptId, run, resetAll],
  );

  const answer = useCallback(
    (input: PlacementAnswerInput) => {
      const s = stateRef.current;
      const item = s?.current_item;
      if (!s || !item) return;
      const closesCluster =
        (item.skill === 'reading' || item.skill === 'listening') && !!s.step && s.step.position === s.step.of;
      void run(
        closesCluster ? 'scoring_cluster' : 'saving',
        newRequestId(),
        (rid) => placementApi.answer(s.attempt_id, rid, item.item_id, input),
        applyState,
      );
    },
    [run, applyState],
  );

  const submitSection = useCallback(
    (skill: PlacementSkill, text?: string) => {
      const id = stateRef.current?.attempt_id;
      if (!id) return;
      void run('submitting', newRequestId(), (rid) => placementApi.submitSection(id, skill, rid, text), applyState);
    },
    [run, applyState],
  );

  const screen = pickScreen({ bankError: !!bankError, booting, envelope, state, inRoom, counting });

  return {
    screen,
    state,
    envelope,
    failedEnvelope: fin.failed,
    pending,
    error,
    bankError,
    activeAttemptId,
    transition,
    deadlineMs,
    start,
    startNew: () => (activeAttemptId ? cancel(start) : start()),
    resume: () => activeAttemptId && void load(activeAttemptId, true),
    cancel,
    answer,
    submitSection,
    retryFinalize: fin.retry,
    leave: () => setInRoom(false),
    finishCountdown: () => setCounting(false),
    acknowledgeTransition: () => setTransition(null),
    dismissBankError: () => setBankError(null),
    reset: resetAll,
  };
}

export type PlacementSession = ReturnType<typeof usePlacementSession>;
