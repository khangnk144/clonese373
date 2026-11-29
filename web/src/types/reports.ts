/** UC-10 types: weekly progress reports, review queue, audit log, assistant. Mirror api/report_routes.py. */
import type { BandSource } from '../services/auth-api';

export type { BandSource };
export type SkillId = 'listening' | 'reading' | 'writing' | 'speaking';
export type ReportStatus = 'processing' | 'awaiting_review' | 'ready' | 'published' | 'failed' | 'empty_week';
export type ReviewDecision = 'approve' | 'adjust' | 'reject';
export type ReviewReason = 'moderator_escalated' | 'jump_vs_previous' | 'integrity_flag' | 'low_confidence';

export interface TimelinePoint {
  week_start: string;
  /** null = no visible band that week: drawn as a gap, never interpolated. */
  band: number | null;
  n: number;
  n_pending: number;
  sources: Partial<Record<BandSource, number>>;
}

export interface ReportLine {
  record_id: string;
  skill: SkillId;
  uc: string;
  task: string | null;
  created_at: number;
  visible_band: number | null;
  band_source: BandSource;
  label: string;
  review_status: string;
  teacher_note: string | null;
}

export interface WeaknessItem {
  code: string;
  description: string;
  count: number;
}

export interface PlanItem {
  key: string;
  label: string;
  done: number;
  target: number;
  percent: number | null;
}

export interface ProgressReport {
  report_id: string;
  learner_id: string;
  learner_name: string | null;
  class_id: string | null;
  week_start: string;
  week_end: string;
  generated_at: number;
  timeline: Record<SkillId, TimelinePoint[]>;
  this_week: ReportLine[];
  weaknesses: WeaknessItem[];
  plan_completion: { items: PlanItem[]; overall_percent: number | null } | null;
  overall: number | null;
  overall_inputs: Record<string, number>;
  suggestions: string[];
  suggestion_source: 'model' | 'template';
  pending_count: number;
  rejected_count: number;
  status: ReportStatus;
  message: string | null;
  disclaimer: string;
}

export interface ReportSummary {
  report_id: string;
  learner_id: string;
  class_id: string | null;
  week_start: string;
  week_end: string | null;
  status: ReportStatus;
  status_label: string;
  overall: number | null;
  pending_count: number | null;
  created_at: number;
  published_at: number | null;
  published_by: string | null;
}

export interface StoredReport extends ReportSummary {
  report: ProgressReport | null;
  info?: { pending_ids?: string[]; mismatches?: string[] };
  estimate_disclaimer: string;
}

export interface TeacherRecord {
  record_id: string;
  learner_id: string;
  learner_name: string | null;
  class_id?: string | null;
  skill: SkillId;
  uc: string;
  task: string | null;
  attempt_ref: string;
  created_at: number;
  ai_band: number;
  criteria: Record<string, number | null> | null;
  flags: string[];
  confidence: 'low' | 'medium' | 'high' | null;
  review_status: string;
  review_reason: ReviewReason | null;
  reason_label: string | null;
  previous_visible_band: number | null;
  visible_band: number | null;
  band_source: BandSource;
  label: string;
  teacher_band: number | null;
  teacher_note: string | null;
}

export interface ReviewQueue {
  estimate_disclaimer: string;
  count: number;
  reviews: TeacherRecord[];
}

export interface ClassLearner {
  learner_id: string;
  display_name: string;
  pending_count: number;
  latest_report: { report_id: string; week_start: string; status: ReportStatus; status_label: string } | null;
}

export interface ClassOverview {
  class_id: string;
  name: string;
  pending_count: number;
  learners: ClassLearner[];
}

export interface TeacherWeekView {
  estimate_disclaimer: string;
  learner: { learner_id: string; display_name: string; class_id: string | null };
  week_start: string;
  report: StoredReport | null;
  records: TeacherRecord[];
  reports: ReportSummary[];
}

export interface ReviewResult {
  record: TeacherRecord;
  old: { review_status: string; visible_band: number | null };
  new: { review_status: string; visible_band: number | null };
  reports_resumed: { report_id: string; status: ReportStatus; status_label: string }[];
  warning?: string;
}

export interface AuditEntryView {
  id: number;
  at: number;
  actor_id: string | null;
  actor_name: string | null;
  actor_role: string | null;
  action: string;
  action_label: string;
  target_learner_id: string | null;
  target_name: string | null;
  resource_kind: string | null;
  resource_id: string | null;
  old_value: unknown;
  new_value: unknown;
  outcome: string;
  reason: string | null;
}

export interface AssistantAnswer {
  answer: string;
  refused: boolean;
  code: string | null;
  reason: string | null;
  tool_calls: { name: string; outcome: string }[];
  model_calls: number;
  error: string | null;
  estimate_disclaimer: string;
}
