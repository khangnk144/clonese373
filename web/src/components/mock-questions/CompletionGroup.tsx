import { BlankInput, OptionBox, OptionSelect } from "./AnswerFields";
import { BLANK, groupIndexes, splitPlaceholders } from "./group-text";
import type { GroupContext } from "./types";

function field(ctx: GroupContext, qid: string, key: string) {
  const index = ctx.questions.findIndex((q) => q.question_id === qid);
  if (index < 0) return <i key={key}>[?]</i>;
  return ctx.questions[index].question_type === "matching" ? (
    <OptionSelect key={key} ctx={ctx} index={index} options={ctx.group.options ?? []} />
  ) : (
    <BlankInput key={key} ctx={ctx} index={index} />
  );
}

/** Text with `{question_id}` placeholders replaced by answer boxes. */
function Cell({ ctx, text }: { ctx: GroupContext; text: string }) {
  return (
    <>
      {splitPlaceholders(text).map((part, k) =>
        typeof part === "string" ? part : field(ctx, part.id, String(k)),
      )}
    </>
  );
}

function Template({ ctx }: { ctx: GroupContext }) {
  const t = ctx.group.template!;
  return (
    <div className="mq-template">
      {t.title && <h4>{t.title}</h4>}
      {t.lines?.map((line, k) =>
        line.startsWith("# ") ? (
          <h5 key={k}>{line.slice(2)}</h5>
        ) : (
          <p key={k} className={line.startsWith("- ") ? "mq-bullet" : undefined}>
            <Cell ctx={ctx} text={line.replace(/^- /, "")} />
          </p>
        ),
      )}
      {t.steps && (
        <ol className="mq-flow">
          {t.steps.map((step, k) => (
            <li key={k}>
              <Cell ctx={ctx} text={step} />
            </li>
          ))}
        </ol>
      )}
      {t.columns && (
        <table>
          <thead>
            <tr>
              {t.columns.map((c) => (
                <th key={c}>{c}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {t.rows?.map((row, r) => (
              <tr key={r}>
                {row.map((cell, c) => (
                  <td key={c}>
                    <Cell ctx={ctx} text={cell} />
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}

/** Sentence completion and short-answer questions (one row each), or a note / form / table /
 * flow-chart / summary layout when the group has a template. */
export function CompletionGroup({ ctx }: { ctx: GroupContext }) {
  if (ctx.group.template) {
    return (
      <>
        {ctx.group.options && (
          <OptionBox title={ctx.group.options_title} options={ctx.group.options} />
        )}
        <Template ctx={ctx} />
      </>
    );
  }
  return (
    <>
      {groupIndexes(ctx).map((i) => {
        const text = ctx.questions[i].question_text;
        if (!BLANK.test(text)) {
          return (
            <div className="mq-row" key={i}>
              <span className="mq-row-text">{ctx.renderText(text, "q" + i)}</span>
              <BlankInput ctx={ctx} index={i} />
            </div>
          );
        }
        const [before, after] = text.split(BLANK);
        return (
          <div className="mq-row" key={i}>
            {ctx.renderText(before, "q" + i + "-before")}
            <BlankInput ctx={ctx} index={i} />
            {after.trim() && ctx.renderText(after, "q" + i + "-after")}
          </div>
        );
      })}
    </>
  );
}
