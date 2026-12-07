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
  splitRatio?: number;
  onSplitRatioChange?: (percent: number) => void;
  resizablePassage?: boolean;
}

const pad = (n: number) => String(n).padStart(2, '0');
const MIN_PASSAGE_WIDTH = 30;
const MAX_PASSAGE_WIDTH = 70;
const SPLIT_DIVIDER_WIDTH = 12;

interface StructuredPrompt {
  instructions: string[];
  definitions?: { label: string; description: string }[];
  statement: string;
}

function parseTrueFalseNotGivenPrompt(prompt: string): StructuredPrompt | null {
  const lines = prompt.split(/\r?\n/).map((line) => line.trim()).filter(Boolean);
  const writeIndex = lines.findIndex((line) => /^(write|in boxes)\b/i.test(line));
  if (writeIndex < 1) return null;

  const definitions: StructuredPrompt['definitions'] = [];
  const statement: string[] = [];
  for (const line of lines.slice(writeIndex + 1)) {
    const match = /^(TRUE|FALSE|NOT GIVEN|YES|NO)\s+if\s+(.+)$/i.exec(line);
    if (!match) {
      statement.push(line);
      continue;
    }

    let description = match[2];
    if (match[1].toUpperCase() === 'NOT GIVEN') {
      const split = /^(.+\b(?:information on this|thinks about this))\s+(.+)$/i.exec(description);
      if (split) {
        description = split[1];
        statement.push(split[2]);
      }
    }
    definitions.push({ label: match[1].toUpperCase(), description });
  }

  const statementText = statement.join(' ').trim();
  if (definitions.length === 0 || !statementText) return null;

  return {
    instructions: [lines.slice(0, writeIndex).join(' '), lines[writeIndex]],
    definitions,
    statement: statementText,
  };
}

function parseStructuredPrompt(item: PlacementItem): StructuredPrompt | null {
  if (item.question_type === 'true_false_not_given' || item.question_type === 'yes_no_not_given') {
    return parseTrueFalseNotGivenPrompt(item.prompt);
  }

  if (item.question_type === 'multiple_choice') {
    const match =
      /^(Choose the correct (?:letter,\s*A,\s*B,\s*C\s*or\s*D|answer)\.)\s+([\s\S]+)$/i.exec(item.prompt);
    return {
      instructions: [match?.[1] ?? QUESTION_INSTRUCTION.multiple_choice],
      statement: match?.[2] ?? item.prompt,
    };
  }

  if (item.question_type === 'short_answer') {
    const match = /^(.+?\.)\s*(Choose .+? for each answer\.)\s*([\s\S]+)$/i.exec(item.prompt);
    return {
      instructions: match
        ? [match[1], match[2]]
        : [QUESTION_INSTRUCTION.short_answer],
      statement: match?.[3] ?? item.prompt,
    };
  }

  return null;
}

