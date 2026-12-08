import { ApiError } from '../../services/api-client';
import type {
  PlacementConfidence,
  PlacementDecision,
  PlacementSkill,
  PlacementStepStatus,
  PlacementStopReason,
} from '../../types/placement';

export const SKILL_LABEL: Record<PlacementSkill, string> = {
  reading: 'Reading',
  listening: 'Listening',
  writing: 'Writing',
  speaking: 'Speaking',
};

export const skillLabel = (s: string): string => SKILL_LABEL[s as PlacementSkill] ?? s;

const LEVEL_LABEL: Record<string, string> = { low: 'Dễ', mid: 'Trung bình', high: 'Khó' };
export const levelLabel = (l: string | null): string => (l ? (LEVEL_LABEL[l] ?? l) : '—');

export const CONFIDENCE_LABEL: Record<PlacementConfidence, string> = {
  low: 'Thấp',
  medium: 'Trung bình',
  high: 'Cao',
};

export const DECISION_LABEL: Record<PlacementDecision, string> = {
  up: 'tăng mức',
  down: 'giảm mức',
  stay: 'giữ mức',
  stop: 'dừng',
};

export const STOP_REASON_LABEL: Record<PlacementStopReason, string> = {
  converged: 'kết quả ổn định',
  skill_quota_reached: 'đủ số cụm tối đa của kỹ năng',
  total_cap_reached: 'đạt giới hạn câu Reading + Listening',
  level_exhausted: 'hết câu hỏi ở mức này',
  insufficient_answers: 'chưa đủ câu trả lời',
  learner_submitted: 'bạn kết thúc phần này sớm',
};

export const STEP_LABEL: Record<string, string> = {
  score_objective: 'Đối chiếu đáp án Reading và Listening',
  estimate_writing: 'Đánh giá bài Writing đã nộp',
  estimate_speaking: 'Đánh giá câu trả lời Speaking đã nộp',
  validate_result: 'Tổng hợp và kiểm tra kết quả',
};
export const DEFAULT_STEPS = Object.keys(STEP_LABEL).map((step) => ({ step, status: 'pending' as PlacementStepStatus }));

export const FOCUS_ADVICE: Record<PlacementSkill, string> = {
  reading: 'Luyện đọc hiểu theo từng dạng câu hỏi và quản lý thời gian khi đọc passage dài.',
  listening: 'Luyện nghe có chủ đích: nghe lại đoạn khó và chú ý số liệu, tên riêng, từ khoá.',
  writing: 'Luyện viết đoạn Task 2 ngắn: nêu quan điểm rõ, triển khai ý và kiểm tra lỗi ngữ pháp.',
  speaking: 'Luyện trả lời Part 1 đầy đủ ý: mở rộng câu trả lời bằng lý do và ví dụ ngắn.',
};

export const QUESTION_INSTRUCTION = {
  multiple_choice: 'Choose the correct answer.',
  true_false_not_given: 'Choose TRUE, FALSE or NOT GIVEN.',
  yes_no_not_given: 'Choose YES, NO or NOT GIVEN.',
  short_answer: 'Write your answer using the word limit shown.',
} as const;

export const PENDING_LABEL: Record<string, string> = {
  starting: 'Đang chuẩn bị bài kiểm tra…',
  saving: 'Đang lưu câu trả lời…',
  scoring_cluster: 'Đang phân tích câu trả lời và điều chỉnh độ khó…',
  submitting: 'Đang lưu phần đã nộp…',
  finalizing: 'Đang tổng hợp kết quả…',
  cancelling: 'Đang hủy bài kiểm tra…',
};

const CODE_MESSAGE: Record<string, string> = {
  invalid_request: 'Dữ liệu gửi lên không hợp lệ.',
  invalid_answer: 'Câu trả lời chưa hợp lệ. Hãy kiểm tra lại rồi gửi lại.',
  item_not_current: 'Câu hỏi đã thay đổi, đã đồng bộ lại với máy chủ.',
  wrong_phase: 'Thao tác này không còn phù hợp với phần đang làm, đã đồng bộ lại với máy chủ.',
  attempt_closed: 'Bài kiểm tra này đã kết thúc.',
  attempt_busy: 'Máy chủ đang xử lý thao tác trước đó. Hãy thử lại sau giây lát.',
  request_id_reused: 'Yêu cầu bị trùng. Hãy thử lại thao tác.',
  attempt_not_found: 'Không tìm thấy bài kiểm tra này.',
  confirmation_required: 'Cần xác nhận trước khi thực hiện thao tác này.',
  section_locked: 'Phần này đã được nộp và không thể mở lại.',
  active_attempt_exists: 'Bạn đang có một bài kiểm tra chưa hoàn thành.',
  estimator_failed: 'Không tổng hợp được kết quả sau các lần tự sửa. Bài làm của bạn vẫn được giữ.',
  model_error: 'Mô hình ngôn ngữ gặp lỗi khi đánh giá. Bài làm của bạn vẫn được giữ.',
  result_invalid: 'Kết quả tổng hợp không qua bước kiểm tra. Bài làm của bạn vẫn được giữ.',
  model_not_configured: 'Máy chủ chưa cấu hình mô hình ngôn ngữ để đánh giá Writing/Speaking.',
  attempt_in_progress: 'Chưa xem được chi tiết khi bài còn đang làm.',
  placement_bank_insufficient: 'Ngân hàng đề chưa đủ câu hỏi có gắn độ khó để chạy bài kiểm tra đầu vào.',
  placement_bank_invalid: 'Ngân hàng đề có dữ liệu độ khó không hợp lệ.',
};

/** Codes where the server state differs from what the screen shows: re-read it instead of retrying. */
export const RESYNC_CODES = new Set(['item_not_current', 'wrong_phase', 'attempt_closed', 'section_locked']);

export interface DescribedError {
  message: string;
  retryable: boolean;
}

export function describeError(e: unknown): DescribedError {
  if (!(e instanceof ApiError)) return { message: 'Có lỗi không xác định. Hãy thử lại.', retryable: true };
  const mapped = e.code ? CODE_MESSAGE[e.code] : undefined;
  const retryable = e.status === 0 || e.status >= 500 || e.code === 'attempt_busy';
  if (e.status === 0) return { message: e.detail, retryable };
  if (mapped) return { message: mapped, retryable };
  if (e.status === 400 && !e.code) return { message: CODE_MESSAGE.invalid_request, retryable: false };
  return { message: e.detail, retryable };
}

/** Whitespace tokens containing at least one letter or digit; a guide only, the server count is authoritative. */
export function countWords(text: string): number {
  return text.split(/\s+/).filter((t) => /[\p{L}\p{N}]/u.test(t)).length;
}

export const fmtBand = (n: number | null | undefined): string => (n == null ? '—' : n.toFixed(1));

export function fmtClock(totalSeconds: number): string {
  const s = Math.max(0, Math.floor(totalSeconds));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
}
