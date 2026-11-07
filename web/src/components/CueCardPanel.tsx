import React, { useEffect, useRef, useState } from 'react';
import { Clock, Check, Timer, AlertCircle } from 'lucide-react';
import type { SessionView } from '../types';
import { formatClock } from '../services/sessionDownloads';

const SPEAKING_AID_SECONDS = 120;

interface CueCardPanelProps {
  session: SessionView;
  highlight: boolean;
  busy: boolean;
  onBeginPart2: () => void;
}

/** Local countdown seeded from the server value; the server still enforces the 60 s. */
function usePrepCountdown(session: SessionView): number {
  const serverLeft = session.part === 'part2_prepare' ? session.preparation_seconds_left : null;
  const deadline = useRef(0);
  const [left, setLeft] = useState(serverLeft ?? 0);

  useEffect(() => {
    if (serverLeft === null) {
      setLeft(0);
      return;
    }
    deadline.current = Date.now() + serverLeft * 1000;
    setLeft(serverLeft);
    const t = setInterval(() => {
      setLeft(Math.max(0, Math.ceil((deadline.current - Date.now()) / 1000)));
    }, 500);
    return () => clearInterval(t);
  }, [serverLeft, session.updated_at]);

  return left;
}

export const CueCardPanel: React.FC<CueCardPanelProps> = ({ session, highlight, busy, onBeginPart2 }) => {
  const preparing = session.part === 'part2_prepare';
  const prepLeft = usePrepCountdown(session);

  // Visual aid only: a free-running 2-minute timer the user starts themselves.
  const [speakLeft, setSpeakLeft] = useState(SPEAKING_AID_SECONDS);
  const [speakRunning, setSpeakRunning] = useState(false);
  useEffect(() => {
    if (!speakRunning) return;
    const t = setInterval(() => setSpeakLeft((p) => p - 1), 1000);
    return () => clearInterval(t);
  }, [speakRunning]);

  const cue = session.cue_card;
  const hl = (cls: string, content: string) => (highlight ? <span className={cls}>{content}</span> : content);

  return (
    <div className="space-y-4">
      <div className="stationery-card rounded-2xl p-6 bg-[#FFFDFE] border-2 border-[#FFCCD9] shadow-sm space-y-4 relative overflow-hidden">
        <div className="flex items-center justify-between border-b border-[#FFE0EC] pb-3">
          <div className="flex items-center gap-2">
            <span className="px-3 py-1 rounded-full bg-[#FFEBF3] text-[#E04A86] text-xs font-bold font-mono border border-[#FFB8D2]">
              🎀 Cue card
            </span>
            <span className="text-xs font-bold text-[#5B2B3F]">Chủ đề: {session.topic}</span>
          </div>
          <span className="text-[11px] text-[#8B6275] font-mono">1 phút chuẩn bị · 1–2 phút nói</span>
        </div>

        <h3 className="text-base sm:text-lg font-extrabold text-[#5B2B3F] leading-snug">
          {hl('highlighter-text-pink', cue.prompt)}
        </h3>

        <div className="space-y-2 text-xs sm:text-sm text-[#5B2B3F] pl-2 bg-[#FFF9FC] p-4 rounded-xl border border-[#FFE6F0]">
          <p className="font-bold text-[#E04A86] uppercase tracking-wider text-[11px]">You should say:</p>
          {cue.bullets.map((bullet, idx) => (
            <div key={idx} className="flex items-start gap-2">
              <span className="text-[#FF6FA5] font-bold">•</span>
              <span>{hl('highlighter-text', bullet)}</span>
            </div>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        {/* Preparation timer (server enforced) */}
        <div className="stationery-card rounded-2xl p-4 bg-white border border-[#FFE0EC] space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold text-[#8B6275] uppercase tracking-wider flex items-center gap-1.5">
              <Clock className="w-3.5 h-3.5 text-[#FF6FA5]" />
              <span>Đồng hồ chuẩn bị 1 phút</span>
            </span>
            <span className="font-mono text-base font-extrabold text-[#E04A86]">
              {formatClock(preparing ? prepLeft : 0)}
            </span>
          </div>
          <div className="h-2 w-full bg-[#FFE6F0] rounded-full overflow-hidden">
            <div
              className="h-full bg-gradient-to-r from-[#FF6FA5] to-[#E04A86] rounded-full transition-all duration-300"
              style={{ width: `${preparing ? Math.min(100, ((60 - prepLeft) / 60) * 100) : 100}%` }}
            />
          </div>
          <div className="flex items-center justify-between text-[11px] pt-1">
            {preparing && prepLeft > 0 ? (
              <span className="text-[#8B6275]">Ghi chú dàn ý trước khi nói</span>
            ) : (
              <span className="text-emerald-700 font-bold flex items-center gap-1">
                <Check className="w-3 h-3" /> Đã xong chuẩn bị
              </span>
            )}
          </div>
          {preparing && (
            <button
              onClick={onBeginPart2}
              disabled={prepLeft > 0 || busy}
              className="w-full mt-1 py-2 rounded-xl bg-[#FF6FA5] hover:bg-[#E04A86] disabled:opacity-50 disabled:cursor-not-allowed text-white text-xs font-bold transition-colors cursor-pointer"
            >
              Bắt đầu trả lời Part 2
            </button>
          )}
        </div>

        {/* Optional speaking timer (visual aid only) */}
        <div className="stationery-card rounded-2xl p-4 bg-white border border-[#FFE0EC] space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold text-[#8B6275] uppercase tracking-wider flex items-center gap-1.5">
              <Timer className="w-3.5 h-3.5 text-[#E04A86]" />
              <span>Thời gian nói gợi ý (02:00)</span>
            </span>
            <span
              className={`font-mono text-base font-extrabold ${
                speakLeft < 0 ? 'text-amber-600 animate-pulse' : 'text-[#5B2B3F]'
              }`}
            >
              {speakLeft < 0 ? '+' : ''}
              {formatClock(Math.abs(speakLeft))}
            </span>
          </div>
          <div className="h-2 w-full bg-[#FFE6F0] rounded-full overflow-hidden">
            <div
              className={`h-full rounded-full transition-all duration-300 ${
                speakLeft < 0 ? 'bg-amber-500' : 'bg-emerald-500'
              }`}
              style={{
                width: `${speakLeft >= 0 ? Math.min(100, ((SPEAKING_AID_SECONDS - speakLeft) / SPEAKING_AID_SECONDS) * 100) : 100}%`,
              }}
            />
          </div>
          <div className="flex items-center justify-between text-[11px] pt-1">
            {speakLeft < 0 ? (
              <span className="text-amber-700 font-bold flex items-center gap-1">
                <AlertCircle className="w-3 h-3" /> Quá giờ gợi ý
              </span>
            ) : (
              <span className="text-[#8B6275]">Chỉ để tham khảo, không ảnh hưởng bài thi</span>
            )}
            <button
              onClick={() => setSpeakRunning(!speakRunning)}
              className="text-[11px] font-bold text-[#FF6FA5] hover:text-[#E04A86] cursor-pointer"
            >
              {speakRunning ? 'Tạm dừng' : 'Bắt đầu bấm giờ'}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
