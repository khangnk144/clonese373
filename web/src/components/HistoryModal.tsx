import React from 'react';
import { History, Download, Trash2, X } from 'lucide-react';
import type { SessionSummary } from '../types';
import { api } from '../services/api-client';

interface HistoryModalProps {
  sessions: SessionSummary[];
  onClose: () => void;
  onOpen: (s: SessionSummary) => void;
  onDelete: (s: SessionSummary) => void;
}

export const HistoryModal: React.FC<HistoryModalProps> = ({ sessions, onClose, onOpen, onDelete }) => (
  <div className="fixed inset-0 z-50 bg-black/40 backdrop-blur-xs flex items-center justify-center p-4">
    <div className="stationery-card rounded-3xl max-w-xl w-full p-6 bg-white border border-[#FFE0EC] shadow-xl space-y-4 max-h-[85vh] flex flex-col animate-scale-up">
      <div className="flex items-center justify-between border-b border-[#FFE0EC] pb-3">
        <div className="flex items-center gap-2">
          <History className="w-5 h-5 text-[#E04A86]" />
          <h3 className="font-bold text-base text-[#5B2B3F]">
            Lịch sử các phiên luyện tập ({sessions.length})
          </h3>
        </div>
        <button
          onClick={onClose}
          className="p-1 rounded-xl text-gray-400 hover:text-gray-600 hover:bg-[#FFF0F5] transition-colors"
        >
          <X className="w-5 h-5" />
        </button>
      </div>

      <div className="flex-1 overflow-y-auto space-y-3 pr-1">
        {sessions.length === 0 ? (
          <div className="text-center py-8 text-xs text-[#8B6275]">Chưa có phiên thi nào được lưu.</div>
        ) : (
          sessions.map((s) => (
            <div
              key={s.session_id}
              className="p-3.5 rounded-2xl bg-[#FFF9FC] border border-[#FFE6F0] hover:border-[#FFB8D2] transition-colors flex items-center justify-between gap-3"
            >
              <div className="space-y-1 min-w-0">
                <div className="flex items-center gap-2">
                  <span className="font-mono text-xs font-bold text-[#E04A86] bg-white px-2 py-0.5 rounded border border-[#FFCCD9]">
                    {s.code}
                  </span>
                  <span className="text-xs font-bold text-[#5B2B3F] truncate max-w-[200px]">{s.topic}</span>
                  <span className="text-[10px] font-semibold px-2 py-0.5 rounded-full bg-white text-[#8B6275]">
                    {s.mode.toUpperCase()}
                  </span>
                </div>
                <div className="flex items-center gap-3 text-[11px] text-[#8B6275]">
                  <span>{new Date(s.updated_at * 1000).toLocaleString('vi-VN')}</span>
                  <span>•</span>
                  <span>
                    {s.answered}/{s.total} câu
                  </span>
                  <span>• {s.completed ? 'Hoàn tất' : 'Đang dang dở'}</span>
                </div>
              </div>

              <div className="flex items-center gap-1.5 flex-shrink-0">
                <button
                  onClick={() => onOpen(s)}
                  className="px-3 py-1.5 rounded-xl bg-[#FF6FA5] hover:bg-[#E04A86] text-white text-xs font-bold transition-colors cursor-pointer"
                >
                  Mở
                </button>
                <a
                  href={api.exportUrl(s.session_id)}
                  download
                  className="p-1.5 rounded-xl text-[#8B6275] hover:text-[#5B2B3F] hover:bg-white"
                  title="Tải về .json"
                >
                  <Download className="w-4 h-4" />
                </a>
                <button
                  onClick={() => onDelete(s)}
                  className="p-1.5 rounded-xl text-red-500 hover:text-red-700 hover:bg-red-50"
                  title="Xóa"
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
