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
  teacher_approved: 'GV đã duyệt',
  teacher_adjusted: 'GV đã sửa',
  pending_review: 'Đang chờ duyệt',
  rejected: 'Bị từ chối',
};

export const SOURCE_STYLE: Record<BandSource, string> = {
  ai_estimate: 'bg-[#EEF4FF] text-[#2A4F9E] border-[#C9DBFF]',
  teacher_approved: 'bg-[#E8F7EF] text-[#1B6B44] border-[#BFE6CF]',
  teacher_adjusted: 'bg-[#FFF4DD] text-[#8A5A00] border-[#F2D9A0]',
  pending_review: 'bg-[#F3F0F5] text-[#6B5A75] border-[#DDD3E3]',
  rejected: 'bg-[#FFE9EC] text-[#A12B3F] border-[#F5BFC8]',
};

export const REASON_LABELS: Record<ReviewReason, string> = {
  moderator_escalated: 'Moderator chuyển lên giáo viên',
  jump_vs_previous: 'Điểm tăng/giảm đột biến so với lần trước',
  integrity_flag: 'Bài có cờ toàn vẹn',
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

export function formatBand(band: number | null | undefined): string {
  return band === null || band === undefined ? '—' : band.toFixed(1);
}

export function formatDate(week: string): string {
  const [y, m, d] = week.split('-');
  return y && m && d ? `${d}/${m}` : week;
}

export function formatTime(epochSeconds: number): string {
  return new Date(epochSeconds * 1000).toLocaleString('vi-VN');
}

/** Monday (YYYY-MM-DD) of the week containing today, in local time. */
export function currentWeekStart(now: Date = new Date()): string {
  const day = (now.getDay() + 6) % 7;
  const monday = new Date(now.getFullYear(), now.getMonth(), now.getDate() - day);
  const mm = String(monday.getMonth() + 1).padStart(2, '0');
  const dd = String(monday.getDate()).padStart(2, '0');
  return `${monday.getFullYear()}-${mm}-${dd}`;
}
