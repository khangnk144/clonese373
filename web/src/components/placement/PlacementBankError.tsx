import React from 'react';
import { AlertTriangle, ArrowLeft } from 'lucide-react';
import type { PlacementBankReport } from '../../types/placement';
import { levelLabel, skillLabel } from './placementLabels';

interface Props {
  report: PlacementBankReport;
  onBack: () => void;
}

// Unknown reasons fall back to the raw code.
const REASON: Record<string, string> = {
  missing_audio_url: 'thiếu audio',
  missing_audio_file: 'thiếu file audio',
  difficulty_pending_review: 'nhãn độ khó chưa duyệt',
  pending_human_review: 'đề chưa duyệt',
  missing_source: 'thiếu nguồn',
  missing_license: 'thiếu giấy phép',
  unsupported_question_type: 'dạng câu chưa hỗ trợ',
};

/** Honest 503 screen: shows exactly what the server says the bank lacks. No sample data is substituted. */
export const PlacementBankError: React.FC<Props> = ({ report, onBack }) => {
  const mins = report.requirements?.min_items_per_level ?? {};
  const untagged = Object.entries(report.untagged);
  return (
    <div className="uc01-page">
      <section className="uc01-bank" role="alert">
        <header className="uc01-bank-head">
          <span className="uc01-warn-badge" aria-hidden="true">
            <AlertTriangle size={30} />
          </span>
          <h1 className="uc01-h2">Chưa thể bắt đầu bài kiểm tra đầu vào</h1>
          <p className="uc01-lead">{report.detail}</p>
        </header>

        <div className="uc01-bank-body">
          <p className="uc01-bank-callout">
            Ngân hàng đề chưa đủ câu hỏi đã gắn độ khó (Dễ / Trung bình / Khó). Hệ thống không dùng câu hỏi mẫu để thay thế. Hãy báo
            nhóm phụ trách bổ sung đề rồi thử lại.
          </p>

          {Object.keys(mins).length > 0 && (
            <p className="uc01-hint">
              Yêu cầu tối thiểu mỗi kỹ năng Reading/Listening:{' '}
              {Object.entries(mins)
                .map(([lvl, n]) => `${levelLabel(lvl)} ${n} câu`)
                .join(' · ')}
              .
            </p>
          )}

          {report.missing.length > 0 && (
            <div className="uc01-table-wrap">
              <table className="uc01-table">
                <caption>Phần còn thiếu</caption>
                <thead>
                  <tr>
                    <th scope="col">Kỹ năng</th>
                    <th scope="col">Mức</th>
                    <th scope="col" className="is-num">Cần</th>
                    <th scope="col" className="is-num">Hiện có</th>
                  </tr>
                </thead>
                <tbody>
                  {report.missing.map((m, i) => (
                    <tr key={i}>
                      <td>{skillLabel(m.skill)}</td>
                      <td>{levelLabel(m.difficulty)}</td>
                      <td className="is-num">{m.required}</td>
                      <td className={`is-num${m.available < m.required ? ' is-short' : ''}`}>{m.available}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {untagged.length > 0 && (
            <p className="uc01-hint">
              Chưa gắn độ khó: {untagged.map(([skill, n]) => `${skillLabel(skill)} ${n}`).join(' · ')}.
            </p>
          )}
          {report.excluded.length > 0 && (
            <p className="uc01-hint">
              Bị loại: {report.excluded.map((x) => `${x.stimulus_id} (${REASON[x.reason] ?? x.reason})`).join(', ')}.
            </p>
          )}
          {report.invalid.length > 0 && (
            <ul className="uc01-hint">
              {report.invalid.map((x, i) => (
                <li key={`${x.item_id ?? 'item'}-${i}`}>
                  {x.item_id ?? '(không rõ mã câu)'}: {REASON[x.reason] ?? x.reason}
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="uc01-bank-actions">
          <button type="button" className="uc01-btn uc01-btn-primary uc01-btn-lg" onClick={onBack}>
            <ArrowLeft size={18} aria-hidden="true" /> Quay lại trang giới thiệu
          </button>
        </div>
      </section>
    </div>
  );
};
