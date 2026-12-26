import type { Answer, Clarity, FollowUp } from "../api";
import { CodeBlock } from "./CodeBlock";
import { Rich } from "./Rich";
import { VerdictMark } from "./VerdictMark";

export function Feedback({ answer, showAnswer = true }: { answer: Answer; showAnswer?: boolean }) {
  if (!answer.verdict) return null;
  return (
    <div className="feedback">
      <div className="stack feedback-head">
        <VerdictMark verdict={answer.verdict} large />
        <p>
          <Rich text={answer.reason ?? ""} />
        </p>
      </div>
      {answer.source && (
        <div className="feedback-part">
          <h3>Where this question came from</h3>
          {answer.source.docs && (
            <div className="docs-quote">
              <p>“{answer.source.docs.quote}”</p>
              <a className="small" href={answer.source.docs.url} target="_blank" rel="noreferrer">
                {answer.source.docs.library} docs
              </a>
            </div>
          )}
          <CodeBlock source={answer.source} />
        </div>
      )}
      <div className="feedback-part">
        <h3>Recommended answer</h3>
        <p className="recommended">
          <Rich text={answer.recommended_answer ?? ""} />
        </p>
        <p className="soft small">Built from your answer and the code. Say it in your own words.</p>
      </div>
      {showAnswer && (
        <div className="feedback-part">
          <h3>What you said</h3>
          <p className="prewrap soft">{answer.text}</p>
          <FollowUps items={answer.follow_ups} />
        </div>
      )}
      {answer.clarity && <English clarity={answer.clarity} />}
    </div>
  );
}

/** Follow-ups that were already answered. */
export function FollowUps({ items }: { items: FollowUp[] }) {
  return items
    .filter((item) => item.answer_text !== null)
    .map((item) => (
      <div key={item.id} className="follow-up">
        <p>
          <Rich text={item.text} />
        </p>
        <p className="prewrap soft">{item.answer_text}</p>
      </div>
    ));
}

/** Set apart on purpose: this never changes the technical verdict. */
function English({ clarity }: { clarity: Clarity }) {
  return (
    <aside className="english" aria-label="English and clarity">
      <div>
        <h3>English and clarity</h3>
        <p className="soft small">Separate from the verdict above.</p>
      </div>
      <ul className="checks">
        <Check ok={clarity.starts_with_point} yes="You started with the point" no="Start with the point" />
        <Check ok={clarity.easy_to_follow} yes="Easy to follow" no="Use shorter sentences, in order" />
      </ul>
      {clarity.fixes.length > 0 && (
        <ul className="stack">
          {clarity.fixes.map((fix) => (
            <li key={fix.original}>
              <p>
                <s>{fix.original}</s> <span className="visually-hidden">becomes</span>
                <span aria-hidden="true">→</span> <strong>{fix.better}</strong>
              </p>
              <p className="soft small">{fix.why}</p>
            </li>
          ))}
        </ul>
      )}
      {clarity.clearer_version && (
        <div>
          <p className="soft small">Your ideas in simpler English</p>
          <p>{clarity.clearer_version}</p>
        </div>
      )}
    </aside>
  );
}

function Check({ ok, yes, no }: { ok: boolean; yes: string; no: string }) {
  return (
    <li>
      <svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true">
        <path
          d={ok ? "M2.5 8.5 6.5 12.5 13.5 4" : "M3 8h10"}
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
      {ok ? yes : no}
    </li>
  );
}
