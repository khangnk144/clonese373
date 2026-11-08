// Types for UC-01, UC-02, UC-06, UC-07, UC-09, UC-10

export type UsecaseId =
  | 'home'
  | 'uc03-speaking'
  | 'uc01-placement'
  | 'uc02-writing'
  | 'uc06-srs'
  | 'uc07-panel'
  | 'uc09-longtest'
  | 'uc10-reports';

export type SkillName = 'listening' | 'reading' | 'writing' | 'speaking';

// UC-01
export interface SkillPlacement {
  skill: SkillName;
  band_estimate: number;
  band_range: [number, number];
  confidence: 'low' | 'medium' | 'high';
  evidence: string;
}

export interface PlacementResult {
  skills: SkillPlacement[];
  overall_estimate: number;
  items_answered: number;
  path: string[]; // e.g. ["mid", "high", "high"]
  recommended_focus: string[];
  disclaimer: string;
}

// UC-02
export type WritingTaskType = 'task1' | 'task2';
export type WritingCorrectionCategory = 'grammar' | 'lexis' | 'cohesion' | 'task';
export type WritingFlag = 'under_length' | 'off_topic' | 'possible_plagiarism' | 'injection_detected';

export interface WritingEvidence {
  quote: string;
  start_char: number;
  end_char: number;
}

export interface WritingCriterion {
  criterion: 'Task Achievement' | 'Task Response' | 'Coherence and Cohesion' | 'Lexical Resource' | 'Grammatical Range and Accuracy';
  band: number;
  evidence: WritingEvidence[];
  descriptor_refs: string[];
  comment: string;
}

export interface WritingCorrection {
  original: string;
  suggestion: string;
  reason: string;
  category: WritingCorrectionCategory;
}

export interface WritingAssessment {
  task_type: WritingTaskType;
  word_count: number;
  criteria: WritingCriterion[];
  overall_band: number;
  corrections: WritingCorrection[];
  flags: WritingFlag[];
  disclaimer: string;
}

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
