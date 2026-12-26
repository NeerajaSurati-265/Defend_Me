import { useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router";
import { call, LEVELS, ROLES, type Answer, type Session } from "../api";
import { AnswerBox } from "../components/AnswerBox";
import { Feedback, FollowUps } from "../components/Feedback";
import { clock } from "../components/format";
import { Rich } from "../components/Rich";
import { Problem, Working } from "../components/States";
import { useLoad } from "../components/useLoad";
import { VerdictShape } from "../components/VerdictMark";

export function Interview() {
  const { id } = useParams();
  const { data: session, error, reload } = useLoad<Session>(`/sessions/${id}`);
  const preparing = session?.status === "preparing";

  useEffect(() => {
    if (!preparing) return;
    const timer = setInterval(reload, 1500);
    return () => clearInterval(timer);
  }, [preparing, reload]);

  if (error) return <Problem message={error} onRetry={reload} />;
  if (!session) return <Working>Loading the interview</Working>;
  return (
    <div className="interview stack-lg">
      <title>Interview · Defend It</title>
      <div className="interview-meta soft small">
        <span>
          {session.project_name}, {ROLES[session.role]}, {LEVELS[session.level]}
        </span>
        <Link to={`/projects/${session.project_id}`}>Leave and continue later</Link>
      </div>
      {preparing && (
        <div className="stack">
          <h1>Writing your questions</h1>
          <Working>Each question is checked against your real code. This can take a minute or two.</Working>
        </div>
      )}
      {session.status === "failed" && (
        <PrepareFailed
          session={session}
          onRetry={() => call(`/sessions/${id}/prepare`, "POST").then(reload, reload)}
        />
      )}
      {(session.status === "active" || session.status === "completed") && (
        <Questions session={session} reload={reload} />
      )}
    </div>
  );
}

function PrepareFailed({ session, onRetry }: { session: Session; onRetry: () => void }) {
  return (
    <div className="stack">
      <h1>Your questions aren't ready yet</h1>
      <div className="notice error" role="alert">
        <p>{session.error}</p>
        {session.retry_at && <p>You can continue after {clock(session.retry_at)}.</p>}
        <button type="button" className="button" onClick={onRetry}>
          Continue preparing
        </button>
      </div>
    </div>
  );
}

function Progress({ session, position }: { session: Session; position: number }) {
  return (
    <div className="progress">
      <p>
        <strong>{position}</strong> of {session.total}
      </p>
      <ol aria-label="Results so far">
        {Array.from({ length: session.total }, (_, i) => {
          const verdict = session.verdicts[i];
          return (
            <li key={i} className={i + 1 === position ? "now" : undefined}>
              {verdict ? <VerdictShape verdict={verdict} size={14} /> : <span className="dot" aria-hidden="true" />}
              <span className="visually-hidden">
                Question {i + 1}: {verdict ?? (i + 1 === position ? "now" : "not answered")}
              </span>
            </li>
          );
        })}
      </ol>
    </div>
  );
}

function Questions({ session, reload }: { session: Session; reload: () => void }) {
  const [result, setResult] = useState<Answer | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  const current = session.current;
  const showing = result?.status === "judged" ? result : null;
  // The answer just sent is newer than the loaded interview.
  const followUps = (current && result?.question_id === current.id ? result : current)?.follow_ups ?? [];
  const open = followUps.find((item) => item.answer_text === null);
  const shownId = showing ? `done-${showing.question_id}` : `ask-${current?.id}-${open?.id ?? 0}`;

  const first = useRef(true);
  useEffect(() => {
    if (first.current) {
      first.current = false;
      return;
    }
    window.scrollTo(0, 0);
    heading.current?.focus({ preventScroll: true });
  }, [shownId]);

  async function send(path: string, body?: unknown) {
    setBusy(true);
    setError(null);
    try {
      const answer = await call<Answer>(path, "POST", body);
      setResult(answer);
      if (answer.status === "judged") reload();
    } catch (problem) {
      setError((problem as Error).message);
    }
    setBusy(false);
  }

  if (showing) {
    const last = session.status === "completed" || showing.position === session.total;
    return (
      <>
        <Progress session={session} position={showing.position} />
        <h1 ref={heading} tabIndex={-1} className="question answered">
          <Rich text={showing.question} />
        </h1>
        <Feedback answer={showing} />
        <div className="row">
          {last ? (
            <Finished session={session} />
          ) : (
            <button type="button" className="button" onClick={() => setResult(null)}>
              Next question
            </button>
          )}
        </div>
      </>
    );
  }

  if (!current) {
    return (
      <div className="stack">
        <h1>Interview finished</h1>
        <Finished session={session} />
      </div>
    );
  }

  if (open) {
    return (
      <>
        <Progress session={session} position={current.position} />
        <div className="stack">
          <p className="soft small">
            Follow-up {followUps.length} to “<Rich text={current.text} />”
          </p>
          <h1 ref={heading} tabIndex={-1} className="question">
            <Rich text={open.text} />
          </h1>
        </div>
        <AnswerBox
          key={`f${open.id}`}
          questionId={`f${open.id}`}
          busy={busy}
          onSubmit={(text, input_mode) =>
            send(`/sessions/questions/${current.id}/follow-up`, { follow_up_id: open.id, text, input_mode })
          }
        />
        <details className="small">
          <summary>What you said so far</summary>
          <p className="prewrap soft">{current.answer_text ?? result?.text}</p>
          <FollowUps items={followUps} />
        </details>
        {busy && <Working>Reading your answer. Your answer is saved.</Working>}
        {error && <Problem message={error} />}
      </>
    );
  }

  const savedText = current.answer_text ?? (result?.question_id === current.id ? result.text : null);
  return (
    <>
      <Progress session={session} position={current.position} />
      <h1 ref={heading} tabIndex={-1} className="question">
        <Rich text={current.text} />
      </h1>
      {savedText !== null ? (
        <div className="stack">
          <h2>Your saved answer</h2>
          <p className="prewrap">{savedText}</p>
          <FollowUps items={followUps} />
          {!busy && (
            <div className="notice" role="status">
              <p>{result?.error ?? "This answer is saved but has no feedback yet."}</p>
              {result?.retry_at && <p>You can continue after {clock(result.retry_at)}.</p>}
              <button
                type="button"
                className="button"
                onClick={() => send(`/sessions/questions/${current.id}/judge`)}
              >
                Get feedback
              </button>
            </div>
          )}
        </div>
      ) : (
        <AnswerBox
          key={current.id}
          questionId={String(current.id)}
          busy={busy}
          onSubmit={(text, input_mode) => send(`/sessions/questions/${current.id}/answer`, { text, input_mode })}
        />
      )}
      {busy && <Working>Reading your answer. Your answer is saved.</Working>}
      {error && <Problem message={error} />}
    </>
  );
}

function Finished({ session }: { session: Session }) {
  return (
    <Link to={`/reports/${session.id}`} className="button">
      See your report
    </Link>
  );
}
