import React from 'react';
import type { ProgressReport } from '../../types/reports';
import { BandChip, Disclaimer } from './BandChip';
import { TimelineChart } from './TimelineChart';
import { formatBand, formatDate, formatTime, SKILL_NAMES, STATUS_LABELS, taskLabel } from './report-labels';

const Section: React.FC<{ title: string; children: React.ReactNode }> = ({ title, children }) => (
  <section className="space-y-2 rounded-2xl border border-[#F3E3E3] bg-white p-5">
    <h4 className="text-base font-semibold text-[#45303F]">{title}</h4>
    {children}
  </section>
);

/** One weekly report (teacher preview and learner view share it). */
export const ReportView: React.FC<{ report: ProgressReport }> = ({ report }) => (
  <article className="space-y-3" aria-label={`Báo cáo tuần ${report.week_start}`}>
    <header className="flex flex-wrap items-center justify-between gap-2">
      <div>
        <h3 className="font-display text-lg font-semibold text-[#45303F]">
          Báo cáo tuần {formatDate(report.week_start)} – {formatDate(report.week_end)}
          {report.learner_name ? ` · ${report.learner_name}` : ''}
        </h3>
        <p className="text-xs text-[#75606F]">
          Tạo lúc {formatTime(report.generated_at)} · {STATUS_LABELS[report.status]}
        </p>
      </div>
      {report.overall !== null && (
        <div className="rounded-xl border border-[#F3E3E3] bg-[#FFF5F8] px-3 py-2 text-sm text-[#45303F]">
          Tổng quan ước lượng <span className="text-lg font-bold tabular-nums">{formatBand(report.overall)}</span>
          <span className="block text-xs text-[#75606F]">Trung bình điểm hiện có của 4 kỹ năng · AI ước lượng</span>
        </div>
      )}
    </header>
    <Disclaimer text={report.disclaimer} />
    {report.message && (
      <p role="status" className="rounded-xl border border-[#F3E3E3] bg-[#FFF5F8] px-3 py-2 text-sm text-[#45303F]">
        {report.message}
      </p>
    )}

    <Section title="Band theo tuần từng kỹ năng">
      <TimelineChart timeline={report.timeline} />
    </Section>

    <Section title="Điểm trong tuần">
      {report.this_week.length === 0 ? (
        <p className="text-sm text-[#75606F]">Không có bài chấm nào trong tuần này.</p>
      ) : (
        <ul className="divide-y divide-[#F3E3E3]">
          {report.this_week.map((line) => (
            <li key={line.record_id} className="flex flex-wrap items-center justify-between gap-2 py-2 text-sm">
              <span className="text-[#45303F]">
                <span className="font-semibold">{SKILL_NAMES[line.skill]}</span>
                {line.task ? ` · ${taskLabel(line.task)}` : ''}
                <span className="block text-xs text-[#75606F]">{formatTime(line.created_at)}</span>
              </span>
              <span className="flex flex-col items-end gap-1">
                <BandChip band={line.visible_band} source={line.band_source} />
                {line.teacher_note && <span className="max-w-xs text-right text-xs text-[#75606F]">Giáo viên: {line.teacher_note}</span>}
              </span>
            </li>
          ))}
        </ul>
      )}
      {report.pending_count > 0 && (
        <p className="text-sm text-[#75606F]">{report.pending_count} điểm đang chờ giáo viên duyệt nên chưa hiện band.</p>
      )}
    </Section>

    <Section title="Điểm yếu nổi bật (4 tuần gần nhất)">
      {report.weaknesses.length === 0 ? (
        <p className="text-sm text-[#75606F]">Chưa ghi nhận điểm yếu lặp lại.</p>
      ) : (
        <ol className="list-decimal space-y-1 pl-5 text-sm text-[#45303F]">
          {report.weaknesses.map((w) => (
            <li key={w.code}>
              {w.description} <span className="text-xs tabular-nums text-[#75606F]">({w.count} lần)</span>
            </li>
          ))}
        </ol>
      )}
    </Section>

    <Section title="Mức hoàn thành kế hoạch tuần">
      {report.plan_completion === null ? (
        <p className="text-sm text-[#75606F]">Chưa có mục tiêu tuần nên không tính mức hoàn thành.</p>
      ) : (
        <div className="space-y-2">
          {report.plan_completion.items.map((item) => (
            <div key={item.key}>
              <div className="flex justify-between text-sm text-[#45303F]">
                <span>{item.label}</span>
                <span className="tabular-nums">
                  {item.done}/{item.target} · {item.percent ?? 0}%
                </span>
              </div>
              <div className="h-2 overflow-hidden rounded-full bg-[#F3E3E3]" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={item.percent ?? 0} aria-label={item.label}>
                <div className="h-full rounded-full bg-[#C73C78]" style={{ width: `${item.percent ?? 0}%` }} />
              </div>
            </div>
          ))}
          <p className="text-sm font-semibold text-[#45303F]">Tổng: {report.plan_completion.overall_percent ?? 0}%</p>
        </div>
      )}
    </Section>

    <Section title="Đề xuất cho tuần sau">
      <ul className="list-disc space-y-1 pl-5 text-sm text-[#45303F]">
        {report.suggestions.map((s) => (
          <li key={s}>{s}</li>
        ))}
      </ul>
      <p className="text-xs text-[#75606F]">
        {report.suggestion_source === 'model' ? 'Lời văn do AI viết; số liệu đã được hệ thống kiểm tra.' : 'Đề xuất theo quy tắc cố định (không dùng AI).'}
      </p>
    </Section>
  </article>
);
