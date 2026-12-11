import React, { useEffect, useRef } from 'react';
import { UserRound } from 'lucide-react';
import type { PlacementItem, PlacementState } from '../../types/placement';
import { VoiceRecordButton } from '../voice-record-button';

interface Props {
  /** null once every question was answered or skipped and only the submit is left. */
  item: PlacementItem | null;
  step: PlacementState['step'];
  value: string;
  disabled: boolean;
  onChange: (text: string) => void;
  onEndSection: () => void;
}

const MAX_CHARS = 1000;

export const SpeakingTextTurn: React.FC<Props> = ({ item, step, value, disabled, onChange, onEndSection }) => {
  const heading = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    heading.current?.focus({ preventScroll: true });
  }, [item?.item_id]);

  if (!item) {
    return (
      <div className="uc01-question uc01-center">
        <div className="uc01-badge">Speaking · Part 1</div>
        <h2 ref={heading} tabIndex={-1} className="uc01-instruction">
          Bạn đã đi qua tất cả câu hỏi Speaking
        </h2>
        <p className="uc01-hint">Nộp phần Speaking để hệ thống ước lượng band từ các câu trả lời bằng văn bản của bạn.</p>
      </div>
    );
  }

  return (
    <div className="uc01-question">
      <div className="uc01-meta">
        <span className="uc01-badge">Speaking · Part 1</span>
        <button type="button" className="uc01-link" onClick={onEndSection} disabled={disabled}>
          Kết thúc phần Speaking sớm
        </button>
      </div>
      <p className="uc01-qnum">{step ? `Câu ${step.position}/${step.of}` : `Câu ${item.number}`}</p>
      <h2 ref={heading} tabIndex={-1} className="uc01-instruction">
        Answer the examiner’s question in English.
      </h2>
      <hr className="uc01-divider" />
      <div className="uc01-examiner">
        <span className="uc01-avatar" aria-hidden="true">
          <UserRound size={22} />
        </span>
        <p className="uc01-bubble" lang="en">
          {item.prompt}
        </p>
      </div>
      <textarea
        className="uc01-textarea"
        lang="en"
        rows={5}
        value={value}
        disabled={disabled}
        maxLength={MAX_CHARS}
        spellCheck={false}
        autoComplete="off"
        placeholder="Type your answer in English…"
        aria-label="Câu trả lời Speaking (dạng văn bản)"
        onChange={(e) => onChange(e.target.value)}
      />
      <VoiceRecordButton key={item.item_id} value={value} onChange={onChange} maxChars={MAX_CHARS} disabled={disabled} />
      <p className="uc01-hint">
        Bạn có thể gõ hoặc ghi âm câu trả lời (micro là tùy chọn, phát âm không được chấm). Nhấn Enter để xuống dòng.
      </p>
    </div>
  );
};
