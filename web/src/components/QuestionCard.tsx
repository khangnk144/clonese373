import React, { useEffect, useState } from 'react';
import { Volume2, VolumeX, Eye, EyeOff, PenTool, Send } from 'lucide-react';
import { TTSService } from '../services/ttsService';
import { countWords } from '../services/sessionDownloads';
import { VoiceRecordButton } from './voice-record-button';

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
    <div className="rounded-2xl p-5 bg-white border border-[#F3E3E3] space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#F3E3E3] pb-3">
        <div className="flex items-center gap-3">
          <span className="w-8 h-8 rounded-full flex items-center justify-center font-semibold text-sm tabular-nums bg-[#C73C78] text-white">
            {number}
          </span>
          <span className="text-sm font-semibold text-[#45303F]">Câu hỏi hiện tại · Part {part}</span>
        </div>

        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={toggleSpeak}
            className={`px-3 py-1.5 rounded-xl text-sm font-medium flex items-center gap-1.5 transition-colors cursor-pointer ${
              speaking
                ? 'bg-[#C73C78] text-white'
                : 'bg-white hover:bg-[#FFF5F8] text-[#C73C78] border border-[#F3E3E3]'
            }`}
            title="Nghe câu hỏi bằng giọng đọc tiếng Anh của trình duyệt"
          >
            {speaking ? <VolumeX className="w-3.5 h-3.5" /> : <Volume2 className="w-3.5 h-3.5" />}
            <span>{speaking ? 'Dừng đọc' : 'Nghe câu hỏi'}</span>
          </button>

          {!hideQuestionText && (
          <button
            type="button"
            onClick={() => setShowTranscript(!showTranscript)}
            className="px-2.5 py-1.5 rounded-xl bg-white hover:bg-[#FFF5F8] border border-[#F3E3E3] text-[#75606F] hover:text-[#45303F] text-sm font-medium flex items-center gap-1 transition-colors cursor-pointer"
          >
            {showTranscript ? <EyeOff className="w-3.5 h-3.5" /> : <Eye className="w-3.5 h-3.5" />}
            <span>{showTranscript ? 'Ẩn chữ câu hỏi' : 'Hiện chữ câu hỏi'}</span>
          </button>
          )}

          <button
            type="button"
            onClick={() => setShowNotes(!showNotes)}
            className={`px-2.5 py-1.5 rounded-xl text-sm font-medium flex items-center gap-1 transition-colors cursor-pointer ${
              showNotes || notes.trim()
                ? 'bg-[#FFF5F8] text-[#C73C78] border border-[#F5B3CB]'
                : 'bg-white hover:bg-[#FFF5F8] border border-[#F3E3E3] text-[#75606F]'
            }`}
            title="Ghi chú nháp chỉ lưu trên trình duyệt, không gửi đi"
          >
            <PenTool className="w-3.5 h-3.5" />
            <span>Ghi chú / dàn ý</span>
          </button>
        </div>
      </div>

      {hideQuestionText ? null : showTranscript ? (
        <div className="bg-[#FFFCFA] border border-[#F3E3E3] rounded-xl p-3.5 text-sm sm:text-base text-[#45303F] font-semibold leading-relaxed whitespace-pre-line">
          {highlight ? <span className="highlighter-text-pink">{question}</span> : question}
        </div>
      ) : (
        <div className="bg-[#FFFCFA] border border-dashed border-[#F3E3E3] rounded-xl p-3.5 text-center text-sm text-[#75606F] flex items-center justify-center gap-2">
          <Volume2 className="w-4 h-4 text-[#75606F]" />
          <span>
            Nội dung câu hỏi đang ẩn để luyện phản xạ nghe. Bấm <strong>"Nghe câu hỏi"</strong> hoặc{' '}
            <strong>"Hiện chữ câu hỏi"</strong>.
          </span>
        </div>
      )}

      {showNotes && (
        <div className="bg-[#FFFCFA] border border-[#F3E3E3] rounded-xl p-3 space-y-1.5">
          <div className="flex items-center justify-between text-xs text-[#75606F] font-semibold">
            <span className="flex items-center gap-1">
              <PenTool className="w-3 h-3" /> Ghi chú nháp (chỉ trên máy bạn, không gửi đi)
            </span>
          </div>
          <textarea
            rows={2}
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            placeholder="Ghi chú nhanh các keyword, cấu trúc ngữ pháp bạn muốn dùng..."
            className="w-full p-2.5 bg-white border border-[#F3E3E3] rounded-lg text-sm text-[#45303F] placeholder:text-[#75606F]/70 focus:outline-none focus:ring-2 focus:ring-[#C73C78]/30 leading-relaxed"
          />
        </div>
      )}

      <div className="space-y-1.5">
        <div className="flex items-center justify-between text-sm">
          <label htmlFor="answer-input" className="font-semibold text-[#45303F]">
            Câu trả lời của bạn bằng tiếng Anh
          </label>
          <div className="flex items-center gap-2 tabular-nums">
            <span className={`font-medium ${words >= 3 ? 'text-emerald-700' : 'text-[#75606F]'}`}>{words} từ</span>
            <span className="text-xs text-[#75606F]/70">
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
              ? 'Viết câu trả lời Part 2 bằng tiếng Anh (khoảng 150–250 từ), theo các gợi ý trên cue card...'
              : 'Nhập câu trả lời bằng tiếng Anh (2–4 câu phát triển ý tự nhiên)...'
          }
          className="w-full p-3.5 bg-white border border-[#F3E3E3] focus:border-[#C73C78] disabled:opacity-60 rounded-xl text-sm text-[#45303F] placeholder:text-[#75606F]/70 focus:outline-none focus:ring-2 focus:ring-[#C73C78]/30 leading-relaxed transition-colors"
        />
        <VoiceRecordButton key={question} value={draft} onChange={onDraftChange} maxChars={MAX_ANSWER_CHARS} disabled={disabled} />
      </div>

      <div className="flex items-center justify-between gap-3">
        <span className="text-xs text-[#75606F]">Gửi xong sẽ không sửa lại được câu trả lời này.</span>
        <button
          onClick={onSubmit}
          disabled={!canSubmit}
          className="px-6 py-2.5 rounded-xl bg-[#C73C78] hover:bg-[#A8305F] disabled:opacity-50 disabled:cursor-not-allowed text-white text-sm font-semibold flex items-center gap-2 transition-colors cursor-pointer"
        >
          <Send className="w-4 h-4" />
          <span>Gửi câu trả lời</span>
        </button>
      </div>
    </div>
  );
};
