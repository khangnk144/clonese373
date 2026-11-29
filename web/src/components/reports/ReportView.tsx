import React from 'react';
import type { ProgressReport } from '../../types/reports';
import { BandChip, Disclaimer } from './BandChip';
import { TimelineChart } from './TimelineChart';
import { formatBand, formatDate, formatTime, SKILL_NAMES, STATUS_LABELS } from './report-labels';

const Section: React.FC<{ title: string; children: React.ReactNode }> = ({ title, children }) => (
  <section className="space-y-2 rounded-2xl border border-[#FFE0EC] bg-white p-4">
    <h4 className="text-sm font-extrabold text-[#5B2B3F]">{title}</h4>
    {children}
  </section>
);

/** One weekly report (teacher preview and learner view share it). */
export const ReportView: React.FC<{ report: ProgressReport }> = ({ report }) => (
  <article className="space-y-3" aria-label={`Báo cáo tuần ${report.week_start}`}>
    <header className="flex flex-wrap items-center justify-between gap-2">
      <div>
        <h3 className="text-base font-extrabold text-[#5B2B3F]">
          Báo cáo tuần {formatDate(report.week_start)} – {formatDate(report.week_end)}
          {report.learner_name ? ` · ${report.learner_name}` : ''}
        </h3>
        <p className="text-[11px] text-[#8B6275]">
          Tạo lúc {formatTime(report.generated_at)} · {STATUS_LABELS[report.status]}
        </p>
      </div>
      {report.overall !== null && (
        <div className="rounded-xl border border-[#C9DBFF] bg-[#EEF4FF] px-3 py-1.5 text-xs text-[#2A4F9E]">
          Tổng quan ước lượng <span className="font-mono text-base font-extrabold">{formatBand(report.overall)}</span>
          <span className="block text-[10px]">Trung bình điểm hiện có của 4 kỹ năng · AI ước lượng</span>
        </div>
      )}
    </header>
    <Disclaimer text={report.disclaimer} />
    {report.message && (
      <p role="status" className="rounded-xl border border-[#DDD3E3] bg-[#F3F0F5] px-3 py-2 text-sm text-[#5B2B3F]">
        {report.message}
      </p>
    )}

    <Section title="Band theo tuần từng kỹ năng">
      <TimelineChart timeline={report.timeline} />
    </Section>

    <Section title="Điểm trong tuần">
      {report.this_week.length === 0 ? (
        <p className="text-xs text-[#8B6275]">Không có bài chấm nào trong tuần này.</p>
      ) : (
        <ul className="divide-y divide-[#FFE0EC]">
          {report.this_week.map((line) => (
            <li key={line.record_id} className="flex flex-wrap items-center justify-between gap-2 py-2 text-sm">
              <span className="text-[#5B2B3F]">
                <b>{SKILL_NAMES[line.skill]}</b>
                {line.task ? ` · ${line.task}` : ''}{' '}
                <span className="text-[11px] text-[#8B6275]">{formatTime(line.created_at)}</span>
              </span>
              <span className="flex flex-col items-end gap-1">
                <BandChip band={line.visible_band} source={line.band_source} />
                {line.teacher_note && <span className="max-w-xs text-right text-[11px] text-[#8B6275]">GV: {line.teacher_note}</span>}
              </span>
            </li>
          ))}
        </ul>
      )}
      {report.pending_count > 0 && (
        <p className="text-xs text-[#6B5A75]">{report.pending_count} điểm đang chờ giáo viên duyệt nên chưa hiện band.</p>
      )}
    </Section>

    <Section title="Điểm yếu nổi bật (4 tuần gần nhất)">
      {report.weaknesses.length === 0 ? (
        <p className="text-xs text-[#8B6275]">Chưa ghi nhận điểm yếu lặp lại.</p>
      ) : (
        <ol className="list-decimal space-y-1 pl-5 text-sm text-[#5B2B3F]">
          {report.weaknesses.map((w) => (
            <li key={w.code}>
              {w.description} <span className="font-mono text-[11px] text-[#8B6275]">({w.code} · {w.count} lần)</span>
            </li>
          ))}
        </ol>
      )}
    </Section>

    <Section title="Mức hoàn thành kế hoạch tuần">
      {report.plan_completion === null ? (
        <p className="text-xs text-[#8B6275]">Chưa có mục tiêu tuần nên không tính mức hoàn thành.</p>
      ) : (
        <div className="space-y-2">
          {report.plan_completion.items.map((item) => (
            <div key={item.key}>
              <div className="flex justify-between text-xs text-[#5B2B3F]">
                <span>{item.label}</span>
                <span className="font-mono">
                  {item.done}/{item.target} · {item.percent ?? 0}%
                </span>
              </div>
              <div className="h-2 overflow-hidden rounded-full bg-[#FFE0EC]" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={item.percent ?? 0} aria-label={item.label}>
                <div className="h-full rounded-full bg-[#FF6FA5]" style={{ width: `${item.percent ?? 0}%` }} />
              </div>
            </div>
          ))}
          <p className="text-xs font-bold text-[#5B2B3F]">Tổng: {report.plan_completion.overall_percent ?? 0}%</p>
        </div>
      )}
    </Section>

    <Section title="Đề xuất cho tuần sau">
      <ul className="list-disc space-y-1 pl-5 text-sm text-[#5B2B3F]">
        {report.suggestions.map((s) => (
          <li key={s}>{s}</li>
        ))}
      </ul>
      <p className="text-[10px] text-[#8B6275]">
        {report.suggestion_source === 'model' ? 'Lời văn do AI viết, số liệu kiểm bằng code.' : 'Đề xuất theo quy tắc cố định (không dùng model).'}
      </p>
    </Section>
  </article>
);
