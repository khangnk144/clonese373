// Types for UC-01, UC-02, UC-06, UC-07, UC-09, UC-10

export type UsecaseId =
  | 'home'
  | 'uc03-speaking'
  | 'uc01-placement'
  | 'uc02-writing'
  | 'uc06-srs'
  | 'uc09-longtest'
  | 'uc10-reports'
  | 'ops-dashboard';

export type SkillName = 'listening' | 'reading' | 'writing' | 'speaking';

// UC-01 types live in ./placement (re-exported here so existing imports keep working)
export * from './placement';

// UC-02 types live in ./writing (re-exported here so existing imports keep working)
export * from './writing';
import type { BandReview, TraceEvent } from './index';
import type { WritingAssessment, WritingCriterionId, WritingTaskType } from './writing';

// UC-06
export interface SRSCard {
  id: string;
  word: string;
  phonetic?: string;
  meaning: string;
  collocation: string;
  example_sentence: string;
  source: 'writing_error' | 'speaking_error' | 'topic_lexis';
  interval_days: number;
  ease_factor: number;
  repetition: number;
  next_due: string;
  last_grade?: number;
}

export interface SRSStats {
  total_cards: number;
  due_today: number;
  mastered: number;
  retention_rate: number;
}

// UC-07
export interface ExaminerScore {
  examiner_id: 'examiner_a' | 'examiner_b';
  examiner_name: string;
  persona: string;
  model: string;
  overall_band: number;
  criteria: {
    task_response: number;
    coherence_cohesion: number;
    lexical_resource: number;
    grammar_accuracy: number;
  };
  key_evidence: string;
  rationale: string;
}

export interface ModeratorResolution {
  called: boolean;
  trigger_reason?: string;
  moderator_name: string;
  final_overall_band: number;
  final_criteria: {
    task_response: number;
    coherence_cohesion: number;
    lexical_resource: number;
    grammar_accuracy: number;
  };
  reconciliation_rationale: string;
  escalated_to_teacher: boolean;
  benchmark_mae_single: number;
  benchmark_mae_panel: number;
}

export interface CoordinationTraceEvent {
  step: number;
  actor: string;
  action: string;
  details: string;
  timestamp: string;
}

// UC-07 (mirrors agent/panel/models.py; the UI never derives bands, the diff or the final)
export type PanelStatus = 'consensus' | 'moderated' | 'escalated_to_teacher' | 'failed';
export type PanelEscalationCode =
  | 'moderator_requested'
  | 'off_topic_disagreement'
  | 'moderator_invalid'
  | 'possible_manipulation';

export interface PanelUsage {
  calls: number;
  prompt_tokens: number | null;
  completion_tokens: number | null;
  cost_usd: number | null;
  latency_ms: number;
}

export interface PanelExaminerResult {
  examiner_id: 'A' | 'B';
  role: string;
  model: string;
  prompt_version: string;
  input_sha256: string;
  user_input_sha256: string;
  run_id: string;
  overall_band: number | null; // null while the score awaits teacher review
  criteria_bands: Record<string, number>;
  off_topic_signal: boolean;
  usage: PanelUsage;
  /** WritingAssessment without `essay`: evidence offsets refer to PanelRun.essay. */
  assessment: Omit<WritingAssessment, 'essay'>;
}

export interface PanelDisagreement {
  overall_diff: number;
  max_criterion_diff: number;
  criterion_diffs: Record<string, number>;
  off_topic_disagreement: boolean;
  triggered: boolean;
  reasons: string[];
}

export interface PanelModeratorCriterion {
  criterion: WritingCriterionId;
  band: number;
  out_of_range_justification: string | null;
}

export interface PanelCitation {
  examiner: 'A' | 'B';
  criterion: WritingCriterionId;
  evidence_index: number;
  quote: string;
  start_char: number;
  end_char: number;
}

export interface PanelModeratorOutput {
  decision: 'resolved' | 'escalate_to_teacher';
  valid: boolean;
  rationale: string | null;
  escalate_reason: string | null;
  criteria: PanelModeratorCriterion[];
  citations: PanelCitation[];
  out_of_range: string[];
  final_bands: Record<string, number> | null;
  final_overall: number | null;
  repairs: number;
  model: string;
  prompt_version: string;
  run_id: string;
  usage: PanelUsage;
  validation_error: string | null;
}

export interface PanelProvisionalScores {
  overall_band: number;
  criteria: Record<string, number>;
}

export interface PanelResult {
  run_id: string;
  item_id: string;
  task_type: WritingTaskType;
  status: PanelStatus;
  examiners: PanelExaminerResult[];
  disagreement: PanelDisagreement | null;
  moderator_called: boolean;
  moderator: PanelModeratorOutput | null;
  final_bands: Record<string, number> | null;
  final_overall: number | null;
  final_source: 'consensus_mean' | 'moderator' | null;
  band_review?: BandReview;
  escalation: { code: PanelEscalationCode; detail: string } | null;
  provisional: {
    label: string;
    examiner_a: PanelProvisionalScores;
    examiner_b: PanelProvisionalScores;
    moderator: PanelProvisionalScores | null;
  } | null;
  needs_teacher_review: boolean;
  flags: string[];
  cost: {
    calls: number;
    prompt_tokens: number | null;
    completion_tokens: number | null;
    estimated_usd: number | null;
    wall_ms: number;
    per_call: Record<string, PanelUsage>;
  } | null;
  disclaimer: string;
  error: string | null;
}

export interface PanelRun {
  run_id: string;
  item_id: string;
  bank_item: Record<string, unknown>;
  bank_version: string;
  essay: string;
  from_attempt_id: string | null;
  status: 'pending' | PanelStatus;
  created_at: number;
  checks: Record<string, unknown> | null;
  result: PanelResult | null;
  error: string | null;
}

export interface PanelRunResult {
  run: PanelRun;
  events: TraceEvent[];
}

// UC-09
export type LongTestSection = 'listening' | 'reading' | 'writing' | 'speaking';

export interface LongTestState {
  session_id: string;
  current_section: LongTestSection;
  completed_sections: LongTestSection[];
  time_remaining_seconds: Record<LongTestSection, number>;
  answers: Record<string, string>;
  writing_draft: string;
  is_paused: boolean;
  last_checkpoint: string;
  pending_grading: boolean;
  compaction_summary?: {
    objective: string;
    constraints: string;
    completed: string;
    current_state: string;
    risks_next_steps: string;
  };
}

// UC-10
export type UserRole = 'student' | 'teacher' | 'reporting_agent';

export interface PendingScoreItem {
  id: string;
  student_id: string;
  student_name: string;
  test_type: 'Writing Task 2' | 'Speaking Full' | 'Moderator Escalated';
  ai_estimated_band: number;
  teacher_approved_band: number | null;
  status: 'pending' | 'approved' | 'modified' | 'rejected';
  date: string;
  notes?: string;
  needs_review_reason: string;
}

export interface AuditLogEntry {
  id: string;
  timestamp: string;
  actor: string;
  role: UserRole;
  action: string;
  target_id: string;
  old_value: string;
  new_value: string;
}

export interface WeeklyProgressData {
  week: string;
  listening: number;
  reading: number;
  writing: number;
  speaking: number;
  overall: number;
}
