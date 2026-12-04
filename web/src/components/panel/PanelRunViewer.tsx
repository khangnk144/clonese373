import React, { useEffect, useState } from 'react';
import { Loader2 } from 'lucide-react';
import type { TraceEvent } from '../../types';
import type { PanelRun } from '../../types/usecases';
import { ApiError } from '../../services/api-client';
import { panelApi } from '../../services/panel-api';
import { PanelResultView } from './PanelResultView';

type State =
  | { kind: 'loading' }
  | { kind: 'error'; message: string }
  | { kind: 'ready'; run: PanelRun; events: TraceEvent[] };

/** Teacher's read-only view of one panel run (loaded when mounted, so the parent controls laziness). */
export const PanelRunViewer: React.FC<{ runId: string }> = ({ runId }) => {
  const [state, setState] = useState<State>({ kind: 'loading' });

  useEffect(() => {
    let live = true;
    setState({ kind: 'loading' });
    Promise.all([panelApi.get(runId), panelApi.trace(runId)])
      .then(([run, events]) => live && setState({ kind: 'ready', run, events }))
      .catch((e) =>
        live &&
        setState({ kind: 'error', message: e instanceof ApiError ? e.detail : 'Không tải được bản chấm của hội đồng.' })
      );
    return () => {
      live = false;
    };
  }, [runId]);

  if (state.kind === 'loading') {
    return (
      <p className="flex items-center gap-2 text-sm text-[#75606F]">
        <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> Đang tải bản chấm của hội đồng...
      </p>
    );
  }
  if (state.kind === 'error') return <p className="text-sm text-rose-700">{state.message}</p>;
  if (!state.run.result) {
    return <p className="text-sm text-[#75606F]">Lượt chấm này chưa có kết quả của hội đồng.</p>;
  }
  return <PanelResultView run={state.run} result={state.run.result} events={state.events} />;
};
