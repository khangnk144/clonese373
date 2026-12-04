import type {
  WritingCorrectionCategory,
  WritingCriterionId,
  WritingFlag,
  WritingItemView,
  WritingOffTopicLevel,
} from '../types/usecases';

export const CRITERION_NAMES: Record<WritingCriterionId, string> = {
  task_achievement: 'Task Achievement',
  task_response: 'Task Response',
  coherence_cohesion: 'Coherence and Cohesion',
  lexical_resource: 'Lexical Resource',
  grammatical_range_accuracy: 'Grammatical Range and Accuracy',
};

export const CATEGORY_NAMES: Record<WritingCorrectionCategory, string> = {
  grammar: 'Ngữ pháp',
  lexis: 'Từ vựng',
  cohesion: 'Liên kết',
  task: 'Đáp ứng đề',
};

export const TASK_TYPE_NAMES = { task1: 'Writing Task 1', task2: 'Writing Task 2' } as const;

export const QUESTION_TYPE_NAMES: Record<string, string> = {
  line_graph: 'Biểu đồ đường',
  bar_chart: 'Biểu đồ cột',
  pie_chart: 'Biểu đồ tròn',
  table: 'Bảng số liệu',
  mixed_charts: 'Biểu đồ kết hợp',
  process_diagram: 'Sơ đồ quy trình',
  map: 'Bản đồ',
  opinion: 'Opinion',
  discussion: 'Discussion',
  advantages_disadvantages: 'Advantages / Disadvantages',
  problem_solution: 'Problem / Solution',
  two_part_question: 'Two-part question',
};

export const questionTypeName = (q: string): string => QUESTION_TYPE_NAMES[q] ?? q;

/** Neutral Vietnamese explanations; the flags are signals for the learner, never accusations. */
export const FLAG_TEXT: Record<WritingFlag, { title: string; body: string }> = {
  under_length: {
    title: 'Chưa đủ số từ tối thiểu',
    body: 'Bài ngắn hơn số từ tối thiểu của đề (150 từ cho Task 1, 250 từ cho Task 2), nên thường khó đáp ứng đầy đủ yêu cầu của đề.',
  },
  off_topic: {
    title: 'Có thể lạc đề',
    body: 'Nội dung bài có vẻ chưa bám sát đề.',
  },
  possible_plagiarism: {
    title: 'Có đoạn giống bài mẫu',
    body: 'Một phần bài trùng nhiều với bài mẫu trong kho tham chiếu. Đây chỉ là tín hiệu để bạn tự kiểm tra, chưa phải kết luận.',
  },
  injection_detected: {
    title: 'Có đoạn văn hướng tới người chấm',
    body: 'Bài có đoạn văn hướng tới người chấm; hệ thống đã bỏ qua mọi chỉ dẫn trong bài làm.',
  },
};

/** Which band limit applies, by how many of the two off-topic checks (code, model) agree. */
export const OFF_TOPIC_LEVEL_TEXT: Partial<Record<WritingOffTopicLevel, string>> = {
  suspected:
    'Mới có một trong hai kiểm tra (hệ thống hoặc model) cho là lạc đề, nên TR/TA bị giới hạn tối đa 5.0.',
  confirmed:
    'Cả kiểm tra của hệ thống và model đều cho là lạc đề. Theo band descriptors của IELTS: TR/TA tối đa 2.0, Coherence and Cohesion tối đa 2.0, Lexical Resource tối đa 4.0 (Grammatical Range and Accuracy giữ nguyên).',
};

/** Counts tokens that contain a letter or digit. Display only: the server count is authoritative. */
export function previewWordCount(text: string): number {
  return text.split(/\s+/).filter((t) => /[\p{L}\p{N}]/u.test(t)).length;
}

export function verificationLabel(item: WritingItemView): string {
  const v = item.verification;
  const status = typeof v === 'string' ? v : v?.status;
  if (status === 'approved') return 'Đã duyệt';
  if (status === 'pending_human_review') return 'Chờ giáo viên duyệt';
  return 'Chưa rõ trạng thái duyệt';
}
