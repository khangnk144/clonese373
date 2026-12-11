import React from 'react';
import { Loader2, Mic, Square } from 'lucide-react';
import { recordingUnavailableReason, useVoiceRecorder } from './use-voice-recorder';

const MAX_SECONDS = 120;
const clock = (s: number) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;

interface Props {
  /** The answer textarea's current text; the transcript is appended so the learner can edit it. */
  value: string;
  onChange: (text: string) => void;
  /** Same cap as the textarea's maxLength. */
  maxChars: number;
  disabled?: boolean;
}

/** Optional "record my voice" extra next to a Speaking textarea. Typing is never replaced or blocked. */
export const VoiceRecordButton: React.FC<Props> = ({ value, onChange, maxChars, disabled = false }) => {
  const latest = React.useRef(value);
  latest.current = value;
  const unavailable = React.useMemo(recordingUnavailableReason, []);
  const { phase, elapsed, error, start, stop } = useVoiceRecorder(MAX_SECONDS, (text) =>
    onChange([latest.current.trim(), text].filter(Boolean).join(' ').slice(0, maxChars)),
  );
  const recording = phase === 'recording';
  const busy = phase === 'transcribing';

  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm">
      <button
        type="button"
        onClick={recording ? stop : () => void start()}
        disabled={!recording && (disabled || busy || unavailable !== null)}
        aria-pressed={recording}
        className={`inline-flex items-center gap-2 rounded-xl border px-3.5 py-2 font-semibold transition-colors disabled:cursor-not-allowed disabled:opacity-50 ${
          recording
            ? 'border-[#C73C78] bg-[#C73C78] text-white hover:bg-[#A8305F]'
            : 'border-[#F3E3E3] bg-white text-[#45303F] hover:bg-[#FFF5F8]'
        }`}
      >
        {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : recording ? <Square className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
        {busy ? 'Đang chuyển thành văn bản…' : recording ? 'Dừng ghi âm' : 'Ghi âm câu trả lời'}
      </button>
      {recording && (
        <span className="tabular-nums text-[#C73C78]" role="status">
          Đang ghi {clock(elapsed)} / {clock(MAX_SECONDS)}
        </span>
      )}
      {!recording && !busy && (
        <span className="text-xs text-[#75606F]" role={error ? 'alert' : undefined}>
          {unavailable ?? error ?? 'Tùy chọn: nói rồi chỉnh lại văn bản trước khi gửi. Âm thanh không được lưu.'}
        </span>
      )}
    </div>
  );
};
