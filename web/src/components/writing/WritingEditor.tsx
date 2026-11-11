import React from 'react';
import { Loader2, ShieldAlert, Sparkles, AlertTriangle } from 'lucide-react';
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
        <label htmlFor="writing-essay" className="text-xs font-bold text-[#5B2B3F]">
          Bài làm của bạn:
        </label>
        <div className="text-right">
          <span className="text-xs font-bold text-[#8B6275]">Đếm tạm:</span>
          <span className={`ml-1.5 text-sm font-mono font-extrabold ${short ? 'text-rose-600' : 'text-emerald-700'}`}>
            {words} / {minWords} từ
          </span>
          <div className="text-[10px] text-[#8B6275]">Số từ chính thức do máy chủ đếm khi chấm.</div>
        </div>
      </div>

      <textarea
        id="writing-essay"
        value={essay}
        onChange={(e) => onChange(e.target.value)}
        disabled={submitting}
        rows={14}
        className="w-full p-4 rounded-2xl border border-[#FFE0EC] bg-[#FFFDFE] focus:outline-none focus:border-[#FF6FA5] focus:ring-2 focus:ring-[#FFCCE1] text-sm text-[#5B2B3F] leading-relaxed font-sans disabled:opacity-70"
        placeholder="Nhập toàn bộ bài viết của bạn tại đây..."
      />

      {short && essay.trim() && (
        <p className="text-xs text-amber-800 bg-amber-50 border border-amber-200 rounded-xl px-3 py-2 flex items-center gap-1.5">
          <AlertTriangle className="w-4 h-4 shrink-0" /> Bài chưa đủ {minWords} từ tối thiểu. Bạn vẫn có thể nộp,
          nhưng bài sẽ bị gắn cờ thiếu độ dài.
        </p>
      )}

      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 pt-2 border-t border-[#FFE0EC]">
        <div className="flex items-center gap-2 text-xs text-[#8B6275]">
          <ShieldAlert className="w-4 h-4 text-[#E04A86] shrink-0" />
          <span>Bài làm được xử lý như dữ liệu; mọi chỉ dẫn viết trong bài đều bị bỏ qua.</span>
        </div>
        <button
          type="button"
          onClick={onSubmit}
          disabled={submitting || !essay.trim()}
          className="w-full sm:w-auto px-8 py-3 rounded-2xl bg-[#FF6FA5] hover:bg-[#E04A86] disabled:opacity-60 disabled:cursor-not-allowed text-white font-extrabold text-sm shadow-md transition-all active:scale-95 flex items-center justify-center gap-2"
        >
          {submitting ? <Loader2 className="w-4 h-4 animate-spin" /> : <Sparkles className="w-4 h-4" />}
          {submitting ? 'Agent đang chấm...' : 'Nộp bài để chấm'}
        </button>
      </div>
      {submitting && (
        <p className="text-xs text-[#8B6275]">
          Agent đang tra cứu band descriptors và chấm 4 tiêu chí; việc này có thể mất khoảng một phút.
        </p>
      )}
    </div>
  );
};
