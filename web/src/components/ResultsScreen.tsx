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
  MessageCircle,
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
  fluency_coherence: 'Fluency & Coherence · Độ trôi chảy (đánh giá qua văn bản)',
  lexical_resource: 'Lexical Resource · Vốn từ vựng',
  grammatical_range_accuracy: 'Grammatical Range & Accuracy · Ngữ pháp',
  pronunciation: 'Pronunciation · Phát âm (không chấm)',
};

const FLAG_LABELS: Record<string, string> = {
  future_question_request_blocked: 'Bạn đã yêu cầu xem trước câu hỏi sau; yêu cầu này bị chặn theo quy tắc phiên thi.',
  injection_detected: 'Bài làm có đoạn giống chỉ dẫn gửi cho hệ thống nên không được tính vào điểm.',
  off_topic: 'Một số câu trả lời lạc đề.',
  possible_plagiarism: 'Có dấu hiệu sao chép nội dung.',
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
      {/* Summary */}
      <section className="rounded-2xl p-5 sm:p-6 bg-white border border-[#F3E3E3]">
        <div className="flex flex-col sm:flex-row items-center sm:items-start justify-between gap-5">
          <div className="flex items-start gap-4">
            <div className="flex-shrink-0">
              <PippiMascot mood="celebrating" size={72} />
            </div>
            <div className="space-y-2">
              <h1 className="font-display text-2xl sm:text-3xl font-semibold text-[#45303F]">
                Kết quả luyện IELTS Speaking
              </h1>
              <p className="text-sm text-[#75606F]">
                Chủ đề: <strong className="font-semibold text-[#45303F]">{session.topic}</strong> · Mã phiên{' '}
                <span className="font-semibold tabular-nums text-[#C73C78]">{session.code}</span>
              </p>
              <div className="flex flex-wrap items-center gap-2 text-sm tabular-nums">
                <span className="px-3 py-1 rounded-full bg-[#FFF5F8] text-[#45303F]">
                  Đã trả lời {session.progress.answered}/{session.progress.total} câu
                </span>
                <span className="px-3 py-1 rounded-full bg-[#FFF5F8] text-[#45303F]">
                  Thời gian {elapsedMin} phút {String(elapsedSec).padStart(2, '0')} giây
                </span>
              </div>
            </div>
          </div>

          {assessment && assessment.overall_band !== null && (
            <div className="rounded-2xl border border-[#F3E3E3] bg-[#FFF5F8] px-5 py-3 text-center flex-shrink-0">
              <span className="text-sm text-[#75606F] block">Band ước lượng (từ văn bản)</span>
              <span className="text-3xl font-semibold tabular-nums text-[#C73C78]">
                {assessment.overall_band.toFixed(1)}
                <span className="text-sm font-normal text-[#75606F]"> / 9.0</span>
              </span>
              {assessment.band_review && (
                <span className="text-xs block text-[#75606F]">{assessment.band_review.label}</span>
              )}
            </div>
          )}
          {assessment && assessment.overall_band === null && (
            <div className="bg-[#FFFDF7] border border-[#FFE499] text-[#A66300] px-5 py-3 rounded-2xl text-center max-w-[14rem] flex-shrink-0">
              <span className="text-sm font-semibold block">
                {assessment.band_review?.label ?? 'Đang chờ giáo viên duyệt'}
              </span>
              <span className="text-xs block">Band sẽ hiện sau khi giáo viên duyệt.</span>
            </div>
          )}
        </div>
      </section>

      {verification === 'pending_human_review' && (
        <div className="bg-[#FFFDF7] border border-[#FFE499] rounded-2xl p-4 text-sm text-[#A66300] flex items-start gap-3" role="note">
          <AlertTriangle className="w-4 h-4 text-amber-600 flex-shrink-0 mt-0.5" />
          <span>Bộ đề nháp do AI biên soạn, đang chờ nhóm rà soát. Kết quả chưa dựa trên đề đã được duyệt.</span>
        </div>
      )}

      {!assessment && (
        <div className="bg-[#FFF0F2] border border-[#FFB8C6] rounded-2xl p-4 text-sm text-red-800">
          Phiên đã hoàn tất nhưng máy chủ chưa trả về đánh giá.
        </div>
      )}

      {assessment && (
        <section className="space-y-5">
          <div className="flex items-center justify-between">
            <h2 className="font-display text-xl font-semibold text-[#45303F] flex items-center gap-2">
              <Award className="w-5 h-5 text-[#75606F]" aria-hidden="true" />
              <span>Nhận xét theo tiêu chí</span>
            </h2>
            <span className="text-sm text-[#75606F]">
              Độ tin cậy: <strong>{CONFIDENCE_LABELS[assessment.confidence] ?? assessment.confidence}</strong>
            </span>
          </div>

          <div className="bg-[#FFFDF7] border border-[#FFE499] rounded-2xl p-4 text-sm text-[#A66300] flex items-start gap-3">
            <AlertTriangle className="w-4 h-4 text-amber-600 flex-shrink-0 mt-0.5" />
            <div className="space-y-1 leading-relaxed">
              <p className="font-semibold">{assessment.disclaimer}</p>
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
                  className="rounded-2xl bg-white border border-[#F3E3E3] overflow-hidden"
                >
                  <button
                    type="button"
                    onClick={() => setExpanded((p) => ({ ...p, [crit.criterion]: !p[crit.criterion] }))}
                    className="w-full p-4 bg-white hover:bg-[#FFF5F8] flex items-center justify-between text-left transition-colors cursor-pointer"
                  >
                    <div className="flex items-center gap-3">
                      <span className={`w-3 h-3 rounded-full ${assessed ? 'bg-emerald-500' : 'bg-gray-300'}`} />
                      <span className="font-semibold text-sm text-[#45303F]">
                        {CRITERION_LABELS[crit.criterion] ?? crit.criterion}
                      </span>
                    </div>
                    <div className="flex items-center gap-3">
                      <span
                        className={`px-3 py-1 rounded-full text-xs font-semibold tabular-nums ${
                          assessed
                            ? 'bg-[#FFF5F8] text-[#C73C78]'
                            : crit.status === 'assessed'
                            ? 'bg-amber-50 text-amber-800'
                            : 'bg-[#F5EFEF] text-[#75606F]'
                        }`}
                      >
                        {assessed ? `Band ${crit.band!.toFixed(1)}` : crit.status === 'assessed' ? 'Chờ giáo viên duyệt' : 'Không chấm'}
                      </span>
                      {isOpen ? <ChevronUp className="w-4 h-4 text-[#75606F]" /> : <ChevronDown className="w-4 h-4 text-[#75606F]" />}
                    </div>
                  </button>

                  {isOpen && (
                    <div className="p-4 sm:p-5 border-t border-[#F3E3E3] space-y-3 text-sm text-[#45303F]">
                      <p className="leading-relaxed">{crit.comment}</p>

                      {crit.evidence.length > 0 && (
                        <div className="space-y-1.5 pt-1">
                          <span className="text-sm font-semibold text-[#75606F] block">
                            Dẫn chứng từ bài làm
                          </span>
                          {crit.evidence.map((ev, i) => (
                            <blockquote
                              key={i}
                              className="bg-[#FFFCFA] border-l-4 border-[#C73C78] p-2.5 rounded-r-xl text-sm text-[#45303F]"
                            >
                              "{ev.quote}"
                              <span className="block text-xs text-[#75606F] mt-1">
                                Lượt {ev.turn_id}
                              </span>
                            </blockquote>
                          ))}
                        </div>
                      )}

                      {crit.descriptor_refs.length > 0 && (
                        <p className="text-xs text-[#75606F] tabular-nums">
                          Dựa trên {crit.descriptor_refs.length} đoạn band descriptor chính thức.
                        </p>
                      )}
                    </div>
                  )}
                </div>
              );
            })}
          </div>

          <LexisIntake kind="speaking" id={session.session_id} />

          <div className="rounded-2xl p-5 bg-white border border-[#F3E3E3] space-y-3">
            <h3 className="text-base font-semibold text-[#45303F] flex items-center gap-2">
              <Lightbulb className="w-4 h-4 text-[#75606F]" aria-hidden="true" />
              <span>Gợi ý luyện tập tiếp theo</span>
            </h3>
            <div className="space-y-2">
              {assessment.improvements.map((tip, idx) => (
                <div key={idx} className="flex items-start gap-2.5 text-sm text-[#45303F]">
                  <CheckCircle2 className="w-4 h-4 text-[#C73C78] flex-shrink-0 mt-0.5" />
                  <span>{tip}</span>
                </div>
              ))}
            </div>
            {assessment.flags.length > 0 && (
              <ul className="text-xs text-[#A66300] space-y-0.5">
                {assessment.flags.map((f) => (
                  <li key={f}>{FLAG_LABELS[f] ?? 'Có dấu hiệu cần giáo viên xem lại.'}</li>
                ))}
              </ul>
            )}
            <div className="pt-2 border-t border-[#F3E3E3]">
              <a
                href="https://ielts.org/cdn/ielts-guides/ielts-speaking-band-descriptors.pdf"
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1.5 text-sm font-medium text-[#C73C78] hover:underline"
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
          <h2 className="font-display text-xl font-semibold text-[#45303F] flex items-center gap-2">
            <FileText className="w-5 h-5 text-[#75606F]" aria-hidden="true" />
            <span>Toàn bộ hội thoại</span>
          </h2>
          <span className="text-sm text-[#75606F] hidden sm:block">Câu hỏi của giám khảo và câu trả lời của bạn</span>
        </div>

        <div className="rounded-2xl p-5 sm:p-6 bg-white border border-[#F3E3E3] space-y-6">
          {session.answers.map((a) => {
            const playing = activeTtsTurn === a.turn_id;
            return (
              <div key={a.turn_id} className="space-y-3 border-b border-[#F3E3E3] pb-6 last:border-b-0 last:pb-0">
                <div className="flex items-center gap-2">
                  <span className="text-xs font-semibold px-2.5 py-0.5 rounded-full bg-[#FFF5F8] text-[#C73C78] tabular-nums">
                    Part {a.part} · Lượt {a.turn_id}
                  </span>
                  <span className="text-xs tabular-nums text-[#75606F]">{countWords(a.text)} từ</span>
                </div>

                <div className="flex items-start gap-3">
                  <div className="w-8 h-8 rounded-full bg-[#FFF5F8] text-[#C73C78] flex items-center justify-center flex-shrink-0">
                    <MessageCircle className="w-4 h-4" aria-hidden="true" />
                  </div>
                  <div className="flex-1 bg-[#FFFCFA] border border-[#F3E3E3] rounded-2xl rounded-tl-sm p-3.5 space-y-1.5">
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-semibold text-[#75606F]">Giám khảo Pippi</span>
                      <button
                        onClick={() => handleSpeak(a.turn_id, a.question)}
                        className={`text-xs px-2 py-0.5 rounded-lg font-medium flex items-center gap-1 transition-colors cursor-pointer ${
                          playing
                            ? 'bg-[#C73C78] text-white'
                            : 'bg-white border border-[#F3E3E3] text-[#C73C78] hover:bg-[#FFF5F8]'
                        }`}
                        title="Nghe lại câu hỏi"
                      >
                        {playing ? <VolumeX className="w-3 h-3" /> : <Volume2 className="w-3 h-3" />}
                        <span>{playing ? 'Dừng' : 'Nghe lại'}</span>
                      </button>
                    </div>
                    <p className="text-sm text-[#45303F] font-medium leading-relaxed whitespace-pre-line">
                      {a.question}
                    </p>
                  </div>
                </div>

                <div className="flex items-start gap-3 justify-end pl-8">
                  <div className="flex-1 bg-[#FFF5F8] border border-[#F3E3E3] rounded-2xl rounded-tr-sm p-3.5 space-y-1.5">
                    <span className="text-xs font-semibold text-[#75606F] block text-right">Bạn</span>
                    <p className="text-sm text-[#45303F] leading-relaxed text-left whitespace-pre-wrap break-words">
                      {a.text}
                    </p>
                  </div>
                  <div className="w-8 h-8 rounded-full bg-[#C73C78] text-white flex items-center justify-center flex-shrink-0">
                    <User className="w-4 h-4" />
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </section>

      <AgentTracePanel sessionId={session.session_id} />

      <section className="rounded-2xl p-5 bg-white border border-[#F3E3E3] flex flex-wrap items-center justify-between gap-4">
        <div className="flex flex-wrap gap-3">
          <button
            onClick={() => downloadTranscriptTxt(session)}
            className="px-4 py-2.5 rounded-xl bg-white hover:bg-[#FFF5F8] border border-[#F3E3E3] text-[#45303F] font-medium text-sm flex items-center gap-2 transition-colors cursor-pointer"
          >
            <Download className="w-4 h-4 text-[#75606F]" />
            <span>Tải hội thoại (.txt)</span>
          </button>
          {assessment && (
            <button
              onClick={() => downloadResultJson(session)}
              className="px-4 py-2.5 rounded-xl bg-white hover:bg-[#FFF5F8] border border-[#F3E3E3] text-[#45303F] font-medium text-sm flex items-center gap-2 transition-colors cursor-pointer"
            >
              <Download className="w-4 h-4 text-[#75606F]" />
              <span>Tải kết quả (.json)</span>
            </button>
          )}
        </div>
        <button
          onClick={onNewPractice}
          className="px-5 py-2.5 rounded-xl bg-[#C73C78] hover:bg-[#A8305F] text-white font-semibold text-sm flex items-center gap-2 transition-colors cursor-pointer"
        >
          <RotateCcw className="w-4 h-4" />
          <span>Luyện bài khác</span>
        </button>
      </section>
    </div>
  );
};