export const ObjectiveQuestion: React.FC<Props> = ({
  item,
  step,
  draft,
  disabled,
  onDraft,
  onCta,
  onEndSection,
  splitRatio = 55,
  onSplitRatioChange,
  resizablePassage = false,
}) => {
  const heading = useRef<HTMLHeadingElement>(null);
  const questionPanel = useRef<HTMLElement>(null);
  const splitContainer = useRef<HTMLDivElement>(null);
  const stim = item.stimulus;
  const passage = stim?.kind === 'passage' && stim.text ? stim : null;

  const updateSplitRatio = (clientX: number) => {
    const bounds = splitContainer.current?.getBoundingClientRect();
    if (!bounds || !onSplitRatioChange) return;

    const passagePercent =
      ((clientX - bounds.left - SPLIT_DIVIDER_WIDTH / 2) / Math.max(1, bounds.width)) * 100;
    onSplitRatioChange(Math.round(Math.max(MIN_PASSAGE_WIDTH, Math.min(MAX_PASSAGE_WIDTH, passagePercent))));
  };

  const handleDividerKeyDown = (event: React.KeyboardEvent<HTMLDivElement>) => {
    const increments: Record<string, number> = { ArrowLeft: -5, ArrowRight: 5 };
    if (event.key === 'Home') {
      event.preventDefault();
      onSplitRatioChange?.(MIN_PASSAGE_WIDTH);
    } else if (event.key === 'End') {
      event.preventDefault();
      onSplitRatioChange?.(MAX_PASSAGE_WIDTH);
    } else if (increments[event.key]) {
      event.preventDefault();
      onSplitRatioChange?.(
        Math.max(MIN_PASSAGE_WIDTH, Math.min(MAX_PASSAGE_WIDTH, splitRatio + increments[event.key])),
      );
    }
  };

  useEffect(() => {
    heading.current?.focus({ preventScroll: true });
    questionPanel.current?.scrollTo?.({ top: 0 });
  }, [item.item_id]);

  const instruction =
    item.question_type === 'short_answer' && item.word_limit
      ? `Write NO MORE THAN ${item.word_limit} ${item.word_limit === 1 ? 'WORD' : 'WORDS'}.`
      : (QUESTION_INSTRUCTION[item.question_type as keyof typeof QUESTION_INSTRUCTION] ?? QUESTION_INSTRUCTION.multiple_choice);
  const structuredPrompt = parseStructuredPrompt(item);
  const phaseStart = item.number - (step ? step.position - 1 : 0);
  const phaseEnd = step ? phaseStart + step.of - 1 : item.number;

  const question = (
    <>
      <div className="uc01-meta">
        <span className="uc01-badge">
          {skillLabel(item.skill)}
          {step?.cluster_index ? ` · Phase ${step.cluster_index}` : ''}
        </span>
        <button type="button" className="uc01-link" onClick={onEndSection} disabled={disabled}>
          Kết thúc phần {skillLabel(item.skill)} sớm
        </button>
      </div>
      {structuredPrompt ? (
        <>
          <h2 ref={heading} tabIndex={-1} className="uc01-question-range">
            Questions {phaseStart}–{phaseEnd}
          </h2>
          <div className="uc01-question-directions">
            {structuredPrompt.instructions.map((line, index) => (
              <p key={`${index}-${line}`} className={index > 0 ? 'is-secondary' : undefined}>
                {line}
              </p>
            ))}
            {structuredPrompt.definitions && (
              <div className="uc01-tfng-definitions">
                {structuredPrompt.definitions.map(({ label, description }) => (
                  <React.Fragment key={label}>
                    <strong>{label}</strong>
                    <span>{description}</span>
                  </React.Fragment>
                ))}
              </div>
            )}
          </div>
          <div className="uc01-numbered-question">
            <strong>{item.number}</strong>
            <p className="uc01-prompt" lang="en">{structuredPrompt.statement}</p>
          </div>
        </>
      ) : (
        <>
          <p className="uc01-qnum">
            Câu {pad(item.number)}
            {step ? ` · Câu ${step.position}/${step.of} trong cụm` : ''}
          </p>
          <h2 ref={heading} tabIndex={-1} className="uc01-instruction">
            {instruction}
          </h2>
          <hr className="uc01-divider" />
          <p className="uc01-prompt" lang="en">
            {item.prompt}
          </p>
        </>
      )}

      {stim?.kind === 'audio' && stim.audio_url && (
        <PlacementAudioPlayer key={stim.stimulus_id} src={stim.audio_url} title={stim.title} />
      )}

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
    <div
      ref={splitContainer}
      className={`uc01-question uc01-split${resizablePassage ? ' is-resizable' : ''}`}
      style={
        resizablePassage
          ? ({ ['--uc01-passage-width' as string]: `${splitRatio}%` } as React.CSSProperties)
          : undefined
      }
    >
      <section key={passage.stimulus_id} className="uc01-passage" tabIndex={0} aria-label={`Bài đọc${passage.title ? `: ${passage.title}` : ''}`}>
        <header className="uc01-passage-head">
          <span className="uc01-passage-label">Bài đọc</span>
          {passage.title && <h3 lang="en">{passage.title}</h3>}
        </header>
        <p lang="en">{passage.text}</p>
      </section>
      {resizablePassage && (
        <div
          className="uc01-split-divider"
          role="separator"
          aria-label="Điều chỉnh độ rộng bài đọc và câu hỏi"
          aria-orientation="vertical"
          aria-valuemin={MIN_PASSAGE_WIDTH}
          aria-valuemax={MAX_PASSAGE_WIDTH}
          aria-valuenow={splitRatio}
          tabIndex={0}
          onKeyDown={handleDividerKeyDown}
          onPointerDown={(event) => {
            event.preventDefault();
            event.currentTarget.setPointerCapture(event.pointerId);
            updateSplitRatio(event.clientX);
          }}
          onPointerMove={(event) => {
            if (event.currentTarget.hasPointerCapture(event.pointerId)) updateSplitRatio(event.clientX);
          }}
          onPointerUp={(event) => {
            if (event.currentTarget.hasPointerCapture(event.pointerId)) {
              event.currentTarget.releasePointerCapture(event.pointerId);
            }
          }}
        >
          <span className="uc01-split-grip" aria-hidden="true" />
        </div>
      )}
      <section ref={questionPanel} className="uc01-qpanel" tabIndex={0} aria-label={`Câu hỏi ${item.number}`}>
        {question}
      </section>
    </div>
  );
};
