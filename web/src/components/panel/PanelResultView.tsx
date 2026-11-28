import React, { useState } from 'react';
import { AlertTriangle, GraduationCap, ShieldAlert } from 'lucide-react';
import type { TraceEvent } from '../../types';
import type { PanelResult, PanelRun, WritingCriterionId } from '../../types/usecases';
import { CRITERION_NAMES } from '../../services/writingLabels';
import { ESCALATION_NAMES, PANEL_STATUS_NAMES, reasonLabel } from '../../services/panelLabels';
import { PanelCostTable } from './PanelCostTable';
import { PanelExaminerCard } from './PanelExaminerCard';
import { PanelModeratorCard } from './PanelModeratorCard';
import { PanelTrace } from './PanelTrace';

const FLAG_NAMES: Record<string, string> = {
  under_length: 'Thiếu độ dài',
  off_topic: 'Có dấu hiệu lạc đề',
  possible_plagiarism: 'Nghi trùng bài mẫu',
  injection_detected: 'Có câu hướng tới người chấm (đã bị bỏ qua)',
  moderator_out_of_range: 'Moderator chấm ngoài khoảng hai giám khảo (có giải thích)',
};

const ProvisionalLine: React.FC<{ name: string; overall: number; criteria: Record<string, number> }> = ({
  name,
  overall,
  criteria,
}) => (
  <li className="text-xs text-[#5B2B3F]">
    <strong>{name}:</strong> overall {overall.toFixed(1)} (tạm thời) ·{' '}
    {Object.entries(criteria)
      .map(([k, v]) => `${CRITERION_NAMES[k as WritingCriterionId] ?? k} ${v}`)
      .join(' · ')}
  </li>
);

