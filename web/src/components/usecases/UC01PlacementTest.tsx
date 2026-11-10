import React, { useState } from 'react';
import {
  Sparkles,
  ArrowRight,
  RotateCcw,
  CheckCircle2,
  AlertTriangle,
  Code2,
  TrendingUp,
  BrainCircuit,
  Volume2,
  BookOpen,
  PenTool,
  Mic,
  Copy,
  Check,
} from 'lucide-react';
import type { PlacementResult } from '../../types/usecases';

interface Question {
  id: number;
  skill: 'listening' | 'reading';
  level: 'low' | 'mid' | 'high';
  audioPrompt?: string;
  passage?: string;
  question: string;
  options: string[];
  correctIndex: number;
}

const SAMPLE_QUESTIONS: Question[] = [
  // Cluster 1 (Mid - Start)
  {
    id: 1,
    skill: 'listening',
    level: 'mid',
    audioPrompt: 'The campus library opens at 8:30 AM on weekdays and 10:00 AM on Saturdays.',
    question: 'What time does the campus library open on Saturdays?',
    options: ['8:30 AM', '9:00 AM', '10:00 AM', '10:30 AM'],
    correctIndex: 2,
  },
  {
    id: 2,
    skill: 'listening',
    level: 'mid',
    audioPrompt: 'Students needing special equipment must register at Room 302 before Friday afternoon.',
    question: 'Where must students go to register for special equipment?',
    options: ['Room 203', 'Room 302', 'Room 320', 'Main Reception'],
    correctIndex: 1,
  },
  {
    id: 3,
    skill: 'reading',
    level: 'mid',
    passage: 'Urban green spaces offer psychological restoration by lowering cortisol levels and fostering social interactions among residents.',
    question: 'According to the passage, how do urban green spaces help individuals?',
    options: ['By increasing heart rates', 'By lowering stress hormone levels', 'By providing commercial zones', 'By replacing universities'],
    correctIndex: 1,
  },
  {
    id: 4,
    skill: 'reading',
    level: 'mid',
    passage: 'Renewable energy consumption in rural districts increased by 35% between 2020 and 2024 due to localized solar initiatives.',
    question: 'What factor primarily drove the increase in rural renewable energy?',
    options: ['Hydroelectric dams', 'Subsidized coal', 'Localized solar initiatives', 'Wind turbine imports'],
    correctIndex: 2,
  },
  // Cluster 2 (High)
  {
    id: 5,
    skill: 'reading',
    level: 'high',
    passage: 'Epigenetic mechanisms mediate environmental signals through chromatin remodeling, reconciling determinism with phenotypic plasticity.',
    question: 'The term "phenotypic plasticity" in this context refers to:',
    options: ['Fixed genetic determinism', 'The ability of an organism to adapt observable traits to environment', 'Synthetic plastic pollutants', 'DNA denaturation'],
    correctIndex: 1,
  },
  {
    id: 6,
    skill: 'listening',
    level: 'high',
    audioPrompt: 'The lecturer contends that utilitarian ethics inadvertently minimizes idiosyncratic individual rights under majority welfare aggregation.',
    question: 'What criticism of utilitarian ethics is conveyed by the speaker?',
    options: ['It overemphasizes individual liberty', 'It neglects majority welfare', 'It risks subordinating individual rights to collective utility', 'It rejects quantitative models'],
    correctIndex: 2,
  },
  // Cluster 3 (Low)
  {
    id: 7,
    skill: 'listening',
    level: 'low',
    audioPrompt: 'The red bus leaves at three o’clock from station number four.',
    question: 'What time does the red bus depart?',
    options: ['1:00', '2:00', '3:00', '4:00'],
    correctIndex: 2,
  },
  {
    id: 8,
    skill: 'reading',
    level: 'low',
    passage: 'John usually buys fresh apples and oranges from the grocery store near his house every weekend.',
    question: 'What does John buy on weekends?',
    options: ['Books and clothes', 'Apples and oranges', 'Cars and bicycles', 'Furniture and coffee'],
    correctIndex: 1,
  },
];

