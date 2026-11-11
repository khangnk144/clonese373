import React, { useMemo } from 'react';
import type { WritingItemView, WritingTaskType } from '../../types/usecases';
import { TASK_TYPE_NAMES, questionTypeName, verificationLabel } from '../../services/writingLabels';

export interface PickerFilters {
  task: WritingTaskType;
  question: string; // '' = tất cả
}

interface Props {
  items: WritingItemView[];
  filters: PickerFilters;
  onFilters: (f: PickerFilters) => void;
  selectedId: string | null;
  onSelect: (id: string) => void;
  disabled: boolean;
}

const selectClass =
  'px-3 py-1.5 rounded-xl border border-[#FFE0EC] bg-[#FFFDFE] text-xs text-[#5B2B3F] focus:outline-none focus:border-[#FF6FA5]';

export const WritingItemPicker: React.FC<Props> = ({ items, filters, onFilters, selectedId, onSelect, disabled }) => {
  const byTask = useMemo(() => items.filter((i) => i.task_type === filters.task), [items, filters.task]);
  const questionTypes = useMemo(() => Array.from(new Set(byTask.map((i) => i.question_type))), [byTask]);
  const visible = byTask.filter((i) => !filters.question || i.question_type === filters.question);

  return (
    <div className="bg-white border border-[#FFE0EC] rounded-3xl p-4 shadow-sm space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-xs font-bold text-[#8B6275] uppercase tracking-wide">Chọn đề:</span>
        <select
          aria-label="Loại bài"
          disabled={disabled}
          value={filters.task}
          onChange={(e) => onFilters({ task: e.target.value as WritingTaskType, question: '' })}
          className={selectClass}
        >
          {(['task1', 'task2'] as const).map((t) => (
            <option key={t} value={t}>
              {TASK_TYPE_NAMES[t]}
            </option>
          ))}
        </select>
        <select
          aria-label="Dạng câu hỏi"
          disabled={disabled}
          value={filters.question}
          onChange={(e) => onFilters({ ...filters, question: e.target.value })}
          className={selectClass}
        >
          <option value="">Tất cả dạng câu hỏi</option>
          {questionTypes.map((q) => (
            <option key={q} value={q}>
              {questionTypeName(q)}
            </option>
          ))}
        </select>
        <span className="text-[11px] text-[#8B6275]">{visible.length} đề</span>
      </div>

      {visible.length === 0 ? (
        <p className="text-xs text-[#8B6275]">Không có đề phù hợp với bộ lọc.</p>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2">
          {visible.map((item) => (
            <button
              key={item.item_id}
              type="button"
              disabled={disabled}
              onClick={() => onSelect(item.item_id)}
              className={`p-2.5 rounded-xl border text-left transition-all disabled:opacity-60 ${
                selectedId === item.item_id
                  ? 'bg-[#FFEBF3] border-[#FF6FA5] text-[#5B2B3F] font-bold shadow-xs'
                  : 'bg-[#FFF9FC] hover:bg-[#FFE0EC]/40 border-[#FFE0EC] text-[#8B6275]'
              }`}
            >
              <div className="text-[11px] font-bold truncate">{item.topic}</div>
              <div className="text-[10px] text-[#8B6275] truncate mt-0.5">
                {questionTypeName(item.question_type)} · {verificationLabel(item)}
              </div>
            </button>
          ))}
        </div>
      )}
    </div>
  );
};
