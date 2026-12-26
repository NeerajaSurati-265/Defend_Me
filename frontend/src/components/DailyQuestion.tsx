import { useState, type FormEvent } from "react";
import { call, type Daily } from "../api";
import { CodeBlock } from "./CodeBlock";
import { Rich } from "./Rich";
import { Problem, Working } from "./States";
import { useLoad } from "./useLoad";

/** The date on this device, because the server may be in another time zone. */
function today(): string {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
}

export function DailyQuestion() {
  const [day] = useState(today);
  const { data: daily, error, reload, setData } = useLoad<Daily>(`/daily/${day}`);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState<string | null>(null);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setFailed(null);
    try {
      setData(await call<Daily>(`/daily/${day}`, "POST", { text }));
    } catch (problem) {
      setFailed((problem as Error).message);
    }
    setBusy(false);
  }

  if (error) return <Problem message={error} onRetry={reload} />;
  if (!daily) return <Working>Loading today's question</Working>;
  return (
    <div className="stack">
      <p className="daily">
        <Rich text={daily.question} />
      </p>
      <p className="soft small">
        {daily.kind === "gap" ? `An open gap from ${daily.project_name}` : daily.area}
        {daily.reviewed === false && ". Draft question, not reviewed yet"}
      </p>
      {daily.answered ? (
        <DailyAnswer daily={daily} />
      ) : (
        <form className="stack" onSubmit={submit}>
          <div className="field">
            <label htmlFor="daily-answer">Your answer</label>
            <textarea
              id="daily-answer"
              rows={4}
              maxLength={5000}
              value={text}
              onChange={(e) => setText(e.target.value)}
            />
          </div>
          {failed && <Problem message={failed} />}
          <div>
            <button className="button quiet" disabled={busy || !text.trim()}>
              Answer and see the explanation
            </button>
          </div>
        </form>
      )}
    </div>
  );
}

function DailyAnswer({ daily }: { daily: Daily }) {
  return (
    <div className="stack" role="status">
      <h3>You said</h3>
      <p className="prewrap soft">{daily.answer_text}</p>
      {daily.explanation && (
        <>
          <h3>Explanation</h3>
          <p>{daily.explanation}</p>
        </>
      )}
      {daily.points && (
        <>
          <h3>A good answer covers</h3>
          <ul className="bullets">
            {daily.points.map((point) => (
              <li key={point}>
                <Rich text={point} />
              </li>
            ))}
          </ul>
        </>
      )}
      {daily.source && <CodeBlock source={daily.source} />}
      <p className="soft small">Come back tomorrow for the next one.</p>
    </div>
  );
}
