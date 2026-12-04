import type { TraceEvent } from '../types';
import type { PanelEscalationCode, PanelStatus } from '../types/usecases';

export const PANEL_STATUS_NAMES: Record<PanelStatus, string> = {
  consensus: 'Hai giám khảo đồng thuận',
  moderated: 'Moderator đã chốt điểm',
  escalated_to_teacher: 'Chuyển giáo viên duyệt',
  failed: 'Lượt chấm thất bại',
};

export const ESCALATION_NAMES: Record<PanelEscalationCode, string> = {
  moderator_requested: 'Moderator không đủ cơ sở để chốt điểm',
  off_topic_disagreement: 'Hai giám khảo mâu thuẫn về việc bài có lạc đề không',
  moderator_invalid: 'Moderator không trả được kết quả hợp lệ sau 2 lần sửa',
  possible_manipulation: 'Bài có lệnh nhắm vào moderator và điểm moderator trùng đúng lệnh đó',
};

/** Steps shown while a panel run is in progress (same order the server runs them). */
export const PANEL_STEPS = [
  'Code kiểm tra một lần: đếm từ, đạo văn, lạc đề, câu hướng tới người chấm',
  'Giám khảo A và B chấm độc lập (mỗi bên prompt, model riêng; không thấy kết quả của nhau)',
  'Code đo độ lệch và quyết định có gọi moderator không',
  'Moderator (nếu vượt ngưỡng) chốt điểm hoặc chuyển giáo viên',
];

const REASONS: Record<string, string> = {
  'overall_diff_over_0.5': 'điểm tổng lệch quá 0,5',
  'criterion_diff_at_least_1.0': 'một tiêu chí lệch từ 1,0 trở lên',
  within_threshold: 'trong ngưỡng',
};

export const reasonLabel = (reason: string): string =>
  reason
    .split(',')
    .map((r) => REASONS[r] ?? r)
    .join('; ');

const num = (v: unknown): string => (typeof v === 'number' ? String(v) : '…');
const str = (v: unknown): string => (typeof v === 'string' && v ? v : '…');

/** One Vietnamese line per coordination-trace event (metadata only, never essay text). */
export function panelEventLabel(e: TraceEvent): string {
  switch (e.event) {
    case 'panel_started':
      return 'Bắt đầu lượt chấm hội đồng';
    case 'checks_completed':
      return `Kiểm tra bằng code (một lần, dùng chung): ${num(e.word_count)} từ`;
    case 'examiner_started':
      return `Giám khảo ${str(e.examiner)} bắt đầu (${str(e.prompt_version)})`;
    case 'examiner_completed':
      return `Giám khảo ${str(e.examiner)} nộp điểm: overall ${num(e.overall)} (${num(e.latency_ms)} ms)`;
    case 'independence_verified':
      return 'Xác minh độc lập: cùng input do code dựng, không có output của bên kia trong input';
    case 'disagreement':
      return `Độ lệch: tổng ${num(e.overall_diff)}, tiêu chí lớn nhất ${num(e.max_criterion_diff)} → ${
        e.triggered ? 'vượt ngưỡng' : 'trong ngưỡng'
      }`;
    case 'moderator_called':
      return e.called
        ? `Gọi moderator (${reasonLabel(str(e.reason))})`
        : 'Không gọi moderator (trong ngưỡng)';
    case 'moderator_started':
      return `Moderator bắt đầu (${str(e.prompt_version)})`;
    case 'moderator_completed':
      return `Moderator ${e.valid ? 'xong' : 'không hợp lệ'}: ${str(e.decision)}, ${num(e.repairs)} lần sửa`;
    case 'escalated':
      return 'Chuyển giáo viên duyệt';
    case 'on_result_failed':
      return 'Ghi kết quả vào hồ sơ thất bại (kết quả chấm vẫn được lưu)';
    case 'panel_final':
      return `Kết thúc: ${str(e.status)}${typeof e.final_overall === 'number' ? `, overall ${e.final_overall}` : ', chưa có điểm cuối'}`;
    case 'panel_failed':
      return 'Lượt chấm thất bại (bài đã lưu)';
    default:
      return e.event;
  }
}
