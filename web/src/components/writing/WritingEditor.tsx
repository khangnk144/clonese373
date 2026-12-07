import React from 'react';
import { Loader2, ShieldAlert, Send, AlertTriangle } from 'lucide-react';
import { previewWordCount } from '../../services/writingLabels';

interface Props {
  essay: string;
  onChange: (text: string) => void;
  minWords: number;
  submitting: boolean;
  onSubmit: () => void;
}

export const WritingEditor: React.FC<Props> = ({ essay, onChange, minWords, submitting, onSubmit }) => {
  const words = previewWordCount(essay);
  const short = words < minWords;

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <label htmlFor="writing-essay" className="text-sm font-semibold text-[#45303F]">
          Bài làm của bạn
        </label>
        <div className="text-right">
          <span className={`text-sm font-semibold tabular-nums ${short ? 'text-[#75606F]' : 'text-emerald-700'}`}>
            {words} / {minWords} từ
          </span>
          <div className="text-xs text-[#75606F]">Số từ tạm tính; máy chủ sẽ đếm lại khi chấm.</div>
        </div>
      </div>

      <textarea
        id="writing-essay"
        value={essay}
        onChange={(e) => onChange(e.target.value)}
        disabled={submitting}
        rows={14}
        className="w-full p-4 rounded-2xl border border-[#F3E3E3] bg-white focus:outline-none focus:border-[#C73C78] focus:ring-1 focus:ring-[#C73C78] text-sm text-[#45303F] leading-relaxed font-sans disabled:opacity-70"
        placeholder="Nhập toàn bộ bài viết của bạn tại đây..."
      />

      {short && essay.trim() && (
        <p className="text-sm text-amber-800 bg-amber-50 border border-amber-200 rounded-xl px-3 py-2 flex items-center gap-1.5">
          <AlertTriangle className="w-4 h-4 shrink-0" /> Bài chưa đủ {minWords} từ tối thiểu. Bạn vẫn có thể nộp,
          nhưng bài sẽ bị gắn cờ thiếu độ dài.
        </p>
      )}

      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 pt-3 border-t border-[#F3E3E3]">
        <div className="flex items-start gap-2 text-xs text-[#75606F]">
          <ShieldAlert className="w-4 h-4 text-[#75606F] shrink-0" />
          <span>Hệ thống chỉ chấm nội dung bài viết; câu nào trong bài yêu cầu hay ra lệnh cho người chấm đều bị bỏ qua.</span>
        </div>
        <button
          type="button"
          onClick={onSubmit}
          disabled={submitting || !essay.trim()}
          className="w-full sm:w-auto px-6 py-2.5 rounded-xl bg-[#C73C78] hover:bg-[#A8305F] disabled:opacity-60 disabled:cursor-not-allowed text-white font-semibold text-sm transition-colors flex items-center justify-center gap-2"
        >
          {submitting ? <Loader2 className="w-4 h-4 animate-spin" /> : <Send className="w-4 h-4" />}
          {submitting ? 'Đang chấm bài...' : 'Nộp bài để chấm'}
        </button>
      </div>
      {submitting && (
        <p className="text-sm text-[#75606F]">
          AI đang đối chiếu band descriptors và chấm 4 tiêu chí; thường mất khoảng một phút.
        </p>
      )}
    </div>
  );
};
