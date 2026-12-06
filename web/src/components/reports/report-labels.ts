import type { BandSource, ReportStatus, ReviewReason, SkillId } from '../../types/reports';

export const ESTIMATE_DISCLAIMER =
  'Điểm ước lượng do AI chấm, chỉ dùng để luyện tập, không thay thế điểm thi chính thức';

export const SKILL_NAMES: Record<SkillId, string> = {
  listening: 'Listening',
  reading: 'Reading',
  writing: 'Writing',
  speaking: 'Speaking',
};

export const SKILL_COLORS: Record<SkillId, string> = {
  listening: '#2F7FD8',
  reading: '#1E9E78',
  writing: '#E04A86',
  speaking: '#B8791B',
};

/** Short source labels shown on every band chip (acceptance criterion 2). */
export const SOURCE_SHORT: Record<BandSource, string> = {
  ai_estimate: 'AI ước lượng',
  teacher_approved: 'Giáo viên đã duyệt',
  teacher_adjusted: 'Giáo viên đã sửa điểm',
  pending_review: 'Đang chờ giáo viên duyệt',
  rejected: 'Giáo viên đã từ chối',
};

export const SOURCE_STYLE: Record<BandSource, string> = {
  ai_estimate: 'bg-[#FFF5F8] text-[#75606F] border-[#F3E3E3]',
  teacher_approved: 'bg-emerald-50 text-emerald-800 border-emerald-200',
  teacher_adjusted: 'bg-emerald-50 text-emerald-800 border-emerald-200',
  pending_review: 'bg-amber-50 text-amber-800 border-amber-200',
  rejected: 'bg-rose-50 text-rose-700 border-rose-200',
};

export const REASON_LABELS: Record<ReviewReason, string> = {
  moderator_escalated: 'Moderator chuyển lên giáo viên',
  jump_vs_previous: 'Điểm tăng/giảm đột biến so với lần trước',
  integrity_flag: 'Bài có dấu hiệu bất thường (lạc đề, nghi sao chép hoặc chèn lệnh)',
  low_confidence: 'Độ tin cậy của AI thấp',
};

export const STATUS_LABELS: Record<ReportStatus, string> = {
  processing: 'Đang xử lý',
  awaiting_review: 'Chờ giáo viên duyệt điểm',
  ready: 'Sẵn sàng xuất bản',
  published: 'Đã xuất bản',
  failed: 'Lỗi tạo báo cáo',
  empty_week: 'Tuần chưa có dữ liệu',
};

export const SKILL_ORDER: SkillId[] = ['listening', 'reading', 'writing', 'speaking'];

/** Gradebook `task` values (Writing task, Speaking mode, mock-exam section) in plain words. */
const TASK_LABELS: Record<string, string> = {
  task1: 'Task 1',
  task2: 'Task 2',
  full: 'Full Test',
  part1: 'Part 1',
  part2: 'Part 2',
  part3: 'Part 3',
  section: 'Bài thi thử',
};
export const taskLabel = (task: string): string => TASK_LABELS[task] ?? task;

/** Where a score came from, named like the menu entries. */
export const UC_LABELS: Record<string, string> = {
  uc01: 'Kiểm tra đầu vào',
  uc02: 'Luyện Writing',
  uc03: 'Luyện Speaking',
  uc07: 'Hội đồng chấm',
  uc09: 'Thi thử',
};

export const CONFIDENCE_LABELS: Record<string, string> = { low: 'thấp', medium: 'trung bình', high: 'cao' };

export const FLAG_LABELS: Record<string, string> = {
  under_length: 'thiếu độ dài',
  off_topic: 'có dấu hiệu lạc đề',
  possible_plagiarism: 'nghi trùng bài mẫu',
  injection_detected: 'có câu nhắm vào người chấm',
};

export function formatBand(band: number | null | undefined): string {
  return band === null || band === undefined ? '—' : band.toFixed(1);
}

export function formatDate(week: string): string {
  const [y, m, d] = week.split('-');
  return y && m && d ? `${d}/${m}` : week;
}

export function formatTime(epochSeconds: number): string {
  const d = new Date(epochSeconds * 1000);
  const p = (n: number) => String(n).padStart(2, '0');
  return `${p(d.getDate())}/${p(d.getMonth() + 1)}/${d.getFullYear()} ${p(d.getHours())}:${p(d.getMinutes())}`;
}

/** Monday (YYYY-MM-DD) of the week containing today, in local time. */
export function currentWeekStart(now: Date = new Date()): string {
  const day = (now.getDay() + 6) % 7;
  const monday = new Date(now.getFullYear(), now.getMonth(), now.getDate() - day);
  const mm = String(monday.getMonth() + 1).padStart(2, '0');
  const dd = String(monday.getDate()).padStart(2, '0');
  return `${monday.getFullYear()}-${mm}-${dd}`;
}
