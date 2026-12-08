import React, { useState, useRef, useEffect, useCallback } from 'react';
import {
  Play,
  Sprout,
  Save,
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
import { useAuth } from './auth/AuthGate';
import { MODE_LABELS } from '../services/sessionDownloads';
import { ModeCards } from './ModeCards';
import { HistoryModal } from './HistoryModal';

interface HomeScreenProps {
  onOpenSession: (session: SessionView) => void;
  onDeleted: (sessionId: string) => void;
}

const errText = (e: unknown): string =>
  e instanceof ApiError ? e.detail : e instanceof Error ? e.message : 'Có lỗi không xác định.';

const formatDateTime = (epochSeconds: number): string =>
  new Date(epochSeconds * 1000).toLocaleString('vi-VN', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });

const PART_LABELS: Record<string, string> = {
  part1: 'Part 1',
  part2_prepare: 'Part 2 · chuẩn bị',
  part2: 'Part 2',
  part3: 'Part 3',
  assessment: 'đang chấm',
};

export const HomeScreen: React.FC<HomeScreenProps> = ({ onOpenSession, onDeleted }) => {
  const { isAuthenticated, promptLogin } = useAuth();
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
    if (isAuthenticated) {
      void refreshSessions();
    } else {
      setSessions([]);
    }
  }, [isAuthenticated, refreshSessions]);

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

  const handleStart = (mode: Mode) => {
    if (!isAuthenticated) {
      promptLogin('Vui lòng đăng nhập hoặc đăng ký tài khoản để bắt đầu luyện Speaking.');
      return;
    }
    void run(async () => {
      if (!selectedItemId) throw new Error('Chưa chọn bộ đề.');
      onOpenSession(await api.createSession(selectedItemId, mode));
    });
  };

  const handleOpen = (s: SessionSummary) =>
    run(async () => {
      setShowHistory(false);
      onOpenSession(await api.getSession(s.session_id));
    });

  const handleResumeByCode = (e: React.FormEvent) => {
    e.preventDefault();
    if (!isAuthenticated) {
      promptLogin('Vui lòng đăng nhập hoặc đăng ký tài khoản để mở lại phiên Speaking.');
      return;
    }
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
    if (!isAuthenticated) {
      promptLogin('Vui lòng đăng nhập hoặc đăng ký tài khoản để nhập phiên Speaking.');
      return;
    }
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
    warnings.push('Máy chủ chưa có bộ band descriptors nên chưa tạo được bài luyện mới. Hãy báo nhóm phụ trách.');
  if (health && !health.model_configured)
    warnings.push('Máy chủ chưa kết nối mô hình AI nên chưa tạo được câu hỏi Part 3 và chưa chấm được bài.');

  return (
    <div className="max-w-5xl mx-auto px-4 sm:px-6 py-8 space-y-8 animate-fade-in">
      <input type="file" ref={fileInputRef} onChange={handleImport} accept=".json" className="hidden" />

      {/* Alerts */}
      {warnings.map((w) => (
        <div key={w} className="p-4 bg-[#FFFDF7] border border-[#FFE499] rounded-2xl text-sm text-[#A66300] flex items-center gap-2.5">
          <AlertCircle className="w-4 h-4 text-amber-600 shrink-0" />
          <span>{w}</span>
        </div>
      ))}
      {errorMessage && (
        <div className="p-4 bg-[#FFF0F2] border border-[#FFB8C6] rounded-2xl text-sm text-red-800 flex items-center gap-2.5">
          <AlertCircle className="w-4 h-4 text-red-600 shrink-0" />
          <span>{errorMessage}</span>
        </div>
      )}
      {successMessage && (
        <div className="p-4 bg-[#F2FBF5] border border-[#B3E8C3] rounded-2xl text-sm text-emerald-800 flex items-center gap-2.5">
          <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
          <span>{successMessage}</span>
        </div>
      )}

      {/* Session recovery */}
      <section className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="font-display text-xl font-semibold text-[#45303F]">Phiên luyện tập của bạn</h2>
          <span className="text-xs text-[#75606F] flex items-center gap-1.5">
            {busy ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Save className="w-3.5 h-3.5" />}
            Tự lưu trên máy chủ
          </span>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
          {latestUnfinished ? (
            <div className="lg:col-span-2 rounded-2xl p-5 border border-[#F3E3E3] bg-white flex flex-col justify-between">
              <div className="space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="px-2.5 py-1 rounded-full bg-[#FFF5F8] text-[#C73C78] text-xs font-semibold tabular-nums">
                      {latestUnfinished.code}
                    </span>
                    <span className="text-sm font-semibold text-[#45303F]">
                      {MODE_LABELS[latestUnfinished.mode] ?? latestUnfinished.mode}
                    </span>
                  </div>
                  <span className="text-xs font-medium text-amber-800 bg-amber-50 px-2.5 py-0.5 rounded-full">
                    Chưa xong · {PART_LABELS[latestUnfinished.part] ?? latestUnfinished.part}
                  </span>
                </div>
                <div className="text-sm text-[#45303F] space-y-1">
                  <p className="font-semibold">Chủ đề: {latestUnfinished.topic}</p>
                  <div className="flex flex-wrap gap-x-4 gap-y-1 text-[#75606F] pt-1">
                    <span>
                      Tiến độ:{' '}
                      <strong className="font-semibold tabular-nums text-[#45303F]">
                        {latestUnfinished.answered}/{latestUnfinished.total} câu
                      </strong>
                    </span>
                    <span>
                      Lưu lúc:{' '}
                      <strong className="font-semibold tabular-nums text-[#45303F]">
                        {formatDateTime(latestUnfinished.updated_at)}
                      </strong>
                    </span>
                  </div>
                </div>
              </div>
              <div className="flex flex-wrap items-center justify-between gap-2 pt-4 mt-3 border-t border-[#F3E3E3]">
                <button
                  onClick={() => handleOpen(latestUnfinished)}
                  disabled={busy}
                  className="px-5 py-2.5 rounded-xl bg-[#C73C78] hover:bg-[#A8305F] disabled:opacity-50 text-white text-sm font-semibold flex items-center gap-2 transition-colors cursor-pointer"
                >
                  <Play className="w-4 h-4" />
                  <span>Tiếp tục làm bài</span>
                </button>
                <div className="flex items-center gap-2">
                  <a
                    href={api.exportUrl(latestUnfinished.session_id)}
                    download
                    className="px-3 py-2 rounded-xl bg-white hover:bg-[#FFF5F8] border border-[#F3E3E3] text-sm font-medium text-[#45303F] flex items-center gap-1.5 transition-colors"
                    title="Tải tệp .json để sao lưu"
                  >
                    <Download className="w-4 h-4 text-[#75606F]" />
                    <span>Tải về (.json)</span>
                  </a>
                  <button
                    onClick={() => handleDelete(latestUnfinished)}
                    disabled={busy}
                    className="px-3 py-2 rounded-xl hover:bg-red-50 text-sm font-medium text-red-600 flex items-center gap-1.5 transition-colors"
                    title="Xóa phiên này"
                  >
                    <Trash2 className="w-4 h-4" />
                    <span>Xóa</span>
                  </button>
                </div>
              </div>
            </div>
          ) : (
            <div className="lg:col-span-2 rounded-2xl bg-white border border-[#F3E3E3] flex items-center justify-center text-center p-6 text-sm text-[#75606F]">
              <div className="space-y-1 flex flex-col items-center">
                <Sprout className="w-6 h-6 text-[#C73C78]" aria-hidden="true" />
                <p className="font-semibold text-[#45303F]">Chưa có bài luyện nào đang làm dở</p>
                <p>Chọn bộ đề và một chế độ bên dưới để bắt đầu.</p>
              </div>
            </div>
          )}

          <div className="rounded-2xl p-5 bg-white border border-[#F3E3E3] space-y-4 flex flex-col justify-between">
            <div className="space-y-3">
              <h3 className="text-sm font-semibold text-[#45303F] flex items-center gap-1.5">
                <KeyRound className="w-4 h-4 text-[#75606F]" />
                <span>Khôi phục bằng mã phiên</span>
              </h3>
              <form onSubmit={handleResumeByCode} className="flex gap-2">
                <input
                  type="text"
                  value={resumeCode}
                  onChange={(e) => setResumeCode(e.target.value)}
                  placeholder="Mã phiên (SP-XXXX)"
                  className="w-full px-3 py-2 rounded-xl bg-white border border-[#F3E3E3] text-sm font-semibold tabular-nums text-[#45303F] focus:outline-none focus:ring-2 focus:ring-[#C73C78] uppercase placeholder:normal-case placeholder:font-normal placeholder:text-[#75606F]/70"
                />
                <button
                  type="submit"
                  disabled={busy}
                  className="px-3.5 py-2 rounded-xl bg-[#C73C78] hover:bg-[#A8305F] disabled:opacity-50 text-white text-sm font-semibold shrink-0 transition-colors cursor-pointer"
                >
                  Mở phiên
                </button>
              </form>
            </div>
            <div className="pt-3 border-t border-[#F3E3E3] flex items-center justify-between gap-2">
              <button
                onClick={() => fileInputRef.current?.click()}
                disabled={busy}
                className="flex-1 py-2 px-2.5 rounded-xl bg-white hover:bg-[#FFF5F8] border border-[#F3E3E3] text-sm font-medium text-[#45303F] flex items-center justify-center gap-1.5 transition-colors cursor-pointer"
              >
                <Upload className="w-4 h-4 text-[#75606F]" />
                <span className="whitespace-nowrap">Nhập .json</span>
              </button>
              <button
                onClick={() => setShowHistory(true)}
                className="flex-1 py-2 px-2.5 rounded-xl bg-white hover:bg-[#FFF5F8] border border-[#F3E3E3] text-sm font-medium text-[#45303F] flex items-center justify-center gap-1.5 transition-colors cursor-pointer"
              >
                <History className="w-4 h-4 text-[#75606F]" />
                <span>Lịch sử ({sessions.length})</span>
              </button>
            </div>
          </div>
        </div>
      </section>

      {/* Bank selection */}
      <section className="rounded-2xl p-4 bg-white border border-[#F3E3E3] space-y-3">
        <div className="flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-4">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-full bg-[#FFF5F8] flex items-center justify-center text-[#C73C78]">
              <BookOpen className="w-4 h-4" aria-hidden="true" />
            </div>
            <div>
              <h3 className="text-sm font-semibold text-[#45303F]">Bộ đề luyện tập</h3>
              <p className="text-xs text-[#75606F]">Chọn một chủ đề ({bank.length} bộ đề)</p>
            </div>
          </div>
          <select
            value={selectedItemId}
            onChange={(e) => setSelectedItemId(e.target.value)}
            disabled={bank.length === 0}
            className="w-full sm:w-auto min-w-70 px-3.5 py-2 rounded-xl bg-white border border-[#F3E3E3] text-sm font-medium text-[#45303F] focus:outline-none focus:ring-2 focus:ring-[#C73C78] cursor-pointer"
          >
            {bank.map((b) => (
              <option key={b.item_id} value={b.item_id}>
                {b.topic}
              </option>
            ))}
          </select>
        </div>
        {selectedItem?.verification === 'pending_human_review' && (
          <p className="text-xs text-[#A66300] bg-[#FFFDF7] border border-[#FFE499] rounded-xl px-3 py-2">
            Bộ đề nháp do AI biên soạn, đang chờ nhóm rà soát
          </p>
        )}
      </section>

      {/* Modes */}
      <section className="space-y-4">
        <div>
          <h2 className="font-display text-xl font-semibold text-[#45303F]">Chọn chế độ luyện tập</h2>
          <p className="text-sm text-[#75606F]">Làm cả bài hoặc luyện riêng từng phần.</p>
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
