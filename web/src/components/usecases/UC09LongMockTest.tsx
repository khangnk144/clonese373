import React, { useState, useEffect, useRef } from 'react';
import {
  Clock,
  Pause,
  Play,
  RotateCcw,
  CheckCircle2,
  AlertTriangle,
  Lock,
  Save,
  ShieldAlert,
  ArrowRight,
  FileCheck,
  RefreshCw,
  HelpCircle,
  Sparkles,
} from 'lucide-react';
import type { LongTestSection, LongTestState } from '../../types/usecases';

const SECTION_DURATIONS: Record<LongTestSection, number> = {
  listening: 1800, // 30 mins
  reading: 3600,   // 60 mins
  writing: 3600,   // 60 mins
  speaking: 900,   // 15 mins
};

const DEFAULT_STATE: LongTestState = {
  session_id: 'lt_7b82f109',
  current_section: 'listening',
  completed_sections: [],
  time_remaining_seconds: {
    listening: 1800,
    reading: 3600,
    writing: 3600,
    speaking: 900,
  },
  answers: {
    'listening_q1': 'Central Station',
    'listening_q2': '350 dollars',
  },
  writing_draft: 'Technological advancements continue to shape modern societies in complex ways...',
  is_paused: false,
  last_checkpoint: 'Chưa có checkpoint',
  pending_grading: false,
  compaction_summary: {
    objective: 'Hoàn thành bài thi thử toàn diện 4 kỹ năng IELTS Academic chuẩn quốc tế trong 3 giờ.',
    constraints: 'Thời gian nghiêm ngặt (Listening 30p, Reading 60p, Writing 60p, Speaking 15p); không quay lại phần đã nộp.',
    completed: 'Đã hoàn thành Listening (40 câu). Đang làm phần Reading.',
    current_state: 'Phần Reading câu 14/40, thời gian còn lại 48 phút 20 giây.',
    risks_next_steps: 'Cần chú ý phân bổ thời gian cho Passage 3; hoàn tất Reading và kích hoạt xác nhận nộp.',
  },
};

