import React, { useState, useEffect } from 'react';
import {
  Award,
  Download,
  RotateCcw,
  Volume2,
  VolumeX,
  CheckCircle2,
  AlertTriangle,
  Lightbulb,
  FileText,
  User,
  ExternalLink,
  ChevronDown,
  ChevronUp,
} from 'lucide-react';
import type { CriterionName, SessionView } from '../types';
import { PippiMascot } from './PippiMascot';
import { LexisIntake } from './LexisIntake';
import { AgentTracePanel } from './AgentTracePanel';
import { TTSService } from '../services/ttsService';
import { downloadResultJson, downloadTranscriptTxt, countWords } from '../services/sessionDownloads';

interface ResultsScreenProps {
  session: SessionView;
  onNewPractice: () => void;
}

const CRITERION_LABELS: Record<CriterionName, string> = {
  fluency_coherence: 'Fluency & Coherence · Quan sát từ text',
  lexical_resource: 'Lexical Resource · Vốn từ vựng',
  grammatical_range_accuracy: 'Grammatical Range & Accuracy · Ngữ pháp',
  pronunciation: 'Pronunciation · Phát âm (not_assessed)',
};

const CONFIDENCE_LABELS = { low: 'thấp', medium: 'trung bình', high: 'cao' } as const;

export const ResultsScreen: React.FC<ResultsScreenProps> = ({ session, onNewPractice }) => {
  const [activeTtsTurn, setActiveTtsTurn] = useState<number | null>(null);
  const [expanded, setExpanded] = useState<Record<string, boolean>>({
    fluency_coherence: true,
    lexical_resource: true,
    grammatical_range_accuracy: true,
    pronunciation: false,
  });

  useEffect(() => () => TTSService.stop(), []);

  const assessment = session.assessment;
  const verification = assessment?.bank_provenance.verification ?? session.bank_verification;
  const elapsedMin = Math.floor(session.elapsed_seconds / 60);
  const elapsedSec = Math.floor(session.elapsed_seconds % 60);

  const handleSpeak = (turnId: number, text: string) => {
    if (activeTtsTurn === turnId) {
      TTSService.stop();
      setActiveTtsTurn(null);
      return;
    }
    setActiveTtsTurn(turnId);
    TTSService.speak(text, undefined, () => setActiveTtsTurn(null), () => setActiveTtsTurn(null));
  };

  return (
    <div className="max-w-5xl mx-auto px-4 sm:px-6 py-8 space-y-8 animate-fade-in">
      {/* Hero */}
      <section className="stationery-card rounded-3xl p-6 sm:p-8 relative overflow-hidden bg-gradient-to-r from-[#FFF5F9] via-[#FFEBF3] to-[#FFF0F5] border-2 border-[#FFCCD9]">
        <div className="flex flex-col md:flex-row items-center justify-between gap-6 relative z-10">
          <div className="space-y-3 text-center md:text-left">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-white/90 border border-[#FFCCD9] text-xs font-bold text-[#E04A86] shadow-xs">
              <span>🎉</span>
              <span>Chúc mừng bạn đã hoàn thành bài thi!</span>
            </div>
            <h1 className="text-2xl sm:text-3xl font-extrabold text-[#5B2B3F] tracking-tight">
              Tổng kết kết quả phỏng vấn IELTS Speaking 🎀
            </h1>
            <p className="text-sm text-[#8B6275]">
              Chủ đề: <strong className="text-[#5B2B3F]">{session.topic}</strong> · Mã phiên:{' '}
              <span className="font-mono text-[#E04A86] font-bold">{session.code}</span>
            </p>
            <div className="flex flex-wrap items-center justify-center md:justify-start gap-3 pt-1 text-xs">
              <span className="px-3 py-1 rounded-xl bg-white border border-[#FFE0EC] font-bold text-[#5B2B3F]">
                Đã trả lời: {session.progress.answered}/{session.progress.total} câu hỏi
              </span>
              <span className="px-3 py-1 rounded-xl bg-white border border-[#FFE0EC] font-bold text-[#5B2B3F]">
                Tổng thời gian: {elapsedMin}m {String(elapsedSec).padStart(2, '0')}s
              </span>
            </div>
          </div>

          <div className="flex flex-col items-center gap-3 flex-shrink-0">
            <PippiMascot mood="celebrating" size={130} />
            {assessment && assessment.overall_band !== null && (
              <div className="bg-gradient-to-br from-[#E04A86] to-[#5B2B3F] text-white px-5 py-2.5 rounded-2xl shadow-sm text-center border border-white/20">
                <span className="text-[10px] uppercase font-bold tracking-wider block opacity-90">
                  Band ước lượng text
                </span>
                <span className="text-3xl font-black font-mono">
                  {assessment.overall_band.toFixed(1)}
                  <span className="text-xs font-normal opacity-80"> / 9.0</span>
                </span>
                {assessment.band_review && (
                  <span className="text-[10px] block opacity-90">{assessment.band_review.label}</span>
                )}
              </div>
            )}
            {assessment && assessment.overall_band === null && (
              <div className="bg-[#FFFDF7] border border-[#FFE499] text-[#A66300] px-5 py-2.5 rounded-2xl text-center max-w-[14rem]">
                <span className="text-xs font-bold block">
                  {assessment.band_review?.label ?? 'Đang chờ giáo viên duyệt'}
                </span>
                <span className="text-[10px] block">Band sẽ hiện sau khi giáo viên duyệt.</span>
              </div>
            )}
          </div>
        </div>
      </section>

      {verification === 'pending_human_review' && (
        <div className="bg-[#FFFDF7] border border-[#FFE499] rounded-2xl p-4 text-xs text-[#A66300] flex items-start gap-3 shadow-xs" role="note">
          <AlertTriangle className="w-4 h-4 text-amber-600 flex-shrink-0 mt-0.5" />
          <span>Bộ đề nháp do AI biên soạn, đang chờ nhóm rà soát. Kết quả chưa dựa trên đề đã được duyệt.</span>
        </div>
      )}

      {!assessment && (
        <div className="bg-[#FFF0F2] border border-[#FFB8C6] rounded-2xl p-4 text-xs text-red-800">
          Phiên đã hoàn tất nhưng máy chủ chưa trả về đánh giá.
        </div>
      )}

      {assessment && (
        <section className="space-y-5">
          <div className="flex items-center justify-between">
            <h2 className="text-base sm:text-lg font-bold text-[#5B2B3F] flex items-center gap-2">
              <Award className="w-5 h-5 text-[#E04A86]" />
              <span>Khung nhận xét luyện tập chi tiết</span>
            </h2>
            <span className="text-xs text-[#8B6275]">
              Độ tin cậy: <strong>{CONFIDENCE_LABELS[assessment.confidence] ?? assessment.confidence}</strong>
            </span>
          </div>

          <div className="bg-[#FFFDF7] border border-[#FFE499] rounded-2xl p-4 text-xs text-[#A66300] flex items-start gap-3 shadow-xs">
            <AlertTriangle className="w-4 h-4 text-amber-600 flex-shrink-0 mt-0.5" />
            <div className="space-y-1 leading-relaxed">
              <p className="font-bold">{assessment.disclaimer}</p>
              <p>{assessment.limitations}</p>
            </div>
          </div>

          <div className="space-y-3">
            {assessment.criteria.map((crit) => {
              const isOpen = !!expanded[crit.criterion];
              const assessed = crit.status === 'assessed' && crit.band !== null;
              return (
                <div
                  key={crit.criterion}
                  className="stationery-card rounded-2xl bg-white border border-[#FFE0EC] overflow-hidden shadow-xs"
                >
                  <button
                    type="button"
                    onClick={() => setExpanded((p) => ({ ...p, [crit.criterion]: !p[crit.criterion] }))}
                    className="w-full p-4 bg-[#FFF9FC] hover:bg-[#FFEBF3] flex items-center justify-between text-left transition-colors cursor-pointer"
                  >
                    <div className="flex items-center gap-3">
                      <span className={`w-3 h-3 rounded-full ${assessed ? 'bg-emerald-500' : 'bg-gray-300'}`} />
                      <span className="font-bold text-xs sm:text-sm text-[#5B2B3F]">
                        {CRITERION_LABELS[crit.criterion] ?? crit.criterion}
                      </span>
                    </div>
                    <div className="flex items-center gap-3">
                      <span
                        className={`px-3 py-1 rounded-full text-xs font-bold font-mono ${
                          assessed
                            ? 'bg-[#FFEBF3] text-[#E04A86] border border-[#FFCCD9]'
                            : 'bg-gray-100 text-gray-500'
                        }`}
                      >
                        {assessed ? `Band ${crit.band!.toFixed(1)}` : crit.status === 'assessed' ? 'Chờ giáo viên duyệt' : 'not_assessed'}
                      </span>
                      {isOpen ? <ChevronUp className="w-4 h-4 text-gray-400" /> : <ChevronDown className="w-4 h-4 text-gray-400" />}
                    </div>
                  </button>

                  {isOpen && (
                    <div className="p-4 sm:p-5 border-t border-[#FFE0EC] space-y-3 text-xs sm:text-sm text-[#5B2B3F]">
                      <p className="leading-relaxed font-medium">{crit.comment}</p>

                      {crit.evidence.length > 0 && (
                        <div className="space-y-1.5 pt-1">
                          <span className="text-[11px] font-bold text-[#8B6275] uppercase block">
                            Dẫn chứng trích xuất từ bài làm:
                          </span>
                          {crit.evidence.map((ev, i) => (
                            <blockquote
                              key={i}
                              className="bg-[#FFF5F9] border-l-4 border-[#FF6FA5] p-2.5 rounded-r-xl text-xs italic font-serif text-[#5B2B3F]"
                            >
                              "{ev.quote}"
                              <span className="block not-italic font-mono text-[10px] text-[#8B6275] mt-1">
                                lượt {ev.turn_id} · ký tự {ev.start_char}–{ev.end_char}
                              </span>
                            </blockquote>
                          ))}
                        </div>
                      )}

                      {crit.descriptor_refs.length > 0 && (
                        <p className="text-[11px] text-[#8B6275]">
                          Descriptor tham chiếu:{' '}
                          <span className="font-mono">{crit.descriptor_refs.join(', ')}</span>
                        </p>
                      )}
                    </div>
                  )}
                </div>
              );
            })}
          </div>

          <LexisIntake kind="speaking" id={session.session_id} />

          <div className="stationery-card rounded-2xl p-5 bg-white border border-[#FFE0EC] space-y-3 shadow-xs">
            <h3 className="text-xs sm:text-sm font-bold text-[#5B2B3F] flex items-center gap-2">
              <Lightbulb className="w-4 h-4 text-amber-500" />
              <span>Gợi ý luyện tập tiếp theo</span>
            </h3>
            <div className="space-y-2">
              {assessment.improvements.map((tip, idx) => (
                <div key={idx} className="flex items-start gap-2.5 text-xs sm:text-sm text-[#5B2B3F]">
                  <CheckCircle2 className="w-4 h-4 text-[#FF6FA5] flex-shrink-0 mt-0.5" />
                  <span>{tip}</span>
                </div>
              ))}
            </div>
            {assessment.flags.length > 0 && (
              <p className="text-[11px] text-[#8B6275]">
                Cờ: <span className="font-mono">{assessment.flags.join(', ')}</span>
              </p>
            )}
            <div className="pt-2 border-t border-[#FFE0EC]">
              <a
                href="https://ielts.org/cdn/ielts-guides/ielts-speaking-band-descriptors.pdf"
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#E04A86] hover:underline"
              >
                <span>Xem Speaking Band Descriptors chính thức (IELTS.org PDF)</span>
                <ExternalLink className="w-3.5 h-3.5" />
              </a>
            </div>
          </div>
        </section>
      )}

      {/* Conversation */}
      <section className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-base sm:text-lg font-bold text-[#5B2B3F] flex items-center gap-2">
            <FileText className="w-5 h-5 text-[#FF6FA5]" />
            <span>Khung hội thoại toàn diện (Chat Transcript)</span>
          </h2>
          <span className="text-xs text-[#8B6275]">Biên bản phỏng vấn song phương</span>
        </div>

        <div className="stationery-card rounded-3xl p-5 sm:p-7 bg-white border border-[#FFE0EC] space-y-6 shadow-xs">
          {session.answers.map((a) => {
            const playing = activeTtsTurn === a.turn_id;
            return (
              <div key={a.turn_id} className="space-y-3 border-b border-[#FFE0EC]/60 pb-6 last:border-b-0 last:pb-0">
                <div className="flex items-center gap-2">
                  <span className="text-[10px] font-mono font-bold px-2 py-0.5 rounded bg-[#FFEBF3] text-[#E04A86] border border-[#FFCCD9]">
                    Part {a.part} · Lượt {a.turn_id}
                  </span>
                  <span className="text-[11px] font-mono text-[#8B6275]">{countWords(a.text)} từ</span>
                </div>

                <div className="flex items-start gap-3">
                  <div className="w-8 h-8 rounded-full bg-[#FFEBF3] border border-[#FFCCD9] flex items-center justify-center flex-shrink-0 text-xs shadow-xs">
                    🎀
                  </div>
                  <div className="flex-1 bg-[#FFF9FC] border border-[#FFE6F0] rounded-2xl rounded-tl-xs p-3.5 space-y-1.5 shadow-2xs">
                    <div className="flex items-center justify-between">
                      <span className="text-[11px] font-bold text-[#E04A86]">Giám khảo Pippi</span>
                      <button
                        onClick={() => handleSpeak(a.turn_id, a.question)}
                        className={`text-[11px] px-2 py-0.5 rounded-lg font-medium flex items-center gap-1 transition-colors ${
                          playing
                            ? 'bg-[#E04A86] text-white animate-pulse'
                            : 'bg-white border border-[#FFCCD9] text-[#E04A86] hover:bg-[#FFEBF3]'
                        }`}
                        title="Nghe lại câu hỏi"
                      >
                        {playing ? <VolumeX className="w-3 h-3" /> : <Volume2 className="w-3 h-3" />}
                        <span>{playing ? 'Dừng' : 'Nghe lại'}</span>
                      </button>
                    </div>
                    <p className="text-xs sm:text-sm text-[#5B2B3F] font-medium leading-relaxed whitespace-pre-line">
                      "{a.question}"
                    </p>
                  </div>
                </div>

                <div className="flex items-start gap-3 justify-end pl-8">
                  <div className="flex-1 bg-[#FFF5F9] border border-[#FFCCD9] rounded-2xl rounded-tr-xs p-3.5 space-y-1.5 shadow-2xs text-right">
                    <div className="flex items-center justify-between">
                      <span className="text-[10px] font-mono text-[#8B6275]">Candidate Response</span>
                      <span className="text-[11px] font-bold text-[#5B2B3F]">Thí sinh (Bạn)</span>
                    </div>
                    <p className="text-xs sm:text-sm text-[#5B2B3F] leading-relaxed text-left whitespace-pre-wrap break-words">
                      {a.text}
                    </p>
                  </div>
                  <div className="w-8 h-8 rounded-full bg-[#FF6FA5] text-white flex items-center justify-center flex-shrink-0 text-xs font-bold shadow-xs">
                    <User className="w-4 h-4" />
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </section>

      <AgentTracePanel sessionId={session.session_id} />

      <section className="stationery-card rounded-2xl p-5 bg-white border border-[#FFE0EC] flex flex-wrap items-center justify-between gap-4 shadow-sm">
        <div className="flex flex-wrap gap-3">
          <button
            onClick={() => downloadTranscriptTxt(session)}
            className="px-5 py-3 rounded-xl bg-white hover:bg-[#FFF5F9] border-2 border-[#FFCCD9] text-[#5B2B3F] font-bold text-xs sm:text-sm flex items-center gap-2 transition-all shadow-xs hover:border-[#FF6FA5] cursor-pointer"
          >
            <Download className="w-4 h-4 text-[#FF6FA5]" />
            <span>📥 Tải transcript (.txt)</span>
          </button>
          {assessment && (
            <button
              onClick={() => downloadResultJson(session)}
              className="px-5 py-3 rounded-xl bg-white hover:bg-[#FFF5F9] border-2 border-[#FFCCD9] text-[#5B2B3F] font-bold text-xs sm:text-sm flex items-center gap-2 transition-all shadow-xs hover:border-[#FF6FA5] cursor-pointer"
            >
              <Download className="w-4 h-4 text-[#FF6FA5]" />
              <span>📥 Tải kết quả (.json)</span>
            </button>
          )}
        </div>
        <button
          onClick={onNewPractice}
          className="px-6 py-3 rounded-xl bg-gradient-to-r from-[#FF6FA5] to-[#E04A86] hover:from-[#E04A86] hover:to-[#5B2B3F] text-white font-bold text-xs sm:text-sm flex items-center gap-2 transition-all shadow-md active:scale-95 cursor-pointer"
        >
          <RotateCcw className="w-4 h-4" />
          <span>🌸 Chọn bài luyện tập khác</span>
        </button>
      </section>
    </div>
  );
};
