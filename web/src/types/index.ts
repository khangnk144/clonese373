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

export interface SpeakingAssessment {
  criteria: CriterionResult[];
  improvements: string[];
  overall_band: number;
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
