import React, { useState } from 'react';
import { Loader2 } from 'lucide-react';
import type { PlacementSession } from './usePlacementSession';
import { useMonotonicProgress } from './placementProgress';
import { PENDING_LABEL, countWords, skillLabel } from './placementLabels';
import { ConfirmDialog, type DialogAction } from './ConfirmDialog';
import { PlacementExamShell } from './PlacementExamShell';
import { DraftBadge } from './DraftBadge';
import { PlacementFooter } from './PlacementFooter';
import { ObjectiveQuestion, type ObjectiveDraft } from './ObjectiveQuestion';
import { ShortWritingEditor } from './ShortWritingEditor';
import { SpeakingTextTurn } from './SpeakingTextTurn';
import { SkillTransition } from './SkillTransition';
import type { PlacementState } from '../../types/placement';

type Dialog = 'exit' | 'submit' | 'skip' | 'timeup' | null;
const EMPTY: ObjectiveDraft = { choice: null, text: '' };

export const PlacementRoom: React.FC<{
  session: PlacementSession;
  state: PlacementState;
  zoomPercent?: number;
  onZoomChange?: (percent: number) => void;
  showZoomControls?: boolean;
  fullscreenError?: string | null;
  isFullscreen?: boolean;
  onToggleFullscreen?: () => void;
  showFullscreenControl?: boolean;
  resizablePassage?: boolean;
}> = ({
  session,
  state,
  zoomPercent = 100,
  onZoomChange,
  showZoomControls = false,
  fullscreenError,
  isFullscreen = false,
  onToggleFullscreen,
  showFullscreenControl = false,
  resizablePassage = false,
}) => {
  const { pending, error, transition } = session;
  const [dialog, setDialog] = useState<Dialog>(null);
  const [objective, setObjective] = useState<{ id: string; draft: ObjectiveDraft }>({ id: '', draft: EMPTY });
  const [speaking, setSpeaking] = useState({ id: '', text: '' });
  const [writing, setWriting] = useState('');
  const [passageWidth, setPassageWidth] = useState(55);
  const progress = useMonotonicProgress(state);

  const phase = state.phase;
  const item = state.current_item;
  const busy = pending !== null;
  const draft = item && objective.id === item.item_id ? objective.draft : EMPTY;
  const speakText = item && speaking.id === item.item_id ? speaking.text : '';
  const isObjective = phase === 'reading' || phase === 'listening';
  const section = phase === 'reading' || phase === 'listening' || phase === 'writing' || phase === 'speaking' ? phase : null;

  const sendObjective = () => {
    if (!item) return;
    if (!item.options) return session.answer({ text: draft.text.trim() });
    if (draft.choice === null) return;
    session.answer({ choice: draft.choice });
  };

  let body: React.ReactNode = null;
  let cta = { label: 'Câu sau', disabled: true, run: () => {} };
  let skip: { label: string; run: () => void } | undefined;

  if (transition) {
    body = <SkillTransition transition={transition} />;
    cta = { label: 'Tiếp tục', disabled: false, run: session.acknowledgeTransition };
  } else if (isObjective && item) {
    body = (
      <ObjectiveQuestion
        item={item}
        step={state.step}
        draft={draft}
        disabled={busy}
        onDraft={(d) => setObjective({ id: item.item_id, draft: d })}
        onCta={sendObjective}
        onEndSection={() => setDialog('submit')}
        splitRatio={passageWidth}
        onSplitRatioChange={setPassageWidth}
        resizablePassage={resizablePassage}
      />
    );
    cta = {
      label: 'Câu sau',
      disabled: item.options ? draft.choice === null : !draft.text.trim(),
      run: sendObjective,
    };
    skip = { label: 'Bỏ qua', run: () => session.answer({ skipped: true }) };
  } else if (phase === 'writing' && item) {
    body = <ShortWritingEditor item={item} value={writing} disabled={busy} onChange={setWriting} />;
    cta = { label: 'Nộp phần Writing', disabled: !writing.trim(), run: () => setDialog('submit') };
    skip = { label: 'Bỏ qua phần này', run: () => setDialog('skip') };
  } else if (phase === 'speaking') {
    body = (
      <SpeakingTextTurn
        item={item}
        step={state.step}
        value={speakText}
        disabled={busy}
        onChange={(text) => item && setSpeaking({ id: item.item_id, text })}
        onEndSection={() => setDialog('submit')}
      />
    );
    cta = item
      ? { label: 'Câu sau', disabled: !speakText.trim(), run: () => session.answer({ text: speakText.trim() }) }
      : { label: 'Nộp phần Speaking', disabled: false, run: () => setDialog('submit') };
    if (item) skip = { label: 'Bỏ qua', run: () => session.answer({ skipped: true }) };
  }

  const confirmSection = (text?: string) => {
    setDialog(null);
    if (section) session.submitSection(section, text);
  };

  const words = countWords(writing);
  const sectionName = section ? skillLabel(section) : '';
  const dialogs: Record<Exclude<Dialog, null>, { title: string; body: React.ReactNode; actions: DialogAction[] }> = {
    exit: {
      title: 'Bạn muốn thoát bài kiểm tra đầu vào?',
      body: (
        <p>
          Phần đã nộp và câu đã lưu được giữ trên máy chủ 7 ngày; bạn có thể tiếp tục sau. Bài viết hoặc câu trả lời chưa gửi sẽ mất.
        </p>
      ),
      actions: [
        { label: 'Ở lại làm bài', onClick: () => setDialog(null), variant: 'primary' },
        { label: 'Thoát', onClick: session.leave },
        { label: 'Hủy bài kiểm tra', onClick: () => (setDialog(null), session.cancel()), variant: 'danger' },
      ],
    },
    submit: {
      title: `Nộp phần ${sectionName}?`,
      body: (
        <>
          <p>
            Đã trả lời {state.counts.answered} câu, bỏ qua {state.counts.skipped} câu cho đến nay. Câu chưa làm của phần này được tính là
            bỏ qua; nếu chưa trả lời câu nào, phần này sẽ không có band ước lượng.
          </p>
          {phase === 'writing' && (words < 100 || words > 150) && (
            <p className="uc01-dialog-warn">Bài viết hiện có {words} từ, ngoài khoảng gợi ý 100–150 từ. Bạn vẫn có thể nộp.</p>
          )}
          <p className="uc01-dialog-warn">Phần đã nộp không thể mở lại.</p>
        </>
      ),
      actions: [
        { label: 'Quay lại làm bài', onClick: () => setDialog(null), variant: 'ghost' },
        { label: 'Xác nhận nộp', onClick: () => confirmSection(phase === 'writing' ? writing : undefined), variant: 'primary' },
      ],
    },
    skip: {
      title: `Bỏ qua phần ${sectionName}?`,
      body: <p>Bạn sẽ không có band ước lượng cho kỹ năng này và kết quả tổng có thể chưa đủ dữ liệu. Phần đã bỏ qua không thể mở lại.</p>,
      actions: [
        { label: 'Tiếp tục làm', onClick: () => setDialog(null), variant: 'ghost' },
        { label: 'Xác nhận bỏ qua', onClick: () => confirmSection(''), variant: 'danger' },
      ],
    },
    timeup: {
      title: 'Đã hết thời gian gợi ý',
      body: <p>Bài kiểm tra không tự nộp. Bạn có thể tiếp tục làm bài; bài làm của bạn được giữ nguyên.</p>,
      actions: [{ label: 'Tiếp tục làm bài', onClick: () => setDialog(null), variant: 'primary' }],
    },
  };
  const active = dialog ? dialogs[dialog] : null;

  return (
    <>
      <PlacementExamShell
        deadlineMs={session.deadlineMs}
        onExit={() => setDialog('exit')}
        onTimeUp={() => setDialog((d) => d ?? 'timeup')}
        zoomPercent={zoomPercent}
        onZoomChange={onZoomChange}
        showZoomControls={showZoomControls}
        fullscreenError={fullscreenError}
        isFullscreen={isFullscreen}
        onToggleFullscreen={onToggleFullscreen}
        showFullscreenControl={showFullscreenControl}
        focusKey={transition ? 'transition' : (item?.item_id ?? phase)}
        split={!transition && phase === 'reading' && item?.stimulus?.kind === 'passage' && !!item.stimulus.text}
        status={
          <div className="uc01-status" role="status" aria-live="polite">
            <DraftBadge show={state.draft_items} />
            {pending && (
              <span className="uc01-status-pill">
                <Loader2 size={16} className="uc01-spin animate-spin" aria-hidden="true" /> {PENDING_LABEL[pending]}
              </span>
            )}
          </div>
        }
        footer={
          <PlacementFooter
            progress={progress}
            answered={state.counts.answered}
            busy={busy}
            ctaLabel={cta.label}
            ctaDisabled={cta.disabled}
            onCta={cta.run}
            skipLabel={skip?.label}
            onSkip={skip?.run}
          />
        }
      >
        {body}
        {error && (
          <div className="uc01-inline-error" role="alert">
            <span>{error.message}</span>
            {error.retry && (
              <button type="button" className="uc01-btn uc01-btn-ghost" onClick={error.retry} disabled={busy}>
                Thử lại
              </button>
            )}
          </div>
        )}
      </PlacementExamShell>
      {active && (
        <ConfirmDialog title={active.title} actions={active.actions} onClose={() => setDialog(null)}>
          {active.body}
        </ConfirmDialog>
      )}
    </>
  );
};
