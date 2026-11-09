import type { TraceEvent } from '../types';

const text = (v: unknown): string => (typeof v === 'string' && v ? v : '…');

const LABELS: Record<string, (e: TraceEvent) => string> = {
  run_started: () => 'Bắt đầu xử lý',
  node_started: (e) => `Bước: ${text(e.node)}`,
  model_started: () => 'Đang gọi Gemma UIT',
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
