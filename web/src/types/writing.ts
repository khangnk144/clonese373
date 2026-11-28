import type { BandReview, TraceEvent } from './index';

// UC-02 (mirrors agent/writing/models.py; the UI never derives bands, flags or offsets)
export type WritingTaskType = 'task1' | 'task2';
export type WritingCorrectionCategory = 'grammar' | 'lexis' | 'cohesion' | 'task';
/** none | suspected (one of code/model says off-topic) | confirmed (both do). */
export type WritingOffTopicLevel = 'none' | 'suspected' | 'confirmed';
export type WritingFlag = 'under_length' | 'off_topic' | 'possible_plagiarism' | 'injection_detected';
export type WritingCriterionId =
  | 'task_achievement'
  | 'task_response'
  | 'coherence_cohesion'
  | 'lexical_resource'
  | 'grammatical_range_accuracy';

export interface WritingChart {
  chart_type: 'line' | 'bar' | 'pie' | 'table';
  title: string;
  unit: string;
  columns: string[];
  rows: (string | number)[][];
}

/** GET /api/writing/bank (learner view, no key_features). */
export interface WritingItemView {
  item_id: string;
  task_type: WritingTaskType;
  question_type: string;
  topic: string;
  target_band?: [number, number] | null;
  prompt: string;
  charts?: WritingChart[] | null;
  data_note?: string | null;
  min_words: number;
  time_minutes: number;
  source?: string;
  license?: string;
  /** Either the status string or the bank's { status } object; normalised in the UI. */
  verification?: string | { status?: string | null } | null;
}

export interface WritingEvidence {
  quote: string;
  start_char: number; // Python code-point offsets into WritingAssessment.essay
  end_char: number;
}

export interface WritingCriterion {
  criterion: WritingCriterionId;
  band: number | null; // null while the score awaits teacher review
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
  item_id: string;
  word_count: number;
  criteria: WritingCriterion[];
  overall_band: number | null; // null while the score awaits teacher review
  band_review?: BandReview;
  corrections: WritingCorrection[];
  flags: WritingFlag[];
  plagiarism: { score: number; threshold: number; flagged: boolean; corpus_available: boolean };
  relevance: {
    similarity: number;
    keyword_coverage: number;
    code_off_topic: boolean;
    model_task_relevance: 'on_topic' | 'partially_off_topic' | 'off_topic';
    off_topic_level: WritingOffTopicLevel;
    off_topic: boolean;
  };
  disclaimer: string;
  run_id: string;
  prompt_version: string;
  descriptor_version: string;
  bank_provenance: { item_id: string; version: string; source: string; verification: string | null };
  essay: string; // stored essay (stripped + NFC): the only text the offsets are valid for
}

export interface WritingAttempt {
  attempt_id: string;
  item_id: string;
  bank_item: Record<string, unknown>;
  bank_version: string;
  essay: string;
  status: 'pending' | 'completed' | 'failed';
  created_at: number;
  checks: Record<string, unknown> | null;
  assessment: WritingAssessment | null;
  error: string | null;
  run_ids: string[];
}

export interface WritingAttemptResult {
  attempt: WritingAttempt;
  events: TraceEvent[];
}
