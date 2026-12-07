import type { ReactNode } from "react";

export type GroupOption = { label: string; text: string };
/** Completion layout: notes/form/summary `lines`, flow-chart `steps` or a table (`columns` + `rows`).
 * Cells hold `{question_id}` placeholders where an answer box goes. */
export type GroupTemplate = {
  title?: string;
  lines?: string[];
  steps?: string[];
  columns?: string[];
  rows?: string[][];
};
/** One question group of the open section; `first`/`last` are 0-based inclusive question indexes. */
export type QuestionGroup = {
  group_id: string;
  item_id: string;
  type: string;
  instruction: string;
  first: number;
  last: number;
  options?: GroupOption[];
  options_title?: string;
  reuse?: boolean;
  choose?: number;
  stem?: string;
  template?: GroupTemplate;
};
export type GroupQuestion = {
  question_id?: string;
  question_type?: string;
  question_text: string;
  options?: string[];
};
export type GroupContext = {
  group: QuestionGroup;
  questions: GroupQuestion[];
  answers: Record<string, string>;
  disabled: boolean;
  /** Changes answers (and moves the cursor to the first changed question); does not save. */
  setAnswers: (patch: Record<number, string>) => void;
  /** Saves the draft (blur / a finished choice). */
  commit: () => void;
  focusQuestion: (index: number) => void;
  /** The parent's annotatable text block (highlights and notes live in the parent). */
  renderText: (text: string, target: string) => ReactNode;
};
