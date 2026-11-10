import type { TraceEvent } from '../types';

const text = (v: unknown): string => (typeof v === 'string' && v ? v : '…');

const num = (v: unknown): number => (typeof v === 'number' ? v : 0);

const VERDICTS: Record<string, string> = {
  natural: 'tự nhiên',
  awkward: 'chưa tự nhiên',
  wrong_meaning: 'sai nghĩa',
};

const LABELS: Record<string, (e: TraceEvent) => string> = {
  run_started: () => 'Bắt đầu xử lý',
  node_started: (e) => `Bước: ${text(e.node)}`,
  model_started: (e) => (typeof e.model === 'string' && e.model ? `Đang gọi model ${e.model}` : 'Đang gọi model'),
  model_completed: () => 'Đã nhận phản hồi model',
  tool_started: (e) => `Gọi tool: ${text(e.tool)}`,
  tool_completed: (e) => `Tool hoàn tất: ${text(e.tool)}`,
  tool_failed: (e) => `Tool báo lỗi: ${text(e.tool)}`,
  skill_loaded: (e) => `Đã đọc skill ${text(e.skill)}`,
  schema_repair: () => 'Đang sửa đầu ra theo schema',
  final_validated: () => 'Đã kiểm tra kết quả',
  run_completed: () => 'Đã lưu phiên',
  run_failed: () => 'Bước agent thất bại',
  guardrail: () => 'Đã áp dụng quy tắc của phiên thi',
  adaptive_question_plan: () => 'Đang chọn cách hỏi tiếp theo từ nội dung bạn đã trả lời',
  model_error: () => 'Model báo lỗi',
  tool_error: (e) => `Tool báo lỗi: ${text(e.tool)}`,
  sentence_judged: (e) => `Đã chấm nghĩa câu: ${VERDICTS[String(e.verdict)] ?? '…'}`,
  sentence_judge_unavailable: () => 'Không chấm được nghĩa câu bằng model, dùng quy tắc',
  topic_suggested: (e) =>
    `Đã gợi ý ${num(e.kept)} từ theo chủ đề (${num(e.already_added)} từ đã có trong bộ thẻ)`,
  duplicate_detected: () => 'Từ đã có trong bộ thẻ, không tạo thẻ mới',
  semantic_question_review: () => 'Đã kiểm tra câu hỏi có lặp ý trước đó không',
};

export function eventLabel(e: TraceEvent): string {
  const fn = LABELS[e.event];
  return fn ? fn(e) : e.event;
}

/** Event names the agent normally emits; shown as "expected" while a step is running. */
export const EXPECTED_EVENTS_MODEL_STEP = [
  'run_started',
  'skill_loaded',
  'adaptive_question_plan',
  'model_started',
  'model_completed',
  'final_validated',
  'run_completed',
];
export const EXPECTED_EVENTS_PLAIN_STEP = ['run_started', 'node_started', 'run_completed'];

export const expectedLabels = (names: string[]): string[] =>
  names.map((event) => eventLabel({ event, timestamp: 0 }));
