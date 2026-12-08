// Types mirror docs/web-api.md. The UI never derives scores, questions or approvals itself.

export type Mode = 'full' | 'part1' | 'part2' | 'part3';
export type Part = 'part1' | 'part2_prepare' | 'part2' | 'part3' | 'assessment' | 'completed';
export type Verification = 'pending_human_review' | 'approved' | null;

export interface CueCard {
  prompt: string;
  bullets: string[];
}

export interface BankItemView {
  item_id: string;
  topic: string;
  part1_count: number;
  cue_card: CueCard;
  verification: Verification;
}

export interface AnswerView {
  turn_id: number;
  part: 1 | 2 | 3;
  question: string;
  text: string;
}

export interface PartCounts {
  '1': number;
  '2': number;
  '3': number;
}

export interface Evidence {
  turn_id: number;
  quote: string;
  start_char: number;
  end_char: number;
}

export type CriterionName =
  | 'fluency_coherence'
  | 'lexical_resource'
  | 'grammatical_range_accuracy'
  | 'pronunciation';

export interface CriterionResult {
  criterion: CriterionName;
  band: number | null;
  status: 'assessed' | 'not_assessed';
  evidence: Evidence[];
  descriptor_refs: string[];
  comment: string;
}

/** Where a shown band comes from; `band_hidden` while the score awaits teacher review. */
export interface BandReview {
  band: number | null;
  band_source: 'ai_estimate' | 'teacher_approved' | 'teacher_adjusted' | 'pending_review' | 'rejected';
  label: string;
  band_hidden: boolean;
}

export interface SpeakingAssessment {
  criteria: CriterionResult[];
  improvements: string[];
  overall_band: number | null;
  band_review?: BandReview;
  mode: 'text';
  disclaimer: string;
  limitations: string;
  confidence: 'low' | 'medium' | 'high';
  flags: string[];
  transcript: string;
  bank_provenance: {
    item_id: string;
    version: string;
    source: string;
    verification?: string | null;
  };
}

export interface SessionView {
  session_id: string;
  code: string;
  mode: Mode;
  item_id: string;
  topic: string;
  cue_card: CueCard;
  bank_verification: Verification;
  part: Part;
  current_question: string | null;
  pending_action: 'next_question' | 'assess' | null;
  answers: AnswerView[];
  progress: { answered: number; total: number; by_part: PartCounts; planned: PartCounts };
  preparation_started_at: number | null;
  preparation_seconds_left: number | null;
  created_at: number;
  updated_at: number;
  elapsed_seconds: number;
  flags: string[];
  assessment: SpeakingAssessment | null;
}

export interface SessionSummary {
  session_id: string;
  code: string;
  mode: Mode;
  topic: string;
  part: Part;
  answered: number;
  total: number;
  updated_at: number;
  completed: boolean;
}

export interface TraceEvent {
  event: string;
  timestamp: number;
  [key: string]: unknown;
}

export interface StepResult {
  session: SessionView;
  events: TraceEvent[];
}

export interface HealthStatus {
  ok: boolean;
  descriptors_installed: boolean;
  model_configured: boolean;
}


// ---- UC-06: ôn từ vựng SRS (docs/uc06-vocab-srs.md) ----
export interface SrsCard {
  card_id: string;
  word: string;
  meaning: string;
  collocations: string[];
  example: string;
  source: string;
  ease: number;
  interval: number;
  repetitions: number;
  lapses: number;
  due_date: string;
  created_at: string;
  last_reviewed: string | null;
}

export interface SrsStats {
  total: number;
  due: number;
  new: number;
  reviewed?: number;
  mature: number;
  reviews_total: number;
  reviews_today: number;
  lapses: number;
}

export interface SrsQuestion {
  card_id: string;
  kind: 'fill' | 'use';
  prompt: string;
  hint: string;
  instruction: string;
}

export interface SrsNext {
  done: boolean;
  remaining: number;
  question: SrsQuestion | null;
}

export interface SrsReviewResult {
  label: 'correct' | 'minor_typo' | 'wrong';
  quality: number;
  feedback: string;
  word: string;
  example: string;
  card: { card_id: string; due_date: string; interval: number; ease: number; repetitions: number };
  remaining: number;
  run_id: string;
}

/** Thẻ vừa tạo kèm run_id của tiến trình agent (xem GET /api/srs/trace/{run_id}). */
export type SrsAddedCard = SrsCard & { run_id: string };

export interface SrsSuggestion {
  word: string;
  part_of_speech: string;
  why_vi: string;
  already_added: boolean;
}

export interface SrsTopicResult {
  topic: string;
  suggestions: SrsSuggestion[];
  run_id: string;
}

/** UC-06 intake: a word the learner may turn into a card (text only in this response). */
export interface LexisCandidate {
  word: string | null;
  context: string | null;
  source: 'writing_lexis' | 'speaking_lexis';
  /** UC-02 lexis correction */
  original?: string;
  suggestion?: string;
  reason?: string;
  /** UC-03 Lexical Resource evidence quote */
  quote?: string;
}

export interface LexisCandidates {
  candidates: LexisCandidate[];
  improvements?: string[];
}

export interface SrsAddCardInput {
  word: string;
  context?: string;
  source?: 'manual' | 'topic' | 'writing_lexis' | 'speaking_lexis';
  meaning?: string;
  example?: string;
  collocations?: string[];
  forms?: string[];
}