export const PanelResultView: React.FC<{ run: PanelRun; result: PanelResult; events: TraceEvent[] }> = ({
  run,
  result,
  events,
}) => {
  const [active, setActive] = useState<WritingCriterionId | null>(null);
  const gap = result.disagreement;
  const escalated = result.status === 'escalated_to_teacher';

  return (
    <div className="space-y-6">
      {/* Final band or teacher hand-off */}
      <div
        className={`rounded-3xl p-6 border shadow-sm ${
          escalated ? 'bg-amber-50 border-amber-200' : 'bg-gradient-to-br from-[#FFF0F6] to-[#FFEBF3] border-[#FFCCD9]'
        }`}
      >
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="space-y-1">
            <h2 className="text-xl font-extrabold text-[#5B2B3F] flex items-center gap-2">
              {escalated && <GraduationCap className="w-5 h-5 text-amber-700" />}
              {PANEL_STATUS_NAMES[result.status]}
            </h2>
            {result.escalation && (
              <p className="text-xs text-amber-900">{ESCALATION_NAMES[result.escalation.code]}</p>
            )}
            {result.final_source && (
              <p className="text-[11px] text-[#8B6275]">
                {result.final_source === 'moderator'
                  ? 'Điểm cuối do moderator chốt; điểm tổng do code tính.'
                  : 'Điểm cuối = trung bình từng tiêu chí của hai giám khảo, làm tròn 0,5; điểm tổng do code tính.'}
              </p>
            )}
          </div>
          {result.final_overall !== null ? (
            <div className="text-center sm:text-right max-w-xs">
              <span className="text-xs font-bold text-[#8B6275] uppercase tracking-wider block">
                Overall band (ước lượng)
              </span>
              <span className="text-4xl font-extrabold font-mono text-[#E04A86]">{result.final_overall.toFixed(1)}</span>
            </div>
          ) : (
            <div className="text-center sm:text-right max-w-xs">
              <span className="text-sm font-extrabold text-amber-900 block">
                {result.band_review?.label ?? 'Chuyển giáo viên duyệt'}
              </span>
              <span className="text-[11px] text-amber-900">Chưa có điểm cuối.</span>
            </div>
          )}
        </div>

        {result.final_bands && (
          <ul className="mt-4 grid grid-cols-1 sm:grid-cols-2 gap-2">
            {Object.entries(result.final_bands).map(([k, v]) => (
              <li key={k} className="flex justify-between px-3 py-2 rounded-xl bg-white/70 border border-[#FFE0EC] text-xs">
                <span className="font-bold text-[#5B2B3F]">{CRITERION_NAMES[k as WritingCriterionId] ?? k}</span>
                <span className="font-mono font-extrabold text-[#E04A86]">Band {v.toFixed(1)}</span>
              </li>
            ))}
          </ul>
        )}

        {result.provisional && (
          <div className="mt-4 p-3 rounded-xl bg-white/70 border border-amber-200 space-y-1">
            <p className="text-xs font-bold text-amber-900">{result.provisional.label}</p>
            <ul className="space-y-0.5">
              <ProvisionalLine name="Giám khảo A" {...result.provisional.examiner_a} overall={result.provisional.examiner_a.overall_band} />
              <ProvisionalLine name="Giám khảo B" {...result.provisional.examiner_b} overall={result.provisional.examiner_b.overall_band} />
              {result.provisional.moderator && (
                <ProvisionalLine
                  name="Moderator (chưa được chấp nhận)"
                  {...result.provisional.moderator}
                  overall={result.provisional.moderator.overall_band}
                />
              )}
            </ul>
          </div>
        )}
        <p className="mt-3 text-[10px] text-[#8B6275] flex items-start gap-1">
          <AlertTriangle className="w-3 h-3 text-amber-500 shrink-0 mt-0.5" /> {result.disclaimer}
        </p>
      </div>

      {result.flags.length > 0 && (
        <ul className="flex flex-wrap gap-2" aria-label="Cờ cảnh báo">
          {result.flags.map((f) => (
            <li key={f} className="px-3 py-1 rounded-full bg-amber-50 border border-amber-200 text-[11px] font-bold text-amber-900 flex items-center gap-1">
              <ShieldAlert className="w-3 h-3" /> {FLAG_NAMES[f] ?? f}
            </li>
          ))}
        </ul>
      )}

      {/* Disagreement */}
      {gap && (
        <section className="p-5 rounded-2xl border border-[#FFE0EC] bg-white space-y-2">
          <h3 className="font-extrabold text-sm text-[#5B2B3F]">Độ lệch giữa hai giám khảo</h3>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
            <div>
              <span className="block text-[#8B6275]">Lệch điểm tổng</span>
              <span className="font-mono font-extrabold text-[#5B2B3F]">{gap.overall_diff.toFixed(1)}</span>
              <span className="text-[10px] text-[#8B6275]"> (ngưỡng &gt; 0,5)</span>
            </div>
            <div>
              <span className="block text-[#8B6275]">Lệch tiêu chí lớn nhất</span>
              <span className="font-mono font-extrabold text-[#5B2B3F]">{gap.max_criterion_diff.toFixed(1)}</span>
              <span className="text-[10px] text-[#8B6275]"> (ngưỡng ≥ 1,0)</span>
            </div>
            <div>
              <span className="block text-[#8B6275]">Gọi moderator?</span>
              <span className="font-extrabold text-[#5B2B3F]">{result.moderator_called ? 'Có' : 'Không'}</span>
              {gap.reasons.length > 0 && (
                <span className="block text-[10px] text-[#8B6275]">{reasonLabel(gap.reasons.join(','))}</span>
              )}
            </div>
            <div>
              <span className="block text-[#8B6275]">Lạc đề</span>
              <span className="font-extrabold text-[#5B2B3F]">
                {gap.off_topic_disagreement ? 'Hai bên mâu thuẫn' : 'Không mâu thuẫn'}
              </span>
            </div>
          </div>
        </section>
      )}

      {/* Two examiners side by side */}
      {result.examiners.length === 2 && (
        <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
          {result.examiners.map((examiner) => (
            <PanelExaminerCard
              key={examiner.examiner_id}
              examiner={examiner}
              essay={run.essay}
              disclaimer={result.disclaimer}
              active={active}
              onSelect={setActive}
              diffs={gap?.criterion_diffs ?? {}}
            />
          ))}
        </div>
      )}

      {result.moderator ? (
        <PanelModeratorCard moderator={result.moderator} examiners={result.examiners} disclaimer={result.disclaimer} />
      ) : (
        <p className="text-xs text-[#8B6275] p-4 rounded-2xl bg-[#FFF9FC] border border-[#FFE6F0]">
          Moderator không được gọi: hai điểm nằm trong ngưỡng nên điểm cuối là trung bình của hai giám khảo.
        </p>
      )}

      {result.cost && <PanelCostTable cost={result.cost} />}
      <PanelTrace events={events} />
    </div>
  );
};
