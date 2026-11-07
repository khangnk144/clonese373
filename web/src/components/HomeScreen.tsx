import React, { useState, useRef, useEffect, useCallback } from 'react';
import {
  Play,
  Download,
  Trash2,
  Upload,
  History,
  KeyRound,
  AlertCircle,
  CheckCircle2,
  BookOpen,
  Loader2,
} from 'lucide-react';
import type { BankItemView, HealthStatus, Mode, SessionSummary, SessionView } from '../types';
import { api, ApiError } from '../services/api-client';
import { MODE_LABELS } from '../services/sessionDownloads';
import { PippiMascot } from './PippiMascot';
import { ModeCards } from './ModeCards';
import { HistoryModal } from './HistoryModal';

interface HomeScreenProps {
  onOpenSession: (session: SessionView) => void;
  onDeleted: (sessionId: string) => void;
}

const errText = (e: unknown): string =>
  e instanceof ApiError ? e.detail : e instanceof Error ? e.message : 'Có lỗi không xác định.';

export const HomeScreen: React.FC<HomeScreenProps> = ({ onOpenSession, onDeleted }) => {
  const [bank, setBank] = useState<BankItemView[]>([]);
  const [sessions, setSessions] = useState<SessionSummary[]>([]);
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [selectedItemId, setSelectedItemId] = useState('');
  const [resumeCode, setResumeCode] = useState('');
  const [errorMessage, setErrorMessage] = useState('');
  const [successMessage, setSuccessMessage] = useState('');
  const [showHistory, setShowHistory] = useState(false);
  const [busy, setBusy] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const refreshSessions = useCallback(async () => {
    try {
      setSessions(await api.listSessions());
    } catch (e) {
      setErrorMessage(errText(e));
    }
  }, []);

  useEffect(() => {
    api.health().then(setHealth).catch((e) => setErrorMessage(errText(e)));
    api
      .listBank()
      .then((items) => {
        setBank(items);
        setSelectedItemId((cur) => cur || items[0]?.item_id || '');
      })
      .catch((e) => setErrorMessage(errText(e)));
    void refreshSessions();
  }, [refreshSessions]);

  const selectedItem = bank.find((b) => b.item_id === selectedItemId);
  const latestUnfinished = sessions.find((s) => !s.completed);

  const run = async (task: () => Promise<void>) => {
    setBusy(true);
    setErrorMessage('');
    setSuccessMessage('');
    try {
      await task();
    } catch (e) {
      setErrorMessage(errText(e));
    } finally {
      setBusy(false);
    }
  };

  const handleStart = (mode: Mode) =>
    run(async () => {
      if (!selectedItemId) throw new Error('Chưa chọn bộ đề.');
      onOpenSession(await api.createSession(selectedItemId, mode));
    });

  const handleOpen = (s: SessionSummary) =>
    run(async () => {
      setShowHistory(false);
      onOpenSession(await api.getSession(s.session_id));
    });

  const handleResumeByCode = (e: React.FormEvent) => {
    e.preventDefault();
    const code = resumeCode.trim();
    if (!code) {
      setErrorMessage('Vui lòng nhập mã phiên (ví dụ: SP-8F2A)');
      return;
    }
    void run(async () => onOpenSession(await api.getSession(code)));
  };

  const handleImport = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (fileInputRef.current) fileInputRef.current.value = '';
    if (!file) return;
    void run(async () => {
      const raw = await file.text();
      try {
        JSON.parse(raw);
      } catch {
        throw new Error('Tệp không phải JSON hợp lệ.');
      }
      onOpenSession(await api.importSession(raw));
    });
  };

  const handleDelete = (s: SessionSummary) => {
    if (!window.confirm(`Bạn có chắc muốn xoá phiên ${s.code}?`)) return;
    void run(async () => {
      await api.deleteSession(s.session_id);
      onDeleted(s.session_id);
      setSuccessMessage(`Đã xoá phiên ${s.code}.`);
      await refreshSessions();
    });
  };

  const warnings: string[] = [];
  if (health && !health.descriptors_installed)
    warnings.push('Chưa cài bộ band descriptors: máy chủ sẽ không tạo được phiên mới.');
  if (health && !health.model_configured)
    warnings.push('Chưa cấu hình model: agent không thể sinh câu hỏi Part 3 hoặc chấm bài.');

  return (
    <div className="max-w-6xl mx-auto px-4 sm:px-6 py-8 space-y-8 animate-fade-in">
      <input type="file" ref={fileInputRef} onChange={handleImport} accept=".json" className="hidden" />

      {/* Hero */}
      <section className="stationery-card rounded-3xl p-6 sm:p-8 relative overflow-hidden bg-gradient-to-r from-[#FFF5F9] via-[#FFEBF3] to-[#FFF0F5] border border-[#FFE0EC]">
        <div className="absolute -top-12 -right-12 w-48 h-48 rounded-full bg-[#FFD6E5]/40 blur-2xl pointer-events-none" />
        <div className="absolute -bottom-12 -left-12 w-48 h-48 rounded-full bg-[#FFE5B4]/30 blur-2xl pointer-events-none" />
        <div className="relative z-10 flex flex-col md:flex-row items-center justify-between gap-6">
          <div className="space-y-3 text-center md:text-left max-w-2xl">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-white/80 border border-[#FFCCD9] text-xs font-semibold text-[#E04A86] shadow-xs">
              <span>🌸</span>
              <span>IELTS Speaking Mock Test Interactive Simulator</span>
            </div>
            <h1 className="text-2xl sm:text-3xl lg:text-4xl font-extrabold text-[#5B2B3F] tracking-tight">
              Chào mừng bạn đến với <span className="text-[#E04A86]">CozySpeak</span>! 🎀
            </h1>
            <p className="text-sm sm:text-base text-[#8B6275] leading-relaxed">
              Giám khảo agent hỏi từng câu một, Part 3 được sinh từ chính câu trả lời của bạn, và bài được
              đánh giá theo band descriptors. Mỗi bước đều được máy chủ lưu lại.
            </p>
            <div className="flex flex-wrap items-center justify-center md:justify-start gap-4 pt-1 text-xs text-[#8B6275]">
              <span className="flex items-center gap-1.5 font-medium">
                <CheckCircle2 className="w-4 h-4 text-[#FF6FA5]" /> Hỏi đáp từng lượt
              </span>
              <span className="flex items-center gap-1.5 font-medium">
                <CheckCircle2 className="w-4 h-4 text-[#FF6FA5]" /> Nghe câu hỏi bằng TTS
              </span>
              <span className="flex items-center gap-1.5 font-medium">
                <CheckCircle2 className="w-4 h-4 text-[#FF6FA5]" /> Lưu phiên trên máy chủ & xuất file
              </span>
            </div>
          </div>
          <div className="flex-shrink-0 flex flex-col items-center">
            <div className="relative">
              <PippiMascot mood="waving" size={145} />
              <div
                className="absolute -top-2 -right-6 bg-white/95 border border-[#FFE0EC] rounded-2xl px-3 py-1.5 shadow-sm text-[11px] font-bold text-[#E04A86] whitespace-nowrap animate-bounce"
                style={{ animationDuration: '3s' }}
              >
                Hi, I'm Pippi! 🌸
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Alerts */}
      {warnings.map((w) => (
        <div key={w} className="p-4 bg-[#FFFDF7] border border-[#FFE499] rounded-2xl text-xs text-[#A66300] flex items-center gap-2.5">
          <AlertCircle className="w-4 h-4 text-amber-600 flex-shrink-0" />
          <span>{w}</span>
        </div>
      ))}
      {errorMessage && (
        <div className="p-4 bg-[#FFF0F2] border border-[#FFB8C6] rounded-2xl text-xs text-red-800 flex items-center gap-2.5 animate-shake">
          <AlertCircle className="w-4 h-4 text-red-600 flex-shrink-0" />
          <span>{errorMessage}</span>
        </div>
      )}
      {successMessage && (
        <div className="p-4 bg-[#F2FBF5] border border-[#B3E8C3] rounded-2xl text-xs text-emerald-800 flex items-center gap-2.5">
          <CheckCircle2 className="w-4 h-4 text-emerald-600 flex-shrink-0" />
          <span>{successMessage}</span>
        </div>
      )}

      {/* Session recovery */}
      <section className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-base sm:text-lg font-bold text-[#5B2B3F] flex items-center gap-2">
            <span>💾</span>
            <span>Quản lý & Khôi phục phiên làm bài</span>
          </h2>
          <span className="text-xs text-[#8B6275] flex items-center gap-1.5">
            {busy && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
            Lưu trên máy chủ agent
          </span>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
          {latestUnfinished ? (
            <div className="lg:col-span-2 stationery-card rounded-2xl p-5 border-2 border-[#FFCCD9] bg-white relative overflow-hidden flex flex-col justify-between shadow-sm">
              <div className="space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="px-2.5 py-1 rounded-xl bg-[#FFEBF3] text-[#E04A86] font-mono text-xs font-bold border border-[#FFCCD9]">
                      {latestUnfinished.code}
                    </span>
                    <span className="text-xs font-bold text-[#5B2B3F]">
                      {MODE_LABELS[latestUnfinished.mode] ?? latestUnfinished.mode}
                    </span>
                  </div>
                  <span className="text-[11px] font-semibold text-emerald-700 bg-emerald-50 px-2.5 py-0.5 rounded-full border border-emerald-200">
                    Đang dang dở · {latestUnfinished.part}
                  </span>
                </div>
                <div className="text-xs text-[#5B2B3F] space-y-1">
                  <p className="font-semibold text-sm">Chủ đề: {latestUnfinished.topic}</p>
                  <div className="flex flex-wrap gap-4 text-[#8B6275] pt-1">
                    <span>
                      Tiến độ:{' '}
                      <strong className="text-[#5B2B3F]">
                        {latestUnfinished.answered}/{latestUnfinished.total} câu
                      </strong>
                    </span>
                    <span>
                      Lưu lúc:{' '}
                      <strong className="text-[#5B2B3F]">
                        {new Date(latestUnfinished.updated_at * 1000).toLocaleString('vi-VN')}
                      </strong>
                    </span>
                  </div>
                </div>
              </div>
              <div className="flex flex-wrap items-center justify-between gap-2 pt-4 mt-3 border-t border-[#FFE0EC]">
                <button
                  onClick={() => handleOpen(latestUnfinished)}
                  disabled={busy}
                  className="px-5 py-2.5 rounded-xl bg-[#FF6FA5] hover:bg-[#E04A86] disabled:opacity-50 text-white text-xs font-bold flex items-center gap-2 transition-all shadow-sm active:scale-95 cursor-pointer"
                >
                  <Play className="w-3.5 h-3.5 fill-current" />
                  <span>Tiếp tục làm bài</span>
                </button>
                <div className="flex items-center gap-2">
                  <a
                    href={api.exportUrl(latestUnfinished.session_id)}
                    download
                    className="px-3 py-2 rounded-xl bg-[#FFF5F9] hover:bg-[#FFE0EC] border border-[#FFCCD9] text-xs font-semibold text-[#5B2B3F] flex items-center gap-1.5 transition-colors"
                    title="Tải tệp .json để sao lưu"
                  >
                    <Download className="w-3.5 h-3.5 text-[#FF6FA5]" />
                    <span>Tải về (.json)</span>
                  </a>
                  <button
                    onClick={() => handleDelete(latestUnfinished)}
                    disabled={busy}
                    className="px-3 py-2 rounded-xl hover:bg-red-50 border border-transparent hover:border-red-200 text-xs font-semibold text-red-600 flex items-center gap-1.5 transition-colors"
                    title="Xóa phiên này"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                    <span>Xóa</span>
                  </button>
                </div>
              </div>
            </div>
          ) : (
            <div className="lg:col-span-2 stationery-card rounded-2xl bg-white border border-[#FFE0EC] flex items-center justify-center text-center p-6 text-xs text-[#8B6275]">
              <div className="space-y-1">
                <span className="text-2xl">🌱</span>
                <p className="font-semibold text-[#5B2B3F]">Chưa có bài thi dang dở</p>
                <p>Hãy chọn một trong 4 chế độ bên dưới để bắt đầu phòng thi IELTS!</p>
              </div>
            </div>
          )}

          <div className="stationery-card rounded-2xl p-5 bg-white border border-[#FFE0EC] space-y-4 flex flex-col justify-between shadow-sm">
            <div className="space-y-3">
              <h3 className="text-xs font-bold uppercase tracking-wider text-[#8B6275] flex items-center gap-1.5">
                <KeyRound className="w-4 h-4 text-[#FF6FA5]" />
                <span>Khôi phục bằng mã phiên</span>
              </h3>
              <form onSubmit={handleResumeByCode} className="flex gap-2">
                <input
                  type="text"
                  value={resumeCode}
                  onChange={(e) => setResumeCode(e.target.value)}
                  placeholder="Mã phiên (SP-XXXX)"
                  className="w-full px-3 py-2 rounded-xl bg-[#FFF9FC] border border-[#FFCCD9] text-xs font-mono font-bold text-[#5B2B3F] focus:outline-none focus:ring-2 focus:ring-[#FF6FA5] uppercase placeholder:font-sans placeholder:font-normal placeholder:text-gray-400"
                />
                <button
                  type="submit"
                  disabled={busy}
                  className="px-3.5 py-2 rounded-xl bg-[#FF6FA5] hover:bg-[#E04A86] disabled:opacity-50 text-white text-xs font-bold flex-shrink-0 transition-colors cursor-pointer"
                >
                  Mở phiên
                </button>
              </form>
            </div>
            <div className="pt-3 border-t border-[#FFE0EC] flex items-center justify-between gap-2">
              <button
                onClick={() => fileInputRef.current?.click()}
                disabled={busy}
                className="w-1/2 py-2 px-2.5 rounded-xl bg-[#FFF5F9] hover:bg-[#FFE0EC] border border-[#FFCCD9] text-[11px] font-semibold text-[#5B2B3F] flex items-center justify-center gap-1.5 transition-colors cursor-pointer"
              >
                <Upload className="w-3.5 h-3.5 text-[#FF6FA5]" />
                <span>Nhập từ .json</span>
              </button>
              <button
                onClick={() => setShowHistory(true)}
                className="w-1/2 py-2 px-2.5 rounded-xl bg-[#FFF5F9] hover:bg-[#FFE0EC] border border-[#FFCCD9] text-[11px] font-semibold text-[#5B2B3F] flex items-center justify-center gap-1.5 transition-colors cursor-pointer"
              >
                <History className="w-3.5 h-3.5 text-[#E04A86]" />
                <span>Lịch sử ({sessions.length})</span>
              </button>
            </div>
          </div>
        </div>
      </section>

      {/* Bank selection */}
      <section className="stationery-card rounded-2xl p-4 bg-white border border-[#FFE0EC] space-y-3">
        <div className="flex flex-col sm:flex-row items-center justify-between gap-4">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-[#FFEBF3] flex items-center justify-center text-[#E04A86]">
              <BookOpen className="w-4 h-4" />
            </div>
            <div>
              <h3 className="text-xs font-bold uppercase tracking-wider text-[#5B2B3F]">Bộ đề luyện tập</h3>
              <p className="text-[11px] text-[#8B6275]">Chọn chủ đề từ ngân hàng đề của máy chủ ({bank.length} bộ)</p>
            </div>
          </div>
          <select
            value={selectedItemId}
            onChange={(e) => setSelectedItemId(e.target.value)}
            disabled={bank.length === 0}
            className="w-full sm:w-auto min-w-[280px] px-3.5 py-2 rounded-xl bg-[#FFF9FC] border border-[#FFCCD9] text-xs font-semibold text-[#5B2B3F] focus:outline-none focus:ring-2 focus:ring-[#FF6FA5] cursor-pointer"
          >
            {bank.map((b) => (
              <option key={b.item_id} value={b.item_id}>
                {b.topic}
              </option>
            ))}
          </select>
        </div>
        {selectedItem?.verification === 'pending_human_review' && (
          <p className="text-[11px] text-[#A66300] bg-[#FFFDF7] border border-[#FFE499] rounded-xl px-3 py-2">
            Bộ đề nháp do AI biên soạn, đang chờ nhóm rà soát
          </p>
        )}
      </section>

      {/* Modes */}
      <section className="space-y-4">
        <div>
          <h2 className="text-base sm:text-lg font-bold text-[#5B2B3F] flex items-center gap-2">
            <span>🎯</span>
            <span>Chọn 1 trong 4 Chế độ luyện tập</span>
          </h2>
          <p className="text-xs text-[#8B6275]">Tùy chỉnh nhịp độ luyện tập linh hoạt theo quỹ thời gian của bạn</p>
        </div>
        <ModeCards disabled={busy || !selectedItemId} onStart={handleStart} />
      </section>

      {showHistory && (
        <HistoryModal
          sessions={sessions}
          onClose={() => setShowHistory(false)}
          onOpen={handleOpen}
          onDelete={handleDelete}
        />
      )}
    </div>
  );
};
