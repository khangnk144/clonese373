import React, { useState } from 'react';
import type { SrsTopicResult } from '../types';
import { api, ApiError } from '../services/api-client';
import { SrsTracePanel } from './SrsTracePanel';

const primary =
  'px-5 py-2.5 rounded-2xl bg-gradient-to-br from-[#FF6FA5] to-[#E04A86] text-white text-sm font-bold shadow-sm hover:opacity-95 active:scale-95 transition disabled:opacity-60';
const input =
  'w-full rounded-xl border border-[#FFCCD9] bg-[#FFFDFE] px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-[#FFCCE1] focus:border-[#FF6FA5]';

const PRESETS = ['Environment', 'Technology', 'Education', 'Health', 'Work', 'Urbanisation', 'Globalisation', 'Crime'];

type Status = { state: 'creating' | 'added' | 'duplicate' | 'error'; text?: string };

const STATUS_TEXT: Record<Status['state'], string> = {
  creating: 'đang tạo…',
  added: 'đã thêm',
  duplicate: 'đã có',
  error: 'lỗi',
};

const message = (e: unknown) => (e instanceof ApiError || e instanceof Error ? e.message : 'Có lỗi xảy ra.');

/** UC-06: gợi ý từ theo chủ đề, người học chọn từ rồi tạo thẻ từng từ qua POST /api/srs/cards. */
export const SrsTopicPicker: React.FC<{ onChanged: () => void; onBusyChange: (busy: boolean) => void }> = ({
  onChanged,
  onBusyChange,
}) => {
  const [topic, setTopic] = useState('');
  const [result, setResult] = useState<SrsTopicResult | null>(null);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [status, setStatus] = useState<Record<string, Status>>({});
  const [suggesting, setSuggesting] = useState(false);
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const busy = suggesting || creating;
  // Từ đã thêm hoặc đã có (kể cả vừa bị báo 409) không chọn lại được.
  const isOpen = (word: string, alreadyAdded: boolean) =>
    !alreadyAdded && status[word]?.state !== 'added' && status[word]?.state !== 'duplicate';
  const selectable = result?.suggestions.filter((s) => isOpen(s.word, s.already_added)) ?? [];
  const dropSelected = (word: string) =>
    setSelected((prev) => {
      const next = new Set(prev);
      next.delete(word);
      return next;
    });

  const suggest = async () => {
    setSuggesting(true);
    setError(null);
    setResult(null);
    setStatus({});
    try {
      const r = await api.srsSuggestTopic(topic.trim());
      setResult(r);
      setSelected(new Set(r.suggestions.filter((s) => !s.already_added).map((s) => s.word)));
    } catch (e) {
      setError(message(e));
    } finally {
      setSuggesting(false);
    }
  };

  const toggle = (word: string) =>
    setSelected((prev) => {
      const next = new Set(prev);
      if (!next.delete(word)) next.add(word);
      return next;
    });

  const create = async () => {
    if (!result) return;
    setCreating(true);
    onBusyChange(true);
    setError(null);
    const words = selectable.filter((s) => selected.has(s.word)).map((s) => s.word);
    for (const word of words) {
      setStatus((prev) => ({ ...prev, [word]: { state: 'creating' } }));
      try {
        await api.srsAddCard({ word, context: `Chủ đề: ${result.topic}`, source: 'topic' });
        setStatus((prev) => ({ ...prev, [word]: { state: 'added' } }));
        dropSelected(word);
      } catch (e) {
        const state = e instanceof ApiError && e.status === 409 ? 'duplicate' : 'error';
        if (state === 'duplicate') dropSelected(word);
        setStatus((prev) => ({ ...prev, [word]: { state, text: state === 'error' ? message(e) : undefined } }));
      }
    }
    setCreating(false);
    onBusyChange(false);
    onChanged();
  };

  return (
    <div className="space-y-4">
      <label className="block text-sm font-semibold text-[#5B2B3F]">
        Chủ đề
        <input
          className={`${input} mt-1`}
          value={topic}
          maxLength={60}
          onChange={(e) => setTopic(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && topic.trim() && !busy && void suggest()}
          placeholder="Environment"
        />
      </label>
      <div className="flex flex-wrap gap-2">
        {PRESETS.map((p) => (
          <button
            key={p}
            type="button"
            onClick={() => setTopic(p)}
            className={`px-3 py-1 rounded-full text-xs font-semibold border transition ${
              topic === p
                ? 'bg-[#FFE0EC] border-[#FF6FA5] text-[#E04A86]'
                : 'bg-white border-[#FFE0EC] text-[#8B6275] hover:bg-[#FFF0F5]'
            }`}
          >
            {p}
          </button>
        ))}
      </div>
      <button className={primary} disabled={busy || !topic.trim()} onClick={() => void suggest()}>
        {suggesting ? 'Đang gợi ý…' : 'Gợi ý từ'}
      </button>
      {error && <p className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-xl px-3 py-2">{error}</p>}

      {result && (
        <div className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-[#8B6275]">
            <span>
              Gợi ý cho chủ đề «{result.topic}» — chọn từ muốn thêm
            </span>
            <span className="flex gap-3">
              <button
                type="button"
                disabled={busy}
                className="text-[#E04A86] hover:underline disabled:opacity-60"
                onClick={() => setSelected(new Set(selectable.map((s) => s.word)))}
              >
                Chọn tất cả
              </button>
              <button
                type="button"
                disabled={busy}
                className="text-[#E04A86] hover:underline disabled:opacity-60"
                onClick={() => setSelected(new Set())}
              >
                Bỏ chọn
              </button>
            </span>
          </div>
          <ul className="space-y-2">
            {result.suggestions.map((s) => {
              const st = status[s.word];
              const locked = s.already_added || st?.state === 'added' || st?.state === 'duplicate';
              return (
                <li key={s.word} className="rounded-2xl border border-[#FFE0EC] bg-[#FFFDFE] px-4 py-3">
                  <label className="flex items-start gap-3 cursor-pointer">
                    <input
                      type="checkbox"
                      className="mt-1"
                      disabled={busy || locked}
                      checked={selected.has(s.word) && !locked}
                      onChange={() => toggle(s.word)}
                    />
                    <span className="min-w-0 text-sm">
                      <span className="font-bold text-[#5B2B3F]">{s.word}</span>{' '}
                      <span className="text-xs text-[#8B6275]">({s.part_of_speech})</span>
                      {s.already_added && (
                        <span className="ml-2 text-xs font-semibold text-[#8F4E00] bg-[#FFF3D6] rounded-full px-2 py-0.5">
                          đã có
                        </span>
                      )}
                      {st && (
                        <span
                          className={`ml-2 text-xs font-semibold ${st.state === 'error' ? 'text-red-700' : 'text-[#2E7D32]'}`}
                        >
                          {STATUS_TEXT[st.state]}
                          {st.text ? `: ${st.text}` : ''}
                        </span>
                      )}
                      <span className="block text-xs text-[#8B6275] mt-0.5">{s.why_vi}</span>
                    </span>
                  </label>
                </li>
              );
            })}
          </ul>
          <button className={primary} disabled={busy || selected.size === 0} onClick={() => void create()}>
            {creating ? 'Đang tạo thẻ…' : `Tạo ${selected.size} thẻ`}
          </button>
          <SrsTracePanel runId={result.run_id} />
        </div>
      )}
    </div>
  );
};
