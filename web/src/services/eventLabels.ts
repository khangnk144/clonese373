import type { TraceEvent } from '../types';

const num = (v: unknown): number => (typeof v === 'number' ? v : 0);

const NODES: Record<string, string> = {
  model: 'Hỏi mô hình AI',
  tool: 'Dùng công cụ tra cứu',
  validate_final: 'Kiểm tra kết quả',
};

const TOOLS: Record<string, string> = {
  load_skill: 'nạp hướng dẫn chấm',
  retrieve_descriptors: 'tra cứu band descriptor',
  compute_band: 'tính band tổng',
};

const SKILLS: Record<string, string> = {
  'speaking-examiner': 'giám khảo Speaking',
  writing: 'chấm Writing',
  'vocab-coach': 'huấn luyện từ vựng',
};

const tool = (v: unknown): string => TOOLS[String(v)] ?? 'công cụ hỗ trợ';
const skill = (v: unknown): string => SKILLS[String(v)] ?? 'hướng dẫn chấm';

const VERDICTS: Record<string, string> = {
  natural: 'tự nhiên',
  awkward: 'chưa tự nhiên',
  wrong_meaning: 'sai nghĩa',
};

const LABELS: Record<string, (e: TraceEvent) => string> = {
  run_started: () => 'Bắt đầu xử lý',
  node_started: (e) => NODES[String(e.node)] ?? 'Đang xử lý',
  model_started: () => 'Đang chờ mô hình AI trả lời',
  model_completed: () => 'Đã nhận phản hồi từ mô hình AI',
  tool_started: (e) => `Dùng công cụ: ${tool(e.tool)}`,
  tool_completed: (e) => `Công cụ đã chạy xong: ${tool(e.tool)}`,
  tool_failed: (e) => `Công cụ báo lỗi: ${tool(e.tool)}`,
  skill_loaded: (e) => `Đã nạp hướng dẫn: ${skill(e.skill)}`,
  schema_repair: () => 'Đang sửa lại kết quả cho đúng định dạng',
  final_validated: () => 'Đã kiểm tra kết quả',
  run_completed: () => 'Đã lưu phiên',
  run_failed: () => 'Bước xử lý thất bại',
  guardrail: () => 'Đã áp dụng quy tắc của phiên thi',
  adaptive_question_plan: () => 'Đang chọn cách hỏi tiếp theo từ nội dung bạn đã trả lời',
  model_error: () => 'Mô hình AI báo lỗi',
  tool_error: (e) => `Công cụ báo lỗi: ${tool(e.tool)}`,
  sentence_judged: (e) => `Đã chấm nghĩa câu: ${VERDICTS[String(e.verdict)] ?? '…'}`,
  sentence_judge_unavailable: () => 'Không chấm được nghĩa câu bằng AI, dùng quy tắc cố định',
  topic_suggested: (e) =>
    `Đã gợi ý ${num(e.kept)} từ theo chủ đề (${num(e.already_added)} từ đã có trong bộ thẻ)`,
  duplicate_detected: () => 'Từ đã có trong bộ thẻ, không tạo thẻ mới',
  semantic_question_review: () => 'Đã kiểm tra câu hỏi có lặp ý trước đó không',
};

export function eventLabel(e: TraceEvent): string {
  const fn = LABELS[e.event];
  return fn ? fn(e) : 'Đang xử lý';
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
