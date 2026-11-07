import React, { useEffect, useState } from 'react';
import { Volume2, VolumeX, Eye, EyeOff, PenTool, Send } from 'lucide-react';
import { TTSService } from '../services/ttsService';
import { countWords } from '../services/sessionDownloads';

export const MAX_ANSWER_CHARS = 6000;

interface QuestionCardProps {
  question: string;
  number: number;
  part: 1 | 2 | 3;
  highlight: boolean;
  draft: string;
  onDraftChange: (v: string) => void;
  disabled: boolean;
  /** Part 2: the cue card panel already shows the prompt, so don't repeat the text. */
  hideQuestionText?: boolean;
  onSubmit: () => void;
}

export const QuestionCard: React.FC<QuestionCardProps> = ({
  question,
  number,
  part,
  highlight,
  draft,
  onDraftChange,
  disabled,
  hideQuestionText = false,
  onSubmit,
}) => {
  const [speaking, setSpeaking] = useState(false);
  const [showTranscript, setShowTranscript] = useState(true);
  const [showNotes, setShowNotes] = useState(false);
  const [notes, setNotes] = useState(''); // local scratch only, never sent to the server

  // New question: reset the per-question scratch state.
  useEffect(() => {
    TTSService.stop();
    setSpeaking(false);
    setNotes('');
    setShowNotes(false);
    return () => TTSService.stop();
  }, [question]);

  const toggleSpeak = () => {
    if (speaking) {
      TTSService.stop();
      setSpeaking(false);
      return;
    }
    setSpeaking(true);
    TTSService.speak(question, undefined, () => setSpeaking(false), () => setSpeaking(false));
  };

  const words = countWords(draft);
  const canSubmit = !disabled && draft.trim().length > 0 && draft.length <= MAX_ANSWER_CHARS;

  return (
    <div className="stationery-card rounded-2xl p-5 bg-white border-2 border-[#FFCCD9] space-y-4 shadow-xs">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#FFE0EC] pb-3">
        <div className="flex items-center gap-3">
          <span className="w-8 h-8 rounded-full flex items-center justify-center font-bold text-xs bg-[#E04A86] text-white shadow-xs">
            {number}
          </span>
          <span className="text-xs font-bold text-[#5B2B3F]">Câu hỏi hiện tại · Part {part}</span>
        </div>

        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={toggleSpeak}
            className={`px-3 py-1.5 rounded-xl text-xs font-semibold flex items-center gap-1.5 transition-colors cursor-pointer ${
              speaking
                ? 'bg-[#E04A86] text-white animate-pulse'
                : 'bg-[#FFF0F5] hover:bg-[#FFE0EC] text-[#E04A86] border border-[#FFCCD9]'
            }`}
            title="Phát âm câu hỏi bằng giọng đọc tiếng Anh"
          >
            {speaking ? <VolumeX className="w-3.5 h-3.5" /> : <Volume2 className="w-3.5 h-3.5" />}
            <span>{speaking ? 'Đang đọc... (Dừng)' : 'Nghe câu hỏi'}</span>
          </button>

          {!hideQuestionText && (
          <button
            type="button"
            onClick={() => setShowTranscript(!showTranscript)}
            className="px-2.5 py-1.5 rounded-xl bg-[#FFF9FC] hover:bg-[#FFE0EC] border border-[#FFE0EC] text-[#8B6275] hover:text-[#5B2B3F] text-xs font-medium flex items-center gap-1 transition-colors cursor-pointer"
          >
            {showTranscript ? <EyeOff className="w-3.5 h-3.5" /> : <Eye className="w-3.5 h-3.5" />}
            <span>{showTranscript ? 'Ẩn transcript' : 'Hiện transcript'}</span>
          </button>
          )}

          <button
            type="button"
            onClick={() => setShowNotes(!showNotes)}
            className={`px-2.5 py-1.5 rounded-xl text-xs font-medium flex items-center gap-1 transition-colors cursor-pointer ${
              showNotes || notes.trim()
                ? 'bg-[#FFF3D6] text-[#A66300] border border-[#FFE499]'
                : 'bg-[#FFF9FC] hover:bg-[#FFE0EC] border border-[#FFE0EC] text-[#8B6275]'
            }`}
            title="Ghi chú nháp chỉ lưu trên trình duyệt, không gửi cho agent"
          >
            <PenTool className="w-3.5 h-3.5" />
            <span>Ghi chú / dàn ý</span>
          </button>
        </div>
      </div>

      {hideQuestionText ? null : showTranscript ? (
        <div className="bg-[#FFF9FC] border border-[#FFE6F0] rounded-xl p-3.5 text-xs sm:text-sm text-[#5B2B3F] font-semibold leading-relaxed whitespace-pre-line">
          {highlight ? <span className="highlighter-text-pink">{question}</span> : question}
        </div>
      ) : (
        <div className="bg-[#FFF9FC] border border-dashed border-[#FFCCD9] rounded-xl p-3.5 text-center text-xs text-[#8B6275] flex items-center justify-center gap-2">
          <Volume2 className="w-4 h-4 text-[#FF6FA5]" />
          <span>
            Nội dung câu hỏi đang ẩn để luyện phản xạ nghe. Bấm <strong>"Nghe câu hỏi"</strong> hoặc{' '}
            <strong>"Hiện transcript"</strong>.
          </span>
        </div>
      )}

      {showNotes && (
        <div className="bg-[#FFFDF7] border border-[#FFE499] rounded-xl p-3 space-y-1.5 animate-fade-in">
          <div className="flex items-center justify-between text-[11px] text-[#A66300] font-bold">
            <span className="flex items-center gap-1">
              <PenTool className="w-3 h-3" /> Ghi chú nháp (chỉ trên máy bạn, không gửi đi)
            </span>
            <span className="font-mono text-[10px] text-gray-400">Draft Notepad</span>
          </div>
          <textarea
            rows={2}
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            placeholder="Ghi chú nhanh các keyword, cấu trúc ngữ pháp bạn muốn dùng..."
            className="w-full p-2.5 bg-white border border-[#FFE6A8] rounded-lg text-xs text-[#5B2B3F] placeholder:text-gray-400 focus:outline-none focus:ring-1 focus:ring-[#FFC46B] leading-relaxed"
          />
        </div>
      )}

      <div className="space-y-1.5">
        <div className="flex items-center justify-between text-[11px]">
          <label htmlFor="answer-input" className="font-bold text-[#8B6275] uppercase tracking-wider">
            Câu trả lời của bạn bằng tiếng Anh:
          </label>
          <div className="flex items-center gap-2 font-mono">
            <span className={`font-bold ${words >= 3 ? 'text-emerald-700' : 'text-[#8B6275]'}`}>{words} từ</span>
            <span className="text-[10px] text-gray-400">
              {draft.length}/{MAX_ANSWER_CHARS}
            </span>
          </div>
        </div>
        <textarea
          id="answer-input"
          rows={part === 2 ? 8 : 4}
          maxLength={MAX_ANSWER_CHARS}
          value={draft}
          disabled={disabled}
          onChange={(e) => onDraftChange(e.target.value)}
          placeholder={
            part === 2
              ? 'Trình bày trọn vẹn bài nói độc thoại Part 2 (khoảng 150-250 từ) theo các gợi ý trên cue card...'
              : 'Nhập câu trả lời bằng tiếng Anh (2–4 câu phát triển ý tự nhiên)...'
          }
          className="w-full p-3.5 bg-[#FFFDFE] border border-[#FFCCD9] focus:border-[#FF6FA5] disabled:opacity-60 rounded-xl text-xs sm:text-sm text-[#5B2B3F] placeholder:text-gray-400 focus:outline-none focus:ring-2 focus:ring-[#FF6FA5]/30 leading-relaxed transition-all shadow-2xs"
        />
      </div>

      <div className="flex items-center justify-between gap-3">
        <span className="text-[11px] text-[#8B6275]">Gửi xong sẽ không sửa lại được câu trả lời này.</span>
        <button
          onClick={onSubmit}
          disabled={!canSubmit}
          className="px-6 py-2.5 rounded-xl bg-gradient-to-r from-[#FF6FA5] to-[#E04A86] hover:from-[#E04A86] hover:to-[#5B2B3F] disabled:opacity-50 disabled:cursor-not-allowed text-white text-xs font-bold flex items-center gap-2 transition-all shadow-md active:scale-95 cursor-pointer"
        >
          <Send className="w-4 h-4" />
          <span>Gửi câu trả lời ▸</span>
        </button>
      </div>
    </div>
  );
};
