import React, { useCallback, useEffect, useState } from 'react';
import { getDashboard, type Dashboard } from '../../services/dashboard-api';

const num = (n: number | null) => (n === null ? '–' : n.toLocaleString('vi-VN'));
const seconds = (ms: number | null) => (ms === null ? '–' : `${(ms / 1000).toLocaleString('vi-VN', { maximumFractionDigits: 1 })} giây`);
const STATUS = { success: 'Thành công', failed: 'Lỗi', unfinished: 'Dở dang' } as const;
const CARD = 'rounded-2xl border border-[#F3E3E3] bg-white p-4';

const Metric: React.FC<{ title: string; value: string; detail: string; meaning: string }> = ({ title, value, detail, meaning }) => (
  <section className={CARD}>
    <h3 className="text-sm font-semibold text-[#45303F]">{title}</h3>
    <p className="mt-2 text-2xl font-bold tabular-nums text-[#45303F]">{value}</p>
    <p className="mt-1 text-sm text-[#45303F]">{detail}</p>
    <p className="mt-2 text-xs text-[#75606F]">{meaning}</p>
  </section>
);

const Table: React.FC<{ title: string; head: string[]; rows: (string | number)[][]; empty: string }> = ({ title, head, rows, empty }) => (
  <section className={`${CARD} overflow-x-auto`}>
    <h3 className="mb-2 text-sm font-semibold text-[#45303F]">{title}</h3>
    {rows.length === 0 ? (
      <p className="text-sm text-[#75606F]">{empty}</p>
    ) : (
      <table className="w-full text-left text-sm text-[#45303F]">
        <thead>
          <tr>{head.map((h) => <th key={h} className="py-1.5 pr-3 text-xs font-medium text-[#75606F]">{h}</th>)}</tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={i} className="border-t border-[#F3E3E3]">
              {row.map((cell, j) => <td key={j} className="py-1.5 pr-3 tabular-nums">{cell}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    )}
  </section>
);

/** Operations page for teachers: five metrics, all computed by the server. */
export const OpsDashboard: React.FC = () => {
  const [data, setData] = useState<Dashboard | null>(null);
  const [error, setError] = useState('');

  const load = useCallback(() => {
    setError('');
    getDashboard().then(setData).catch((e: Error) => setError(e.message));
  }, []);
  useEffect(load, [load]);

  const rate = data?.runs.success_rate;
  return (
    <div className="mx-auto max-w-5xl space-y-4 p-4">
      <div className="flex items-center justify-between gap-3">
        <h2 className="text-xl font-bold text-[#45303F]">Dashboard vận hành</h2>
        <button type="button" onClick={load} className="rounded-lg border border-[#F3E3E3] bg-white px-3 py-1.5 text-sm text-[#45303F]">
          Tải lại
        </button>
      </div>
      <p className="text-sm text-[#75606F]">Số liệu của toàn hệ thống (mọi lớp, mọi người dùng), không chỉ lớp bạn phụ trách.</p>
      {error && <p role="alert" className="text-sm text-rose-700">{error}</p>}
      {!data && !error && <p className="text-sm text-[#75606F]">Đang tải…</p>}
      {data && (
        <>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <Metric
              title="Số lượt chạy, tỷ lệ thành công"
              value={`${num(data.runs.total)} lượt`}
              detail={`${rate === null || rate === undefined ? '–' : `${Math.round(rate * 100)}%`} thành công · ${data.runs.failed} lỗi · ${data.runs.unfinished} dở dang`}
              meaning="Agent hoàn thành tác vụ hay không"
            />
            <Metric
              title="Chi phí token mỗi lượt"
              value={`${num(data.tokens.average)} token`}
              detail={`Tổng ${num(data.tokens.total)} token · ${data.tokens.cost_usd === null ? 'chưa cấu hình đơn giá' : `${data.tokens.cost_usd.toFixed(4)} USD`}`}
              meaning="Phát hiện vòng lặp vượt ngân sách"
            />
            <Metric
              title="Latency p95"
              value={seconds(data.latency.p95_ms)}
              detail={`p50: ${seconds(data.latency.p50_ms)} · ${data.latency.measured_runs} lượt đo`}
              meaning="Thời gian chờ model của người dùng"
            />
            <Metric
              title="Bị chặn, chờ duyệt"
              value={`${data.control.reviews.pending} chờ duyệt`}
              detail={`${data.control.access_denied} lần từ chối quyền · ${data.control.guardrail} lần guardrail chặn · ${data.control.reviews.done} điểm đã duyệt`}
              meaning="Lớp kiểm soát có hoạt động không"
            />
          </div>
          <Table
            title="Tool lỗi nhiều nhất (ưu tiên sửa)"
            head={['Tool', 'Loại lỗi', 'Số lần']}
            rows={data.tool_errors.map((t) => [t.tool, t.error_type, t.count])}
            empty="Chưa có tool nào lỗi."
          />
          <Table
            title="Lượt tốn token nhất"
            head={['Lượt', 'Trạng thái', 'Số lần gọi model', 'Token', 'Thời gian']}
            rows={data.tokens.top_runs.map((r) => [r.run_id.slice(-8), STATUS[r.status], r.model_calls, num(r.tokens), seconds(r.latency_ms)])}
            empty="Chưa có lượt chạy nào."
          />
        </>
      )}
    </div>
  );
};
