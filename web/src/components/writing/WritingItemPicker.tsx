import React, { useMemo } from 'react';
import { Check } from 'lucide-react';
import type { WritingItemView, WritingTaskType } from '../../types/usecases';
import { TASK_TYPE_NAMES, questionTypeName } from '../../services/writingLabels';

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
  'px-3 py-2 rounded-xl border border-[#F3E3E3] bg-white text-sm text-[#45303F] focus:outline-none focus:border-[#C73C78]';

export const WritingItemPicker: React.FC<Props> = ({ items, filters, onFilters, selectedId, onSelect, disabled }) => {
  const byTask = useMemo(() => items.filter((i) => i.task_type === filters.task), [items, filters.task]);
  const questionTypes = useMemo(() => Array.from(new Set(byTask.map((i) => i.question_type))), [byTask]);
  const visible = byTask.filter((i) => !filters.question || i.question_type === filters.question);

  return (
    <div className="bg-white border border-[#F3E3E3] rounded-2xl p-4 sm:p-5 space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-sm font-semibold text-[#45303F]">Chọn đề</span>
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
        <span className="text-sm text-[#75606F] tabular-nums">{visible.length} đề</span>
      </div>

      {visible.length === 0 ? (
        <p className="text-sm text-[#75606F]">Không có đề phù hợp với bộ lọc.</p>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2">
          {visible.map((item) => (
            <button
              key={item.item_id}
              type="button"
              disabled={disabled}
              onClick={() => onSelect(item.item_id)}
              aria-pressed={selectedId === item.item_id}
              className={`px-3 py-2.5 rounded-xl border text-left transition-colors disabled:opacity-60 flex items-start gap-2 ${
                selectedId === item.item_id
                  ? 'bg-[#FFF5F8] border-[#C73C78]'
                  : 'bg-white hover:bg-[#FFF5F8] border-[#F3E3E3]'
              }`}
            >
              <span className="min-w-0 flex-1">
                <span className="block text-sm font-semibold text-[#45303F] truncate">{item.topic}</span>
                <span className="block text-xs text-[#75606F] truncate mt-0.5">{questionTypeName(item.question_type)}</span>
              </span>
              {selectedId === item.item_id && <Check className="w-4 h-4 text-[#C73C78] shrink-0 mt-0.5" aria-hidden="true" />}
            </button>
          ))}
        </div>
      )}
    </div>
  );
};
