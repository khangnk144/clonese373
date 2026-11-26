import React from 'react';
import { Loader2 } from 'lucide-react';
import { usePlacementSession } from '../placement/usePlacementSession';
import { PlacementIntro } from '../placement/PlacementIntro';
import { PlacementCountdown } from '../placement/PlacementCountdown';
import { PlacementRoom } from '../placement/PlacementRoom';
import { PlacementFinalizing } from '../placement/PlacementFinalizing';
import { PlacementResultView } from '../placement/PlacementResultView';
import { PlacementBankError } from '../placement/PlacementBankError';
import '../placement/placement.css';
import '../placement/placement-intro.css';
import '../placement/placement-intro-sections.css';
import '../placement/placement-bank-error.css';
import '../placement/placement-overlay.css';
import '../placement/placement-exam-shell.css';
import '../placement/placement-question.css';
import '../placement/placement-reading-split.css';
import '../placement/placement-answer-inputs.css';
import '../placement/placement-footer-dialog.css';
import '../placement/placement-result.css';
import '../placement/placement-result-panels.css';

// UC-01 Adaptive Placement Test. The server owns attempts, scoring, branching and bands;
// this component only maps server state to a screen.
export const UC01PlacementTest: React.FC = () => {
  const session = usePlacementSession();
  const { screen, state } = session;

  switch (screen) {
    case 'loading':
      return (
        <div className="uc01 uc01-page uc01-loading" role="status">
          <Loader2 size={20} className="uc01-spin animate-spin" aria-hidden="true" /> Đang tải bài kiểm tra…
        </div>
      );
    case 'bank-error':
      return (
        <div className="uc01">
          {session.bankError && <PlacementBankError report={session.bankError} onBack={session.dismissBankError} />}
        </div>
      );
    case 'countdown':
      return <PlacementCountdown onDone={session.finishCountdown} />;
    case 'exam':
      return state ? <PlacementRoom session={session} state={state} /> : null;
    case 'finalizing':
      return (
        <PlacementFinalizing
          steps={session.failedEnvelope?.steps ?? null}
          running={session.pending === 'finalizing'}
          error={session.error}
          onRetry={session.retryFinalize}
          onLeave={session.leave}
        />
      );
    case 'result':
      return (
        <div className="uc01">
          {session.envelope && <PlacementResultView envelope={session.envelope} onNewAttempt={session.reset} onDeleted={session.reset} />}
        </div>
      );
    default:
      return (
        <div className="uc01">
          <PlacementIntro
            starting={session.pending === 'starting'}
            cancelling={session.pending === 'cancelling'}
            error={session.error}
            hasActiveAttempt={session.activeAttemptId !== null}
            onStart={session.start}
            onResume={session.resume}
            onStartNew={session.startNew}
          />
        </div>
      );
  }
};
