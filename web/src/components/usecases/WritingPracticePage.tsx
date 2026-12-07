import React, { useEffect, useMemo, useState } from 'react';
import { Loader2 } from 'lucide-react';
import type { WritingItemView, WritingTaskType } from '../../types/usecases';
import { api, ApiError } from '../../services/api-client';
import { TASK_TYPE_NAMES, questionTypeName } from '../../services/writingLabels';
import { UC02WritingGrader } from './UC02WritingGrader';
import { UC07DualExaminerPanel } from './UC07DualExaminerPanel';

type WritingPromptGroup = {
  taskType: WritingTaskType;
  questionType: string;
  items: WritingItemView[];
};

const errorText = (error: unknown): string =>
  error instanceof ApiError ? error.detail : 'Có lỗi không xác định. Hãy thử lại.';

export const WritingPracticePage: React.FC = () => {
  const [mode, setMode] = useState<'writing' | 'panel'>('writing');
  const [panelVisited, setPanelVisited] = useState(false);
  const [items, setItems] = useState<WritingItemView[] | null>(null);
  const [loadError, setLoadError] = useState('');
  const [selectedItemId, setSelectedItemId] = useState<string | null>(null);
  const [selectionVersion, setSelectionVersion] = useState(0);
  const [lastSelectedByGroup, setLastSelectedByGroup] = useState<Record<string, string>>({});
  const [hasWritingDraft, setHasWritingDraft] = useState(false);
  const [hasPanelDraft, setHasPanelDraft] = useState(false);

  useEffect(() => {
    let active = true;
    api
      .writingBank()
      .then((rows) => {
        if (active) setItems(rows);
      })
      .catch((error: unknown) => {
        if (active) setLoadError(errorText(error));
      });
    return () => {
      active = false;
    };
  }, []);

  const groups = useMemo(() => {
    const grouped = new Map<string, WritingPromptGroup>();
    for (const item of items ?? []) {
      const key = `${item.task_type}:${item.question_type}`;
      const group = grouped.get(key);
      if (group) group.items.push(item);
      else grouped.set(key, { taskType: item.task_type, questionType: item.question_type, items: [item] });
    }
    return Array.from(grouped.values()).sort((a, b) => {
      if (a.taskType === b.taskType) return 0;
      return a.taskType === 'task1' ? -1 : 1;
    });
  }, [items]);

  const selectedItem = items?.find((item) => item.item_id === selectedItemId) ?? null;

  const chooseGroup = (group: WritingPromptGroup) => {
    const key = `${group.taskType}:${group.questionType}`;
    const previousItemId = lastSelectedByGroup[key] ?? selectedItemId;
    const alternatives = group.items.filter((item) => item.item_id !== previousItemId);
    const choices = alternatives.length > 0 ? alternatives : group.items;
    const choice = choices[Math.floor(Math.random() * choices.length)];
    if (!choice) return;
    setLastSelectedByGroup((previous) => ({ ...previous, [key]: choice.item_id }));
    setSelectedItemId(choice.item_id);
    setHasWritingDraft(false);
    setHasPanelDraft(false);
    setSelectionVersion((version) => version + 1);
  };

  const returnToCatalog = () => {
    if (
      (hasWritingDraft || hasPanelDraft) &&
      !window.confirm('Bài đang viết sẽ mất khi đổi đề. Bạn vẫn muốn quay lại danh sách dạng đề?')
    ) {
      return;
    }
    setSelectedItemId(null);
    setHasWritingDraft(false);
    setHasPanelDraft(false);
  };

  const chooseMode = (nextMode: 'writing' | 'panel') => {
    setMode(nextMode);
    if (nextMode === 'panel') setPanelVisited(true);
  };

  return (
    <div className="max-w-6xl mx-auto px-4 sm:px-6 py-8 space-y-6">
      <div className="space-y-1">
        <h1 className="font-display text-2xl sm:text-3xl font-bold text-[#45303F]">Luyện Writing</h1>
        <p className="text-sm sm:text-base text-[#75606F]">
          Chọn dạng đề để bắt đầu một đề mới. Bạn có thể luyện viết hoặc gửi bài đến hội đồng chấm.
        </p>
      </div>

      <div className="flex flex-wrap gap-2" role="group" aria-label="Chế độ luyện Writing">
        <button
          type="button"
          aria-pressed={mode === 'writing'}
          onClick={() => chooseMode('writing')}
          className={`px-4 py-2 rounded-full text-sm font-semibold transition-colors ${
            mode === 'writing' ? 'bg-[#C73C78] text-white' : 'bg-white border border-[#F3E3E3] text-[#45303F] hover:bg-[#FFF5F8]'
          }`}
        >
          Writing
        </button>
        <button
          type="button"
          aria-pressed={mode === 'panel'}
          onClick={() => chooseMode('panel')}
          className={`px-4 py-2 rounded-full text-sm font-semibold transition-colors ${
            mode === 'panel' ? 'bg-[#C73C78] text-white' : 'bg-white border border-[#F3E3E3] text-[#45303F] hover:bg-[#FFF5F8]'
          }`}
        >
          Hội đồng chấm
        </button>
      </div>

      {!items && !loadError && (
        <p className="text-sm text-[#75606F] flex items-center gap-2">
          <Loader2 className="w-4 h-4 animate-spin" /> Đang tải kho đề Writing...
        </p>
      )}
      {loadError && (
        <div className="p-4 rounded-2xl bg-rose-50 border border-rose-200 text-sm text-rose-800">
          {loadError}
        </div>
      )}
      {items && items.length === 0 && (
        <p className="p-4 rounded-2xl border border-[#F3E3E3] bg-white text-sm text-[#75606F]">
          Kho đề Writing hiện chưa có đề để chọn.
        </p>
      )}

      {items && items.length > 0 && !selectedItem && (
        <section className="space-y-4" aria-labelledby="writing-prompt-catalog-title">
          <div>
            <h2 id="writing-prompt-catalog-title" className="text-lg font-bold text-[#45303F]">
              Chọn dạng đề
            </h2>
            <p className="mt-1 text-sm text-[#75606F]">Mỗi lần chọn, hệ thống sẽ mở một đề mới trong dạng đã chọn.</p>
          </div>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {groups.map((group, index) => (
              <button
                key={`${group.taskType}:${group.questionType}`}
                type="button"
                onClick={() => chooseGroup(group)}
                className="group overflow-hidden rounded-2xl border border-[#F3E3E3] bg-white text-left shadow-sm transition hover:-translate-y-0.5 hover:border-[#E5B4C9] hover:shadow-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#C73C78]"
              >
                <div
                  className={`flex h-28 items-center justify-between px-5 ${
                    group.taskType === 'task1' ? 'bg-[#EAF5F0]' : 'bg-[#F4EDF5]'
                  }`}
                >
                  <span className="font-display text-3xl font-bold text-[#45303F]">W{index + 1}</span>
                  <span className="rounded-full bg-white/80 px-3 py-1 text-xs font-semibold text-[#75606F]">
                    {TASK_TYPE_NAMES[group.taskType]}
                  </span>
                </div>
                <div className="space-y-3 p-5">
                  <div>
                    <h3 className="font-semibold text-[#45303F]">{questionTypeName(group.questionType)}</h3>
                    <p className="mt-1 text-sm text-[#75606F]">Chọn để mở một đề thi mới.</p>
                  </div>
                  <div className="flex items-center justify-between gap-2 border-t border-[#F3E3E3] pt-3 text-sm">
                    <span className="text-[#75606F]">{group.items.length} đề trong kho</span>
                    <span className="font-semibold text-[#C73C78] transition group-hover:translate-x-0.5">Bắt đầu →</span>
                  </div>
                </div>
              </button>
            ))}
          </div>
        </section>
      )}

      {selectedItem && (
        <>
          <div className="rounded-2xl border border-[#F3E3E3] bg-white px-4 py-3">
            <span className="text-xs font-semibold uppercase tracking-wide text-[#8B9A93]">Đề mới</span>
            <p className="mt-1 text-sm font-semibold text-[#45303F]">
              {TASK_TYPE_NAMES[selectedItem.task_type]} · {questionTypeName(selectedItem.question_type)} · {selectedItem.topic}
            </p>
          </div>
          <div hidden={mode !== 'writing'}>
            <UC02WritingGrader
              key={`writing-${selectionVersion}`}
              embedded
              initialItem={selectedItem}
              onDraftChange={setHasWritingDraft}
              onBackToCatalog={returnToCatalog}
            />
          </div>
          {panelVisited && (
            <div hidden={mode !== 'panel'}>
              <UC07DualExaminerPanel
                key={`panel-${selectionVersion}`}
                embedded
                initialItem={selectedItem}
                onDraftChange={setHasPanelDraft}
                onBackToCatalog={returnToCatalog}
              />
            </div>
          )}
        </>
      )}
    </div>
  );
};