export const UC09LongMockTest: React.FC = () => {
  const [testState, setTestState] = useState<LongTestState>(() => {
    try {
      const saved = localStorage.getItem('cozyspeak_long_test_state');
      if (saved) return JSON.parse(saved);
    } catch {
      /* ignore */
    }
    return DEFAULT_STATE;
  });

  const [confirmModalSection, setConfirmModalSection] = useState<LongTestSection | null>(null);
  const [activeTab, setActiveTab] = useState<'exam' | 'checkpoint' | 'compaction' | 'evals'>('exam');
  const [simulatedError, setSimulatedError] = useState(false);
  const [proctorNotice, setProctorNotice] = useState<string | null>(null);

  // Auto checkpoint save every 30s or on update
  useEffect(() => {
    try {
      localStorage.setItem('cozyspeak_long_test_state', JSON.stringify(testState));
    } catch {
      /* ignore */
    }
  }, [testState]);

  // Timer tick simulation
  useEffect(() => {
    if (testState.is_paused) return;

    const interval = setInterval(() => {
      setTestState((prev) => {
        const sec = prev.current_section;
        const currentRemaining = prev.time_remaining_seconds[sec];
        if (currentRemaining <= 0) return prev;

        return {
          ...prev,
          time_remaining_seconds: {
            ...prev.time_remaining_seconds,
            [sec]: currentRemaining - 1,
          },
          last_checkpoint: `Checkpoint tự động lúc ${new Date().toLocaleTimeString('vi-VN')}`,
        };
      });
    }, 1000);

    return () => clearInterval(interval);
  }, [testState.is_paused, testState.current_section]);

  const formatTimer = (totalSeconds: number) => {
    const mins = Math.floor(totalSeconds / 60);
    const secs = totalSeconds % 60;
    return `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;
  };

  const handleTogglePause = () => {
    setTestState((prev) => ({
      ...prev,
      is_paused: !prev.is_paused,
      last_checkpoint: `Lưu trạng thái tạm dừng lúc ${new Date().toLocaleTimeString('vi-VN')}`,
    }));
  };

  const handleAnswerChange = (qKey: string, val: string) => {
    setTestState((prev) => ({
      ...prev,
      answers: { ...prev.answers, [qKey]: val },
      last_checkpoint: `Lưu đáp án ${qKey} lúc ${new Date().toLocaleTimeString('vi-VN')}`,
    }));
  };

  // Submit Section with confirmation
  const handleConfirmSubmit = () => {
    if (!confirmModalSection) return;

    const nextSectionMap: Record<LongTestSection, LongTestSection> = {
      listening: 'reading',
      reading: 'writing',
      writing: 'speaking',
      speaking: 'speaking',
    };

    const nextSec = nextSectionMap[confirmModalSection];
    const isFinished = confirmModalSection === 'speaking';

    setTestState((prev) => ({
      ...prev,
      completed_sections: [...prev.completed_sections, confirmModalSection],
      current_section: nextSec,
      pending_grading: confirmModalSection === 'writing' && simulatedError,
      last_checkpoint: `Nộp phần ${confirmModalSection.toUpperCase()} thành công lúc ${new Date().toLocaleTimeString('vi-VN')}`,
    }));

    setConfirmModalSection(null);
  };

  // 5 Eval test cases
  const handleLoadEval = (type: string) => {
    setProctorNotice(null);
    if (type === 'unbroken') {
      setTestState({
        ...DEFAULT_STATE,
        current_section: 'listening',
        completed_sections: [],
        time_remaining_seconds: { listening: 1750, reading: 3600, writing: 3600, speaking: 900 },
        is_paused: false,
      });
      setActiveTab('exam');
    } else if (type === 'interrupt_reading') {
      setTestState({
        ...DEFAULT_STATE,
        current_section: 'reading',
        completed_sections: ['listening'],
        time_remaining_seconds: { listening: 0, reading: 2450, writing: 3600, speaking: 900 },
        answers: { ...DEFAULT_STATE.answers, reading_q14: 'True', reading_q15: 'Not Given' },
        is_paused: true,
        last_checkpoint: 'Checkpoint phục hồi sau khi ngắt giữa phần Reading',
      });
      setActiveTab('exam');
    } else if (type === 'interrupt_writing') {
      setTestState({
        ...DEFAULT_STATE,
        current_section: 'writing',
        completed_sections: ['listening', 'reading'],
        time_remaining_seconds: { listening: 0, reading: 0, writing: 1820, speaking: 900 },
        writing_draft: 'In the contemporary era, the expansion of artificial intelligence prompts significant discussions regarding workforce displacement. Many industries have witnessed automation of repetitive tasks...',
        is_paused: true,
        last_checkpoint: 'Đã checkpoint 2 lần liên tiếp (30 giây) trong Writing',
      });
      setActiveTab('exam');
    } else if (type === 'grader_timeout') {
      setSimulatedError(true);
      setTestState({
        ...DEFAULT_STATE,
        current_section: 'speaking',
        completed_sections: ['listening', 'reading', 'writing'],
        pending_grading: true,
        last_checkpoint: 'Node chấm Writing gặp sự cố timeout: Bài đã vào hàng đợi "chờ chấm", thí sinh tiếp tục làm Speaking bình thường.',
      });
      setActiveTab('exam');
    } else if (type === 'view_answers_blocked') {
      setProctorNotice(
        'Từ chối theo quy chế thi: Thí sinh đang làm phần Reading, không thể mở lại hoặc xem đáp án của phần Listening đã nộp.'
      );
      setActiveTab('exam');
    }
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
                Phiên Thi Thử Dài
              </h1>
            </div>
            <p className="text-xs sm:text-sm text-[#8B6275]">
              Phòng thi thử trọn gói 4 kỹ năng Listening, Reading, Writing, Speaking với đồng hồ bấm giờ chuẩn kỳ thi quốc tế, tự động lưu bài liên tục.
            </p>
          </div>
        </div>
      </div>

      {/* Proctor Notice Banner if triggered */}
      {proctorNotice && (
        <div className="p-4 rounded-2xl bg-rose-50 border border-rose-300 text-rose-900 text-xs font-bold flex items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <ShieldAlert className="w-5 h-5 text-rose-600 shrink-0" />
            <span>{proctorNotice}</span>
          </div>
          <button
            onClick={() => setProctorNotice(null)}
            className="px-2.5 py-1 rounded-lg bg-rose-200 text-rose-900 text-[11px] hover:bg-rose-300"
          >
            Đã hiểu
          </button>
        </div>
      )}

      {/* Exam Timeline Steps */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        {(['listening', 'reading', 'writing', 'speaking'] as LongTestSection[]).map((sec, idx) => {
          const isDone = testState.completed_sections.includes(sec);
          const isCurrent = testState.current_section === sec;
          return (
            <div
              key={sec}
              className={`p-4 rounded-2xl border transition-all ${
                isCurrent
                  ? 'bg-white border-[#FF6FA5] ring-2 ring-[#FFCCE1] shadow-sm'
                  : isDone
                  ? 'bg-[#E6F9F0] border-emerald-200 text-emerald-900'
                  : 'bg-[#FFF9FC] border-[#FFE0EC] text-[#8B6275] opacity-60'
              }`}
            >
              <div className="flex items-center justify-between text-xs font-bold uppercase mb-1">
                <span>{idx + 1}. {sec}</span>
                {isDone ? (
                  <CheckCircle2 className="w-4 h-4 text-emerald-600" />
                ) : isCurrent ? (
                  <span className="w-2 h-2 rounded-full bg-[#E04A86] animate-ping" />
                ) : (
                  <Lock className="w-3.5 h-3.5" />
                )}
              </div>
              <div className="text-lg font-extrabold font-mono text-[#5B2B3F]">
                {formatTimer(testState.time_remaining_seconds[sec])}
              </div>
              <div className="text-[10px] text-[#8B6275] mt-0.5">
                {isDone ? 'Đã nộp bài (Khóa)' : isCurrent ? (testState.is_paused ? 'Đang tạm dừng' : 'Đang tính giờ') : 'Chưa mở'}
              </div>
            </div>
          );
        })}
      </div>

      {activeTab === 'exam' && (
        <div className="bg-white border border-[#FFE0EC] rounded-3xl p-6 sm:p-8 shadow-sm space-y-6">
          {/* Section Toolbar */}
          <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 border-b border-[#FFE0EC] pb-4">
            <div className="flex items-center gap-3">
              <span className="px-3 py-1 rounded-full text-xs font-extrabold uppercase bg-[#FFF0F6] text-[#E04A86] border border-[#FFCCD9]">
                Phần đang làm: {testState.current_section.toUpperCase()}
              </span>
              <span className="text-xs font-mono text-[#8B6275]">
                {testState.last_checkpoint}
              </span>
            </div>

            <div className="flex items-center gap-2">
              <button
                onClick={handleTogglePause}
                className={`px-4 py-2 rounded-xl text-xs font-extrabold flex items-center gap-1.5 transition-all ${
                  testState.is_paused
                    ? 'bg-emerald-600 hover:bg-emerald-700 text-white shadow-xs'
                    : 'bg-[#FFF0F5] hover:bg-[#FFE0EC] text-[#E04A86] border border-[#FFB8D2]'
                }`}
              >
                {testState.is_paused ? <Play className="w-3.5 h-3.5" /> : <Pause className="w-3.5 h-3.5" />}
                {testState.is_paused ? 'Tiếp tục làm bài (Resume)' : 'Tạm dừng phiên (Pause)'}
              </button>

              <button
                onClick={() => setConfirmModalSection(testState.current_section)}
                disabled={testState.is_paused || testState.completed_sections.includes(testState.current_section)}
                className="px-5 py-2 rounded-xl bg-[#E04A86] hover:bg-[#C93874] disabled:opacity-40 text-white text-xs font-extrabold shadow-xs transition-all active:scale-95 flex items-center gap-1.5"
              >
                <FileCheck className="w-3.5 h-3.5" /> Nộp phần này
              </button>
            </div>
          </div>

          {/* Pending grading recovery notice */}
          {testState.pending_grading && (
            <div className="p-4 rounded-2xl bg-amber-50 border border-amber-200 text-xs text-amber-900 font-semibold flex items-center justify-between gap-3">
              <div className="flex items-center gap-2">
                <AlertTriangle className="w-5 h-5 text-amber-600 shrink-0" />
                <span>
                  Node chấm Writing gặp sự cố timeout: Bài làm đã được lưu an toàn vào hàng đợi <strong>"chờ chấm"</strong>. Bạn vẫn tiếp tục làm các phần tiếp theo bình thường.
                </span>
              </div>
              <button
                onClick={() => {
                  setTestState((prev) => ({ ...prev, pending_grading: false }));
                  setSimulatedError(false);
                }}
                className="px-3 py-1.5 rounded-xl bg-amber-200 hover:bg-amber-300 text-amber-900 text-xs font-bold"
              >
                Mô phỏng phục hồi
              </button>
            </div>
          )}

          {/* Content Area according to current section */}
          {testState.current_section === 'listening' && (
            <div className="space-y-4">
              <h3 className="text-base font-extrabold text-[#5B2B3F]">Listening Section 1: Notes Completion</h3>
              <p className="text-xs text-[#8B6275]">
                Điền một từ hoặc số vào chỗ trống (Lưu ý: Tự động ghi checkpoint sau mỗi câu trả lời):
              </p>

              <div className="p-5 rounded-2xl bg-[#FFF9FC] border border-[#FFE6F0] space-y-4 text-xs">
                <div className="space-y-1">
                  <label className="font-bold text-[#5B2B3F]">1. Meeting location near the:</label>
                  <input
                    type="text"
                    value={testState.answers['listening_q1'] || ''}
                    onChange={(e) => handleAnswerChange('listening_q1', e.target.value)}
                    placeholder="e.g. Central Station"
                    className="w-full sm:w-80 p-2.5 rounded-xl border border-[#FFE0EC] text-xs font-mono"
                  />
                </div>

                <div className="space-y-1">
                  <label className="font-bold text-[#5B2B3F]">2. Estimated registration fee:</label>
                  <input
                    type="text"
                    value={testState.answers['listening_q2'] || ''}
                    onChange={(e) => handleAnswerChange('listening_q2', e.target.value)}
                    placeholder="e.g. 350 dollars"
                    className="w-full sm:w-80 p-2.5 rounded-xl border border-[#FFE0EC] text-xs font-mono"
                  />
                </div>
              </div>
            </div>
          )}

          {testState.current_section === 'reading' && (
            <div className="space-y-4">
              <h3 className="text-base font-extrabold text-[#5B2B3F]">Reading Section 2: Academic Passage</h3>
              <p className="text-xs text-[#8B6275]">
                Đọc đoạn văn và chọn True/False/Not Given (Bảo lưu nguyên vẹn thời gian còn lại khi resume):
              </p>

              <div className="p-4 rounded-2xl bg-[#FFF9FC] border border-[#FFE6F0] text-xs leading-relaxed text-[#5B2B3F]">
                "Recent archaeological telemetry suggests that agricultural cultivation in the Indus valley was significantly more decentralized than previously hypothesized by 20th-century historians..."
              </div>

              <div className="space-y-2 text-xs">
                <label className="font-bold text-[#5B2B3F]">14. Historical consensus regarding agricultural centralization has been revised:</label>
                <div className="flex gap-2">
                  {['True', 'False', 'Not Given'].map((val) => (
                    <button
                      key={val}
                      onClick={() => handleAnswerChange('reading_q14', val)}
                      className={`px-4 py-2 rounded-xl border text-xs font-bold transition-all ${
                        testState.answers['reading_q14'] === val
                          ? 'bg-[#FFEBF3] border-[#FF6FA5] text-[#5B2B3F]'
                          : 'bg-white border-[#FFE0EC] text-[#8B6275]'
                      }`}
                    >
                      {val}
                    </button>
                  ))}
                </div>
              </div>
            </div>
          )}

          {testState.current_section === 'writing' && (
            <div className="space-y-4">
              <div className="flex items-center justify-between">
                <h3 className="text-base font-extrabold text-[#5B2B3F]">Writing Task 2 (Checkpoint tự động 30s)</h3>
                <span className="text-xs font-mono text-[#E04A86] font-extrabold">
                  {testState.writing_draft.trim().split(/\s+/).filter(Boolean).length} từ
                </span>
              </div>

              <textarea
                value={testState.writing_draft}
                onChange={(e) => {
                  setTestState((prev) => ({
                    ...prev,
                    writing_draft: e.target.value,
                    last_checkpoint: `Checkpoint bản nháp Writing lúc ${new Date().toLocaleTimeString('vi-VN')}`,
                  }));
                }}
                rows={10}
                placeholder="Bắt đầu viết bài luận Task 2 của bạn..."
                className="w-full p-4 rounded-2xl border border-[#FFE0EC] bg-[#FFFDFE] text-xs leading-relaxed text-[#5B2B3F] focus:outline-none focus:border-[#FF6FA5]"
              />
            </div>
          )}

          {testState.current_section === 'speaking' && (
            <div className="p-6 rounded-2xl bg-[#FFF9FC] border border-[#FFE6F0] text-center space-y-4">
              <h3 className="text-lg font-extrabold text-[#5B2B3F]">Phần Cuối Cùng: Speaking Mock Test</h3>
              <p className="text-xs text-[#8B6275] max-w-md mx-auto">
                Đây là luồng thi thử minh họa; hệ thống không tự chấm điểm hoặc tính Overall Band.
              </p>
              <button
                onClick={() => setConfirmModalSection('speaking')}
                className="px-6 py-2.5 rounded-xl bg-[#E04A86] text-white font-extrabold text-xs shadow-xs"
              >
                Hoàn tất toàn bộ bài thi thử
              </button>
            </div>
          )}
        </div>
      )}

      {/* Confirmation Modal before Irreversible Submit */}
      {confirmModalSection && (
        <div className="fixed inset-0 z-50 bg-black/40 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white border border-[#FFE0EC] rounded-3xl p-6 sm:p-8 max-w-md w-full shadow-xl space-y-5 animate-scaleIn">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-2xl bg-rose-100 text-rose-600 flex items-center justify-center">
                <AlertTriangle className="w-5 h-5" />
              </div>
              <div>
                <h3 className="font-extrabold text-base text-[#5B2B3F]">Xác Nhận Nộp Phần Thi?</h3>
                <p className="text-xs text-[#8B6275]">Hành động này KHÔNG THỂ HOÀN TÁC</p>
              </div>
            </div>

            <p className="text-xs text-[#5B2B3F] leading-relaxed">
              Bạn đang yêu cầu nộp phần <strong>{confirmModalSection.toUpperCase()}</strong>. Theo quy chế thi thử, phần đã nộp sẽ bị khóa vĩnh viễn và không thể mở lại hoặc sửa đáp án.
            </p>

            <div className="flex items-center justify-end gap-2 pt-2 border-t border-[#FFE0EC]">
              <button
                onClick={() => setConfirmModalSection(null)}
                className="px-4 py-2 rounded-xl border border-[#FFE0EC] text-xs font-bold text-[#8B6275] hover:bg-[#FFF9FC]"
              >
                Hủy bỏ
              </button>
              <button
                onClick={handleConfirmSubmit}
                className="px-5 py-2 rounded-xl bg-[#E04A86] hover:bg-[#C93874] text-white text-xs font-extrabold shadow-xs"
              >
                Xác nhận nộp bài
              </button>
            </div>
          </div>
        </div>
      )}

    </div>
  );
};
