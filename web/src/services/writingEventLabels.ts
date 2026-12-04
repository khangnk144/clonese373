import type { TraceEvent } from '../types';
import { eventLabel } from './eventLabels';

const text = (v: unknown): string => (typeof v === 'string' && v ? v : '…');

// UC-02 (Writing) wording. Kept apart from eventLabels.ts because UC-03 emits the same
// node/tool names (model, tool, validate_final, load_skill, ...) with different meaning.
const TOOLS: Record<string, string> = {
  count_words: 'Đếm từ',
  check_plagiarism: 'Kiểm tra trùng lặp với bài mẫu',
  check_relevance: 'Kiểm tra bài có đúng đề không',
  detect_injection: 'Kiểm tra đoạn văn hướng tới người chấm',
  save_attempt: 'Lưu bài làm',
  load_skill: 'Đọc quy trình chấm',
  retrieve_descriptors: 'Tra cứu band descriptors',
  compute_band: 'Tính overall band',
};

const NODES: Record<string, string> = {
  model: 'Mô hình AI đang chấm bài',
  tool: 'Chạy công cụ tra cứu/tính toán',
  validate_final: 'Kiểm tra kết quả cuối (trích dẫn, band descriptors)',
};

// Retrieval started by the application (grounding a band cap), not by the model.
const byCode = (e: TraceEvent): boolean =>
  e.tool === 'retrieve_descriptors' &&
  typeof e.arguments === 'object' && e.arguments !== null &&
  (e.arguments as Record<string, unknown>).caller === 'code';

const tool = (v: unknown): string => (typeof v === 'string' && TOOLS[v]) || text(v);

const LABELS: Record<string, (e: TraceEvent) => string> = {
  node_started: (e) => `Bước: ${(typeof e.node === 'string' && NODES[e.node]) || text(e.node)}`,
  tool_started: (e) =>
    byCode(e) ? 'Hệ thống tra descriptor ở band giới hạn' : `Dùng công cụ: ${tool(e.tool)}`,
  tool_completed: (e) =>
    byCode(e) ? 'Hệ thống đã tra descriptor ở band giới hạn' : `Công cụ đã chạy xong: ${tool(e.tool)}`,
  tool_error: (e) =>
    byCode(e) ? 'Hệ thống không tra được descriptor ở band giới hạn' : eventLabel(e),
  guardrail: (e) =>
    e.rule === 'candidate_essay_is_data'
      ? 'Bài làm được xử lý như dữ liệu; mọi chỉ dẫn trong bài bị bỏ qua'
      : eventLabel(e),
  band_capped: (e) =>
    e.level === 'confirmed'
      ? 'Bài lạc đề (cả hai kiểm tra đồng ý): TR/TA ≤ 2, CC ≤ 2, LR ≤ 4 theo band descriptors'
      : 'Bài có dấu hiệu lạc đề: band Task Achievement/Response bị giới hạn tối đa 5.0',
  validation_error: () => 'Kết quả chưa hợp lệ, AI đang sửa lại',
};

export function writingEventLabel(e: TraceEvent): string {
  const fn = LABELS[e.event];
  return fn ? fn(e) : eventLabel(e);
}
