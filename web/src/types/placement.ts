// UC-01 Adaptive Placement Test: TypeScript mirror of the HTTP contract (/api/placement).
// The client never computes bands, levels or correctness; it renders what the server returns.

export type PlacementSkill = 'reading' | 'listening' | 'writing' | 'speaking';
export type PlacementPhase = PlacementSkill | 'finalizing' | 'completed' | 'cancelled';
export type SectionState = 'not_started' | 'in_progress' | 'completed' | 'skipped';
export type PlacementQuestionType =
  | 'multiple_choice'
  | 'true_false_not_given'
  | 'yes_no_not_given'
  | 'short_answer'
  | 'writing_short_task2'
  | 'speaking_part1';
export type PlacementLastEvent =
  | 'started'
  | 'saved'
  | 'cluster_completed'
  | 'section_completed'
  | 'section_submitted'
  | 'cancelled'
  | null;
export type PlacementStopReason =
  | 'converged'
  | 'skill_quota_reached'
  | 'total_cap_reached'
  | 'level_exhausted'
  | 'insufficient_answers'
  | 'learner_submitted';
export type PlacementStepStatus = 'pending' | 'done' | 'skipped' | 'failed';
export type PlacementConfidence = 'low' | 'medium' | 'high';
export type PlacementDecision = 'up' | 'down' | 'stay' | 'stop';

export interface PlacementStimulus {
  stimulus_id: string;
  kind: 'passage' | 'audio';
  title: string | null;
  text: string | null;
  audio_url: string | null;
}

/** The only item shape sent while the attempt is open. */
export interface PlacementItem {
  item_id: string;
  skill: PlacementSkill;
  question_type: PlacementQuestionType;
  number: number;
  prompt: string;
  options: string[] | null;
  word_limit: number | null;
  min_words: number | null;
  max_words: number | null;
  stimulus: PlacementStimulus | null;
}

export interface PlacementTransition {
  completed_skill: PlacementSkill;
  next_phase: PlacementPhase;
}

export interface PlacementState {
  attempt_id: string;
  run_id: string;
  learner_id: string;
  phase: PlacementPhase;
  sections: Record<PlacementSkill, SectionState>;
  current_item: PlacementItem | null;
  step: { cluster_index: number | null; position: number; of: number } | null;
  counts: {
    rl_presented: number;
    rl_cap: number;
    skill_presented: { reading: number; listening: number };
    skill_max: number;
    answered: number;
    skipped: number;
  };
  awaiting_submit: boolean;
  /** True when some items of this test have no recorded approval (UI shows a draft badge). */
  draft_items?: boolean;
  last_event: PlacementLastEvent;
  transition: PlacementTransition | null;
  started_at: number;
  server_time: number;
  suggested_duration_seconds: number;
}

export interface PlacementSkillEstimate {
  skill: PlacementSkill;
  band_estimate: number | null;
  band_range: number[];
  confidence: PlacementConfidence;
  evidence: string;
  /** Set by the server when the score is hidden (e.g. 'pending_review'). */
  band_source?: string;
  band_label?: string;
}

export interface PlacementClusterRecord {
  cluster_id: string;
  skill: PlacementSkill;
  cluster_index: number;
  item_ids: string[];
  prior_difficulty: string;
  correct: number;
  considered: number;
  skipped: number;
  accuracy: number | null;
  raw_decision: PlacementDecision;
  decision: PlacementDecision;
  next_difficulty: string | null;
  stop_reason: PlacementStopReason | null;
  rl_presented_total: number;
  timestamp: number;
}

export interface PlacementResultPayload {
  skills: PlacementSkillEstimate[];
  overall_estimate: number | null;
  items_answered: number;
  path: string[];
  recommended_focus: string[];
  disclaimer: string;
  /** Absent on older results. "insufficient_evidence": bands cannot be compared, so no weakness advice. */
  focus_basis?: 'comparison' | 'insufficient_evidence';
}

export interface PlacementEnvelopeStep {
  step: string;
  status: PlacementStepStatus;
}

export interface PlacementResultEnvelope {
  attempt_id: string;
  run_id: string;
  status: 'processing' | 'ready' | 'incomplete' | 'error';
  result: PlacementResultPayload | null;
  /** May be omitted before finalize. */
  adaptive_trace?: PlacementClusterRecord[];
  steps: PlacementEnvelopeStep[];
  error: { code: string; message: string } | null;
  finalized_at: number | null;
  draft_items?: boolean;
}

/** 503 placement_bank_insufficient / placement_bank_invalid body. */
export interface PlacementBankReport {
  code: string;
  detail: string;
  requirements: { cluster_size: number; min_items_per_level: Record<string, number> } | null;
  missing: { skill: PlacementSkill; difficulty: string | null; required: number; available: number }[];
  untagged: Record<string, number>;
  excluded: { stimulus_id: string; reason: string }[];
  invalid: { item_id: string; reason: string }[];
}

/** Exactly one of choice / text / skipped is sent. */
export type PlacementAnswerInput = { choice: number } | { text: string } | { skipped: true };