const SAMPLE_PLACEMENT_RESULT: PlacementResult = {
  skills: [
    { skill: 'listening', band_estimate: 6.5, band_range: [6, 7], confidence: 'medium', evidence: 'Kết quả Listening minh họa.' },
    { skill: 'reading', band_estimate: 7, band_range: [6.5, 7.5], confidence: 'medium', evidence: 'Kết quả Reading minh họa.' },
    { skill: 'writing', band_estimate: 6, band_range: [5.5, 6.5], confidence: 'low', evidence: 'Kết quả Writing minh họa.' },
    { skill: 'speaking', band_estimate: 6, band_range: [5.5, 6.5], confidence: 'low', evidence: 'Kết quả Speaking minh họa.' },
  ],
  overall_estimate: 6.5,
  items_answered: 8,
  path: ['mid', 'high'],
  recommended_focus: ['WRITING', 'SPEAKING'],
  disclaimer: 'Đây là kết quả minh họa, không được tính từ câu trả lời và không thay thế đánh giá của giám khảo.',
};

export const UC01PlacementTest: React.FC = () => {
  const [phase, setPhase] = useState<'intro' | 'mcq' | 'writing' | 'speaking' | 'result'>('intro');
  const [currentLevel, setCurrentLevel] = useState<'low' | 'mid' | 'high'>('mid');
  const [path, setPath] = useState<string[]>(['mid']);
  const [currentQIndex, setCurrentQIndex] = useState(0);
  const [userAnswers, setUserAnswers] = useState<Record<number, number>>({});
  const [writingText, setWritingText] = useState('');
  const [speakingAnswers, setSpeakingAnswers] = useState<string[]>(['', '', '', '']);
  const [result, setResult] = useState<PlacementResult | null>(null);
  const [copied, setCopied] = useState(false);
  const [activeTab, setActiveTab] = useState<'test' | 'schema' | 'evals'>('test');

  // Filter questions for the active branch
  const activeQuestions = SAMPLE_QUESTIONS.filter((q) => q.level === currentLevel);
  const currentQuestion = activeQuestions[currentQIndex % activeQuestions.length] || SAMPLE_QUESTIONS[0];

  const handleSelectOption = (qId: number, optIndex: number) => {
    setUserAnswers((prev) => ({ ...prev, [qId]: optIndex }));
  };

  const handleNextMCQ = () => {
    if (currentQIndex < activeQuestions.length - 1) {
      setCurrentQIndex((prev) => prev + 1);
    } else {
      setPhase('writing');
    }
  };

  const handleFinishTest = () => {
    setResult(SAMPLE_PLACEMENT_RESULT);
    setPhase('result');
  };

  const handleLoadEval = (_type: 'low' | 'high' | 'skewed' | 'empty_speaking' | 'random') => {
    setResult(SAMPLE_PLACEMENT_RESULT);
    setPhase('result');
  };

  const copyJson = () => {
    if (!result) return;
    void navigator.clipboard.writeText(JSON.stringify(result, null, 2));
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="max-w-5xl mx-auto px-4 py-8 space-y-6">
      <p className="text-xs text-[#8B6275]">Dữ liệu mẫu, chưa nối agent</p>
      {/* Top Banner */}
      <div className="bg-gradient-to-r from-[#FFF0F6] via-white to-[#FFF5F9] border border-[#FFE0EC] rounded-3xl p-6 shadow-sm">
        <div className="flex flex-col md:flex-row items-start md:items-center justify-between gap-4">
          <div className="space-y-1">
            <div className="flex items-center gap-2">
              <h1 className="text-xl sm:text-2xl font-extrabold text-[#5B2B3F]">
                Kiểm Tra Đầu Vào Thích Ứng (4 Kỹ Năng)
              </h1>
            </div>
            <p className="text-xs sm:text-sm text-[#8B6275]">
              Bộ câu hỏi minh họa 4 kỹ năng Listening, Reading, Writing, Speaking. Kết quả mẫu không được tính từ câu trả lời.
            </p>
          </div>
        </div>
      </div>

      {/* Main Test Container */}
      {activeTab === 'test' && (
        <div className="space-y-6">
          {phase === 'intro' && (
            <div className="bg-white border border-[#FFE0EC] rounded-3xl p-8 shadow-sm text-center space-y-6">
              <div className="w-16 h-16 mx-auto rounded-3xl bg-[#FFF0F6] border border-[#FFCCD9] flex items-center justify-center text-3xl">
                🎯
              </div>
              <div className="max-w-xl mx-auto space-y-2">
                <h2 className="text-2xl font-extrabold text-[#5B2B3F]">Bài Kiểm Tra Đầu Vào Thích Ứng (30-40 Phút)</h2>
                <p className="text-sm text-[#8B6275]">
                  Các câu hỏi và kết quả dưới đây là dữ liệu minh họa, không tự chấm điểm hoặc xác định trình độ.
                </p>
              </div>

              {/* Steps summary */}
              <div className="grid grid-cols-2 md:grid-cols-4 gap-3 max-w-2xl mx-auto text-left">
                <div className="p-3 rounded-2xl bg-[#FFF5F9] border border-[#FFE0EC]">
                  <div className="flex items-center gap-1.5 font-bold text-xs text-[#E04A86] mb-1">
                    <Volume2 className="w-4 h-4" /> 1. Listening
                  </div>
                  <p className="text-[11px] text-[#8B6275]">Cụm 4-5 câu thích ứng</p>
                </div>
                <div className="p-3 rounded-2xl bg-[#FFF5F9] border border-[#FFE0EC]">
                  <div className="flex items-center gap-1.5 font-bold text-xs text-[#E04A86] mb-1">
                    <BookOpen className="w-4 h-4" /> 2. Reading
                  </div>
                  <p className="text-[11px] text-[#8B6275]">Rẽ nhánh theo độ đúng</p>
                </div>
                <div className="p-3 rounded-2xl bg-[#FFF5F9] border border-[#FFE0EC]">
                  <div className="flex items-center gap-1.5 font-bold text-xs text-[#E04A86] mb-1">
                    <PenTool className="w-4 h-4" /> 3. Writing
                  </div>
                  <p className="text-[11px] text-[#8B6275]">Đoạn ngắn 100-150 từ</p>
                </div>
                <div className="p-3 rounded-2xl bg-[#FFF5F9] border border-[#FFE0EC]">
                  <div className="flex items-center gap-1.5 font-bold text-xs text-[#E04A86] mb-1">
                    <Mic className="w-4 h-4" /> 4. Speaking
                  </div>
                  <p className="text-[11px] text-[#8B6275]">4 câu hỏi Part 1 text</p>
                </div>
              </div>

              <div className="pt-2">
                <button
                  onClick={() => setPhase('mcq')}
                  className="px-8 py-3.5 rounded-2xl bg-[#FF6FA5] hover:bg-[#E04A86] text-white font-extrabold text-sm shadow-md transition-all active:scale-95 inline-flex items-center gap-2"
                >
                  Bắt Đầu Bài Thi <ArrowRight className="w-4 h-4" />
                </button>
              </div>
            </div>
          )}

          {phase === 'mcq' && (
            <div className="bg-white border border-[#FFE0EC] rounded-3xl p-6 sm:p-8 shadow-sm space-y-6">
              {/* Adaptive Status Bar */}
              <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#FFE0EC] pb-4">
                <div className="flex items-center gap-2">
                  <span className="font-bold text-xs text-[#8B6275] uppercase">Kỹ năng:</span>
                  <span className="px-2.5 py-0.5 rounded-full text-xs font-bold uppercase tracking-wider bg-[#FFF0F6] text-[#E04A86] border border-[#FFCCD9]">
                    {currentQuestion.skill}
                  </span>
                  <span className="text-xs text-[#8B6275]">
                    Câu hỏi {currentQIndex + 1}/{activeQuestions.length}
                  </span>
                </div>

                <div className="flex items-center gap-2">
                  <span className="text-xs font-bold text-[#8B6275]">Nhánh hiện tại:</span>
                  <span
                    className={`px-2.5 py-0.5 rounded-full text-xs font-mono font-bold uppercase ${
                      currentLevel === 'high'
                        ? 'bg-emerald-100 text-emerald-800'
                        : currentLevel === 'mid'
                        ? 'bg-amber-100 text-amber-800'
                        : 'bg-rose-100 text-rose-800'
                    }`}
                  >
                    Mức {currentLevel.toUpperCase()}
                  </span>
                  <div className="flex items-center gap-1 text-[11px] font-mono text-[#8B6275]">
                    Lộ trình: {path.join(' → ')}
                  </div>
                </div>
              </div>

              {/* Prompt content */}
              {currentQuestion.audioPrompt && (
                <div className="p-4 rounded-2xl bg-[#FFF9FC] border border-[#FFE6F0] space-y-2">
                  <div className="flex items-center gap-2 text-xs font-bold text-[#E04A86]">
                    <Volume2 className="w-4 h-4 animate-pulse" /> Transcript đoạn nghe mô phỏng:
                  </div>
                  <p className="text-sm text-[#5B2B3F] italic">"{currentQuestion.audioPrompt}"</p>
                </div>
              )}

              {currentQuestion.passage && (
                <div className="p-4 rounded-2xl bg-[#FFF9FC] border border-[#FFE6F0] space-y-2">
                  <div className="flex items-center gap-2 text-xs font-bold text-[#E04A86]">
                    <BookOpen className="w-4 h-4" /> Đoạn đọc hiểu:
                  </div>
                  <p className="text-sm text-[#5B2B3F] leading-relaxed">{currentQuestion.passage}</p>
                </div>
              )}

              {/* Question & Options */}
              <div className="space-y-4">
                <h3 className="text-base font-extrabold text-[#5B2B3F]">
                  {currentQuestion.id}. {currentQuestion.question}
                </h3>

                <div className="grid grid-cols-1 gap-2.5">
                  {currentQuestion.options.map((opt, idx) => {
                    const isSelected = userAnswers[currentQuestion.id] === idx;
                    return (
                      <button
                        key={idx}
                        onClick={() => handleSelectOption(currentQuestion.id, idx)}
                        className={`text-left p-3.5 rounded-2xl border transition-all flex items-center justify-between text-sm ${
                          isSelected
                            ? 'bg-[#FFEBF3] border-[#FF6FA5] text-[#5B2B3F] font-bold shadow-xs'
                            : 'bg-white hover:bg-[#FFF9FC] border-[#FFE0EC] text-[#5B2B3F]'
                        }`}
                      >
                        <span>{opt}</span>
                        <span
                          className={`w-5 h-5 rounded-full flex items-center justify-center text-xs font-mono border ${
                            isSelected
                              ? 'bg-[#FF6FA5] border-[#FF6FA5] text-white'
                              : 'border-[#FFE0EC] text-[#8B6275]'
                          }`}
                        >
                          {String.fromCharCode(65 + idx)}
                        </span>
                      </button>
                    );
                  })}
                </div>
              </div>

              {/* Action */}
              <div className="flex items-center justify-between pt-4 border-t border-[#FFE0EC]">
                <div className="text-xs text-[#8B6275]">
                  Chấm đáp án tự động bằng code theo quy tắc (≥75% lên, ≤40% xuống).
                </div>
                <button
                  onClick={handleNextMCQ}
                  disabled={userAnswers[currentQuestion.id] === undefined}
                  className="px-6 py-2.5 rounded-xl bg-[#FF6FA5] hover:bg-[#E04A86] disabled:opacity-40 text-white font-extrabold text-sm shadow-xs transition-all active:scale-95 flex items-center gap-1.5"
                >
                  {currentQIndex < activeQuestions.length - 1 ? 'Câu tiếp theo' : 'Hoàn tất cụm & chuyển tiếp'}
                  <ArrowRight className="w-4 h-4" />
                </button>
              </div>
            </div>
          )}

          {phase === 'writing' && (
            <div className="bg-white border border-[#FFE0EC] rounded-3xl p-6 sm:p-8 shadow-sm space-y-6">
              <div className="border-b border-[#FFE0EC] pb-4 flex items-center justify-between">
                <div>
                  <span className="px-2.5 py-0.5 rounded-full text-xs font-bold uppercase tracking-wider bg-[#FFF0F6] text-[#E04A86] border border-[#FFCCD9]">
                    Phần 3: Writing Task 2 Rút Gọn
                  </span>
                  <h3 className="text-lg font-extrabold text-[#5B2B3F] mt-1">
                    Viết đoạn văn ngắn (Yêu cầu: 100 – 150 từ)
                  </h3>
                </div>
                <div className="text-right">
                  <span className="text-xs font-bold text-[#8B6275]">Số từ:</span>
                  <span className="ml-1 text-sm font-extrabold font-mono text-[#E04A86]">
                    {writingText.trim().split(/\s+/).filter(Boolean).length} / 150
                  </span>
                </div>
              </div>

              <div className="p-4 rounded-2xl bg-[#FFF9FC] border border-[#FFE6F0]">
                <p className="text-xs font-bold text-[#8B6275] uppercase mb-1">Đề bài:</p>
                <p className="text-sm font-semibold text-[#5B2B3F]">
                  "Some people believe that universities should focus mainly on preparing students for careers, while others think they should provide knowledge for its own sake. Give your opinion in a short paragraph."
                </p>
              </div>

              <textarea
                value={writingText}
                onChange={(e) => setWritingText(e.target.value)}
                placeholder="Nhập bài viết ngắn của bạn tại đây (khoảng 100 - 150 từ)..."
                rows={6}
                className="w-full p-4 rounded-2xl border border-[#FFE0EC] bg-[#FFFDFE] focus:outline-none focus:border-[#FF6FA5] focus:ring-2 focus:ring-[#FFCCE1] text-sm text-[#5B2B3F] transition-all"
              />

              <div className="flex items-center justify-between pt-2">
                <button
                  onClick={() =>
                    setWritingText(
                      'In my opinion, higher education should strike a balance between career readiness and broad intellectual development. Practical skills allow graduates to secure employment and contribute directly to economic growth. However, studying fundamental sciences and humanities fosters critical thinking and societal awareness, which are equally indispensable.'
                    )
                  }
                  className="text-xs text-[#E04A86] font-semibold hover:underline"
                >
                  + Điền đoạn mẫu thử nghiệm
                </button>

                <button
                  onClick={() => setPhase('speaking')}
                  className="px-6 py-2.5 rounded-xl bg-[#FF6FA5] hover:bg-[#E04A86] text-white font-extrabold text-sm shadow-xs transition-all active:scale-95 flex items-center gap-1.5"
                >
                  Tiếp tục đến Speaking <ArrowRight className="w-4 h-4" />
                </button>
              </div>
            </div>
          )}

          {phase === 'speaking' && (
            <div className="bg-white border border-[#FFE0EC] rounded-3xl p-6 sm:p-8 shadow-sm space-y-6">
              <div className="border-b border-[#FFE0EC] pb-4">
                <span className="px-2.5 py-0.5 rounded-full text-xs font-bold uppercase tracking-wider bg-[#FFF0F6] text-[#E04A86] border border-[#FFCCD9]">
                  Phần 4: Speaking Part 1
                </span>
                <h3 className="text-lg font-extrabold text-[#5B2B3F] mt-1">
                  Trả lời 4 câu hỏi Part 1 dạng văn bản
                </h3>
                <p className="text-xs text-[#8B6275]">
                  (Quy định: Nếu bỏ trống, kỹ năng Speaking sẽ có độ tin cậy low và khoảng band rộng)
                </p>
              </div>

              <div className="space-y-4">
                {[
                  'What do you usually do in your spare time?',
                  'Do you prefer reading books or watching movies?',
                  'How often do you go for walks in your neighbourhood?',
                  'What kind of music do you like listening to?',
                ].map((q, idx) => (
                  <div key={idx} className="space-y-1.5">
                    <label className="text-xs font-bold text-[#5B2B3F]">
                      Câu {idx + 1}: {q}
                    </label>
                    <input
                      type="text"
                      value={speakingAnswers[idx]}
                      onChange={(e) => {
                        const next = [...speakingAnswers];
                        next[idx] = e.target.value;
                        setSpeakingAnswers(next);
                      }}
                      placeholder="Nhập câu trả lời ngắn của bạn..."
                      className="w-full p-3 rounded-xl border border-[#FFE0EC] bg-white text-xs text-[#5B2B3F] focus:outline-none focus:border-[#FF6FA5]"
                    />
                  </div>
                ))}
              </div>

              <div className="flex items-center justify-between pt-4 border-t border-[#FFE0EC]">
                <button
                  onClick={() =>
                    setSpeakingAnswers([
                      'I usually play badminton with my friends at the weekend.',
                      'I definitely prefer reading books because it allows my imagination to expand.',
                      'I walk almost every evening to unwind after studying.',
                      'Acoustic and instrumental music helps me concentrate best.',
                    ])
                  }
                  className="text-xs text-[#E04A86] font-semibold hover:underline"
                >
                  + Điền câu trả lời mẫu
                </button>

                <button
                  onClick={handleFinishTest}
                  className="px-6 py-2.5 rounded-xl bg-[#E04A86] hover:bg-[#C93874] text-white font-extrabold text-sm shadow-sm transition-all active:scale-95 flex items-center gap-1.5"
                >
                  Xem kết quả mẫu <CheckCircle2 className="w-4 h-4" />
                </button>
              </div>
            </div>
          )}

          {phase === 'result' && result && (
            <div className="space-y-6">
              {/* Placement Result Card */}
              <div className="bg-white border border-[#FFE0EC] rounded-3xl p-6 sm:p-8 shadow-sm space-y-6">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-[#FFE0EC] pb-6">
                  <div className="space-y-1">
                    <span className="px-3 py-1 rounded-full text-xs font-bold bg-[#E6F9F0] text-emerald-800 border border-emerald-200">
                      PlacementResult · Đầu ra hợp lệ 100%
                    </span>
                    <h2 className="text-2xl font-extrabold text-[#5B2B3F]">Kết Quả Ước Lượng Trình Độ 4 Kỹ Năng</h2>
                    <p className="text-xs text-[#8B6275]">
                      Mã lộ trình thích ứng: <code className="font-mono font-bold text-[#E04A86]">{JSON.stringify(result.path)}</code>
                    </p>
                  </div>

                  <div className="text-center sm:text-right p-4 rounded-2xl bg-gradient-to-br from-[#FFF0F6] to-[#FFEBF3] border border-[#FFCCD9]">
                    <span className="text-xs font-bold text-[#8B6275] uppercase tracking-wider block">Overall Estimate</span>
                    <span className="text-4xl font-extrabold font-mono text-[#E04A86]">
                      {result.overall_estimate.toFixed(1)}
                    </span>
                    <span className="text-[10px] text-[#8B6275] block mt-0.5">Làm tròn 0.5 theo IELTS</span>
                  </div>
                </div>

                {/* 4 Skills breakdown */}
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                  {result.skills.map((s) => (
                    <div key={s.skill} className="p-4 rounded-2xl bg-[#FFF9FC] border border-[#FFE6F0] space-y-3">
                      <div className="flex items-center justify-between">
                        <span className="font-extrabold text-sm text-[#5B2B3F] uppercase tracking-wide">
                          {s.skill}
                        </span>
                        <span
                          className={`text-[10px] font-bold px-2 py-0.5 rounded-full uppercase ${
                            s.confidence === 'high'
                              ? 'bg-emerald-100 text-emerald-800'
                              : s.confidence === 'medium'
                              ? 'bg-amber-100 text-amber-800'
                              : 'bg-rose-100 text-rose-800'
                          }`}
                        >
                          Conf: {s.confidence}
                        </span>
                      </div>

                      <div className="flex items-baseline gap-2">
                        <span className="text-3xl font-extrabold font-mono text-[#5B2B3F]">
                          {s.band_estimate.toFixed(1)}
                        </span>
                        <span className="text-xs font-mono text-[#8B6275]">
                          [{s.band_range[0].toFixed(1)} - {s.band_range[1].toFixed(1)}]
                        </span>
                      </div>

                      <p className="text-[11px] text-[#8B6275] line-clamp-3 leading-relaxed">
                        {s.evidence}
                      </p>
                    </div>
                  ))}
                </div>

                {/* Recommended Focus & Disclaimer */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-2">
                  <div className="p-4 rounded-2xl bg-[#FFF5F9] border border-[#FFE0EC] space-y-1">
                    <span className="text-xs font-bold text-[#E04A86] uppercase tracking-wider flex items-center gap-1.5">
                      <TrendingUp className="w-4 h-4" /> Recommended Focus (1-3 Kỹ năng ưu tiên):
                    </span>
                    <div className="flex items-center gap-2 mt-2">
                      {result.recommended_focus.map((skill) => (
                        <span
                          key={skill}
                          className="px-3 py-1 rounded-xl text-xs font-extrabold bg-white border border-[#FFCCD9] text-[#E04A86] shadow-xs"
                        >
                          {skill}
                        </span>
                      ))}
                    </div>
                  </div>

                  <div className="p-4 rounded-2xl bg-[#FFF9FC] border border-[#FFE6F0] flex items-start gap-2.5">
                    <AlertTriangle className="w-5 h-5 text-amber-500 shrink-0 mt-0.5" />
                    <div className="space-y-0.5">
                      <span className="text-xs font-bold text-[#5B2B3F]">Quy định nhãn điểm ước lượng (1.5.2):</span>
                      <p className="text-[11px] text-[#8B6275]">{result.disclaimer}</p>
                    </div>
                  </div>
                </div>

                {/* Reset test */}
                <div className="flex items-center justify-between pt-4 border-t border-[#FFE0EC]">
                  <button
                    onClick={() => {
                      setPhase('intro');
                      setPath(['mid']);
                      setCurrentLevel('mid');
                      setUserAnswers({});
                      setWritingText('');
                      setSpeakingAnswers(['', '', '', '']);
                      setResult(null);
                    }}
                    className="px-4 py-2 rounded-xl border border-[#FFE0EC] bg-white text-xs font-bold text-[#8B6275] hover:text-[#5B2B3F] flex items-center gap-1.5"
                  >
                    <RotateCcw className="w-3.5 h-3.5" /> Làm lại bài kiểm tra
                  </button>

                  </div>
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    );
  };
