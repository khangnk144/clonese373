import React from 'react';
import { History, Download, Trash2, X } from 'lucide-react';
import type { SessionSummary } from '../types';
import { api } from '../services/api-client';
import { MODE_LABELS } from '../services/sessionDownloads';

interface HistoryModalProps {
  sessions: SessionSummary[];
  onClose: () => void;
  onOpen: (s: SessionSummary) => void;
  onDelete: (s: SessionSummary) => void;
}

const MODE_SHORT: Record<string, string> = {
  full: 'Full Test',
  part1: 'Part 1',
  part2: 'Part 2',
  part3: 'Part 3',
};

const formatDateTime = (epochSeconds: number): string =>
  new Date(epochSeconds * 1000).toLocaleString('vi-VN', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });

export const HistoryModal: React.FC<HistoryModalProps> = ({ sessions, onClose, onOpen, onDelete }) => (
  <div className="fixed inset-0 z-50 bg-black/40 flex items-center justify-center p-4">
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="speaking-history-title"
      className="rounded-2xl max-w-xl w-full p-5 sm:p-6 bg-white border border-[#F3E3E3] shadow-sm space-y-4 max-h-[85vh] flex flex-col"
    >
      <div className="flex items-center justify-between border-b border-[#F3E3E3] pb-3">
        <div className="flex items-center gap-2">
          <History className="w-5 h-5 text-[#75606F]" aria-hidden="true" />
          <h3 id="speaking-history-title" className="font-display font-semibold text-lg text-[#45303F]">
            Lịch sử luyện tập ({sessions.length})
          </h3>
        </div>
        <button
          onClick={onClose}
          aria-label="Đóng"
          className="p-1.5 rounded-xl text-[#75606F] hover:text-[#45303F] hover:bg-[#FFF5F8] transition-colors cursor-pointer"
        >
          <X className="w-5 h-5" />
        </button>
      </div>

      <div className="flex-1 overflow-y-auto space-y-3 pr-1">
        {sessions.length === 0 ? (
          <div className="text-center py-8 text-sm text-[#75606F]">Chưa có phiên luyện tập nào được lưu.</div>
        ) : (
          sessions.map((s) => (
            <div
              key={s.session_id}
              className="p-3.5 rounded-2xl bg-white border border-[#F3E3E3] flex items-center justify-between gap-3"
            >
              <div className="space-y-1 min-w-0">
                <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
                  <span className="text-sm font-semibold text-[#45303F] truncate max-w-[220px]">{s.topic}</span>
                  <span className="text-xs font-medium px-2 py-0.5 rounded-full bg-[#FFF5F8] text-[#75606F]">
                    {MODE_SHORT[s.mode] ?? MODE_LABELS[s.mode] ?? s.mode}
                  </span>
                  <span
                    className={`text-xs font-medium px-2 py-0.5 rounded-full ${
                      s.completed ? 'bg-emerald-50 text-emerald-700' : 'bg-amber-50 text-amber-800'
                    }`}
                  >
                    {s.completed ? 'Hoàn tất' : 'Chưa xong'}
                  </span>
                </div>
                <div className="text-xs text-[#75606F] tabular-nums">
                  {formatDateTime(s.updated_at)} · {s.answered}/{s.total} câu · Mã {s.code}
                </div>
              </div>

              <div className="flex items-center gap-1 flex-shrink-0">
                <button
                  onClick={() => onOpen(s)}
                  className="px-3 py-1.5 rounded-xl bg-white hover:bg-[#FFF5F8] border border-[#F3E3E3] text-[#45303F] text-sm font-medium transition-colors cursor-pointer"
                >
                  Mở
                </button>
                <a
                  href={api.exportUrl(s.session_id)}
                  download
                  className="p-1.5 rounded-xl text-[#75606F] hover:text-[#45303F] hover:bg-[#FFF5F8]"
                  title="Tải về .json"
                  aria-label="Tải về .json"
                >
                  <Download className="w-4 h-4" />
                </a>
                <button
                  onClick={() => onDelete(s)}
                  className="p-1.5 rounded-xl text-red-600 hover:bg-red-50 cursor-pointer"
                  title="Xóa"
                  aria-label="Xóa phiên"
                >
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  </div>
);
