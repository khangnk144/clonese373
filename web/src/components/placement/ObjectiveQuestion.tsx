import React, { useEffect, useRef } from 'react';
import type { PlacementItem, PlacementState } from '../../types/placement';
import { AnswerOptions } from './AnswerOptions';
import { PlacementAudioPlayer } from './PlacementAudioPlayer';
import { QUESTION_INSTRUCTION, skillLabel } from './placementLabels';

export type ObjectiveDraft = { choice: number | null; text: string };

interface Props {
  item: PlacementItem;
  step: PlacementState['step'];
  draft: ObjectiveDraft;
  disabled: boolean;
  onDraft: (d: ObjectiveDraft) => void;
  onCta: () => void;
  /** Early end of the section (optional action in the meta row). */
  onEndSection: () => void;
}

const pad = (n: number) => String(n).padStart(2, '0');

export const ObjectiveQuestion: React.FC<Props> = ({ item, step, draft, disabled, onDraft, onCta, onEndSection }) => {
  const heading = useRef<HTMLHeadingElement>(null);
  const questionPanel = useRef<HTMLElement>(null);
  const stim = item.stimulus;
  const passage = stim?.kind === 'passage' && stim.text ? stim : null;

  useEffect(() => {
    heading.current?.focus({ preventScroll: true });
    questionPanel.current?.scrollTo?.({ top: 0 });
  }, [item.item_id]);

  const instruction =
    item.question_type === 'short_answer' && item.word_limit
      ? `Write NO MORE THAN ${item.word_limit} ${item.word_limit === 1 ? 'WORD' : 'WORDS'}.`
      : (QUESTION_INSTRUCTION[item.question_type as keyof typeof QUESTION_INSTRUCTION] ?? QUESTION_INSTRUCTION.multiple_choice);

  const question = (
    <>
      <div className="uc01-meta">
        <span className="uc01-badge">
          {skillLabel(item.skill)}
          {step?.cluster_index ? ` · Cụm ${step.cluster_index}` : ''}
        </span>
        <button type="button" className="uc01-link" onClick={onEndSection} disabled={disabled}>
          Kết thúc phần {skillLabel(item.skill)} sớm
        </button>
      </div>
      <p className="uc01-qnum">
        Câu {pad(item.number)}
        {step ? ` · Câu ${step.position}/${step.of} trong cụm` : ''}
      </p>
      <h2 ref={heading} tabIndex={-1} className="uc01-instruction">
        {instruction}
      </h2>
      <hr className="uc01-divider" />

      {stim?.kind === 'audio' && stim.audio_url && (
        <PlacementAudioPlayer key={stim.stimulus_id} src={stim.audio_url} title={stim.title} />
      )}

      <p className="uc01-prompt" lang="en">
        {item.prompt}
      </p>

      {item.options ? (
        <AnswerOptions
          options={item.options}
          value={draft.choice}
          disabled={disabled}
          label={`Câu ${item.number}`}
          onChange={(choice) => onDraft({ ...draft, choice })}
        />
      ) : (
        <input
          type="text"
          className="uc01-input"
          lang="en"
          value={draft.text}
          maxLength={100}
          disabled={disabled}
          autoComplete="off"
          spellCheck={false}
          placeholder="Type your answer…"
          aria-label={`Câu trả lời cho câu ${item.number}`}
          onChange={(e) => onDraft({ ...draft, text: e.target.value })}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && draft.text.trim()) onCta();
          }}
        />
      )}
    </>
  );

  if (!passage) return <div className="uc01-question">{question}</div>;

  // Reading: passage panel + question panel (two columns from 1024px, stacked below).
  // Keyed by stimulus: scroll position is kept across questions of one passage and reset when it changes.
  return (
    <div className="uc01-question uc01-split">
      <section key={passage.stimulus_id} className="uc01-passage" tabIndex={0} aria-label={`Bài đọc${passage.title ? `: ${passage.title}` : ''}`}>
        <header className="uc01-passage-head">
          <span className="uc01-passage-label">Bài đọc</span>
          {passage.title && <h3 lang="en">{passage.title}</h3>}
        </header>
        <p lang="en">{passage.text}</p>
      </section>
      <section ref={questionPanel} className="uc01-qpanel" tabIndex={0} aria-label={`Câu hỏi ${item.number}`}>
        {question}
      </section>
    </div>
  );
};
