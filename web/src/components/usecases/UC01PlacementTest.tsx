import React, { useState } from 'react';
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
export const UC01PlacementTest: React.FC<{
  fullscreenOnStart?: boolean;
  zoomControls?: boolean;
  resizablePassage?: boolean;
}> = ({
  fullscreenOnStart = false,
  zoomControls = false,
  resizablePassage = false,
}) => {
  const session = usePlacementSession();
  const { screen, state } = session;
  const [fullscreenError, setFullscreenError] = useState<string | null>(null);
  const [zoomPercent, setZoomPercent] = useState(zoomControls ? 90 : 100);
  const [isFullscreen, setIsFullscreen] = useState(false);

  React.useEffect(() => {
    const updateFullscreen = () => setIsFullscreen(document.fullscreenElement !== null);
    document.addEventListener('fullscreenchange', updateFullscreen);
    updateFullscreen();
    return () => document.removeEventListener('fullscreenchange', updateFullscreen);
  }, []);

  React.useEffect(() => {
    if (!fullscreenOnStart || screen !== 'result' || !document.fullscreenElement) return;

    void document.exitFullscreen().catch(() => {
      setFullscreenError('Không thể tự thoát chế độ toàn màn hình. Nhấn Esc để thoát.');
    });
  }, [fullscreenOnStart, screen]);

  const runInFullscreen = (action: () => void) => {
    if (!fullscreenOnStart || document.fullscreenElement) {
      action();
      return;
    }

    const requestFullscreen = document.documentElement.requestFullscreen;
    if (!requestFullscreen) {
      setFullscreenError('Trình duyệt này không hỗ trợ chế độ toàn màn hình.');
      return;
    }

    setFullscreenError(null);
    void requestFullscreen.call(document.documentElement).then(action, () => {
      setFullscreenError('Không thể bật chế độ toàn màn hình. Hãy thử lại hoặc kiểm tra quyền của trình duyệt.');
    });
  };

  const leave = () => {
    if (fullscreenOnStart && document.fullscreenElement) {
      void document.exitFullscreen().catch(() => {
        setFullscreenError('Không thể thoát chế độ toàn màn hình. Nhấn Esc để thoát.');
      });
    }
    session.leave();
  };

  const toggleFullscreen = () => {
    setFullscreenError(null);
    if (document.fullscreenElement) {
      void document.exitFullscreen().catch(() => {
        setFullscreenError('Không thể thoát chế độ toàn màn hình. Nhấn Esc để thoát.');
      });
      return;
    }

    const requestFullscreen = document.documentElement.requestFullscreen;
    if (!requestFullscreen) {
      setFullscreenError('Trình duyệt này không hỗ trợ chế độ toàn màn hình.');
      return;
    }
    void requestFullscreen.call(document.documentElement).catch(() => {
      setFullscreenError('Không thể bật chế độ toàn màn hình. Hãy thử lại hoặc kiểm tra quyền của trình duyệt.');
    });
  };

  const roomSession = fullscreenOnStart ? { ...session, leave } : session;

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
      return state ? (
        <PlacementRoom
          session={roomSession}
          state={state}
          zoomPercent={zoomPercent}
          onZoomChange={setZoomPercent}
          showZoomControls={zoomControls}
          fullscreenError={fullscreenError}
          isFullscreen={isFullscreen}
          onToggleFullscreen={toggleFullscreen}
          showFullscreenControl={fullscreenOnStart}
          resizablePassage={resizablePassage}
        />
      ) : null;
    case 'finalizing':
      return (
        <PlacementFinalizing
          steps={session.failedEnvelope?.steps ?? null}
          running={session.pending === 'finalizing'}
          error={session.error}
          onRetry={session.retryFinalize}
          onLeave={leave}
        />
      );
    case 'result':
      return (
        <div className="uc01">
          {fullscreenError && (
            <p className="uc01-fullscreen-error" role="alert">
              {fullscreenError}
            </p>
          )}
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
            fullscreenError={fullscreenError}
            hasActiveAttempt={session.activeAttemptId !== null}
            onStart={() => runInFullscreen(session.start)}
            onResume={() => runInFullscreen(session.resume)}
            onStartNew={() => runInFullscreen(session.startNew)}
          />
        </div>
      );
  }
};
