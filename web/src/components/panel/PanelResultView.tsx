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
  <li className="text-sm text-[#45303F] tabular-nums">
    <strong className="font-semibold">{name}:</strong> overall {overall.toFixed(1)} (tạm thời) ·{' '}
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
        className={`rounded-2xl p-5 sm:p-6 border ${
          escalated ? 'bg-amber-50 border-amber-200' : 'bg-white border-[#F3E3E3]'
        }`}
      >
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="space-y-1">
            <h2 className="font-display text-xl font-bold text-[#45303F] flex items-center gap-2">
              {escalated && <GraduationCap className="w-5 h-5 text-amber-700" />}
              {PANEL_STATUS_NAMES[result.status]}
            </h2>
            {result.escalation && (
              <p className="text-sm text-amber-900">{ESCALATION_NAMES[result.escalation.code]}</p>
            )}
            {result.final_source && (
              <p className="text-sm text-[#75606F]">
                {result.final_source === 'moderator'
                  ? 'Điểm cuối do moderator chốt; điểm tổng do hệ thống tính theo công thức.'
                  : 'Điểm cuối = trung bình từng tiêu chí của hai giám khảo, làm tròn 0,5; điểm tổng do hệ thống tính theo công thức.'}
              </p>
            )}
          </div>
          {result.final_overall !== null ? (
            <div className="text-center sm:text-right max-w-xs p-4 rounded-2xl bg-[#FFF5F8]">
              <span className="text-sm font-semibold text-[#75606F] block">
                Overall band (ước lượng)
              </span>
              <span className="text-4xl font-bold tabular-nums text-[#C73C78]">{result.final_overall.toFixed(1)}</span>
            </div>
          ) : (
            <div className="text-center sm:text-right max-w-xs">
              <span className="text-sm font-extrabold text-amber-900 block">
                {result.band_review?.label ?? 'Chuyển giáo viên duyệt'}
              </span>
              <span className="text-sm text-amber-900 block">
                {result.band_review?.band_hidden && !escalated
                  ? 'Điểm thuộc diện cần giáo viên duyệt (ví dụ lệch từ 1 band so với điểm đã duyệt lần trước, hoặc độ tin cậy thấp). Điểm sẽ hiện sau khi giáo viên duyệt.'
                  : 'Chưa có điểm cuối.'}
              </span>
            </div>
          )}
        </div>

        {result.final_bands && (
          <ul className="mt-4 grid grid-cols-1 sm:grid-cols-2 gap-2">
            {Object.entries(result.final_bands).map(([k, v]) => (
              <li key={k} className="flex justify-between px-3 py-2 rounded-xl bg-[#FFFCFA] border border-[#F3E3E3] text-sm">
                <span className="font-semibold text-[#45303F]">{CRITERION_NAMES[k as WritingCriterionId] ?? k}</span>
                <span className="font-semibold tabular-nums text-[#C73C78]">Band {v.toFixed(1)}</span>
              </li>
            ))}
          </ul>
        )}

        {result.provisional && (
          <div className="mt-4 p-3 rounded-xl bg-white border border-amber-200 space-y-1">
            <p className="text-sm font-semibold text-amber-900">{result.provisional.label}</p>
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
        <p className="mt-3 text-xs text-[#75606F] flex items-start gap-1">
          <AlertTriangle className="w-3.5 h-3.5 text-amber-500 shrink-0 mt-0.5" /> {result.disclaimer}
        </p>
      </div>

      {result.flags.length > 0 && (
        <ul className="flex flex-wrap gap-2" aria-label="Cờ cảnh báo">
          {result.flags.map((f) => (
            <li key={f} className="px-3 py-1 rounded-full bg-amber-50 border border-amber-200 text-xs font-semibold text-amber-900 flex items-center gap-1">
              <ShieldAlert className="w-3 h-3" /> {FLAG_NAMES[f] ?? f}
            </li>
          ))}
        </ul>
      )}

      {/* Disagreement */}
      {gap && (
        <section className="p-5 rounded-2xl border border-[#F3E3E3] bg-white space-y-3">
          <h3 className="font-display text-lg font-bold text-[#45303F]">Độ lệch giữa hai giám khảo</h3>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-sm">
            <div>
              <span className="block text-[#75606F]">Lệch điểm tổng</span>
              <span className="font-semibold tabular-nums text-[#45303F]">{gap.overall_diff.toFixed(1)}</span>
              <span className="text-xs text-[#75606F]"> (ngưỡng &gt; 0,5)</span>
            </div>
            <div>
              <span className="block text-[#75606F]">Lệch tiêu chí lớn nhất</span>
              <span className="font-semibold tabular-nums text-[#45303F]">{gap.max_criterion_diff.toFixed(1)}</span>
              <span className="text-xs text-[#75606F]"> (ngưỡng ≥ 1,0)</span>
            </div>
            <div>
              <span className="block text-[#75606F]">Gọi moderator?</span>
              <span className="font-semibold text-[#45303F]">{result.moderator_called ? 'Có' : 'Không'}</span>
              {gap.reasons.length > 0 && (
                <span className="block text-xs text-[#75606F]">{reasonLabel(gap.reasons.join(','))}</span>
              )}
            </div>
            <div>
              <span className="block text-[#75606F]">Lạc đề</span>
              <span className="font-semibold text-[#45303F]">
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
        <p className="text-sm text-[#75606F] p-4 rounded-2xl bg-[#FFFCFA] border border-[#F3E3E3]">
          Moderator không được gọi: hai điểm nằm trong ngưỡng nên điểm cuối là trung bình của hai giám khảo.
        </p>
      )}

      {result.cost && <PanelCostTable cost={result.cost} />}
      <PanelTrace events={events} />
    </div>
  );
};
