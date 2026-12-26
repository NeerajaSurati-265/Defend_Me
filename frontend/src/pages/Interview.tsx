import { useEffect } from "react";
import { useParams } from "react-router";
import { call, LEVELS, ROLES, type Session } from "../api";
import { Problem, Working } from "../components/States";
import { useLoad } from "../components/useLoad";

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
    <div className="stack-lg reading">
      <title>Interview · Defend It</title>
      <p className="soft small">
        {session.project_name}, {ROLES[session.role]}, {LEVELS[session.level]}
      </p>
      {preparing && <Preparing />}
      {session.status === "failed" && (
        <PrepareFailed session={session} onRetry={() => call(`/sessions/${id}/prepare`, "POST").then(reload, reload)} />
      )}
      {session.status === "active" && (
        <ol className="stack">
          {session.questions.map((question) => (
            <li key={question.id}>{question.text}</li>
          ))}
        </ol>
      )}
    </div>
  );
}

function Preparing() {
  return (
    <div className="stack">
      <h1>Writing your questions</h1>
      <Working>Each question is checked against your real code. This can take a minute or two.</Working>
    </div>
  );
}

export function clock(iso: string): string {
  return new Date(iso).toLocaleString(undefined, { weekday: "short", hour: "2-digit", minute: "2-digit" });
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
