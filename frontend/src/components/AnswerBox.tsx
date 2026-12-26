import { useState, type FormEvent } from "react";

const MAX = 5000;

/** The answer is kept in this browser while typing, so a reload does not lose it. */
export function AnswerBox({
  questionId,
  busy,
  onSubmit,
}: {
  questionId: number;
  busy: boolean;
  onSubmit: (text: string) => void;
}) {
  const key = `defend-it-draft-${questionId}`;
  const [text, setText] = useState(() => sessionStorage.getItem(key) ?? "");

  function change(value: string) {
    setText(value);
    sessionStorage.setItem(key, value);
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    if (text.trim() && !busy) onSubmit(text);
  }

  return (
    <form className="stack" onSubmit={submit}>
      <div className="field">
        <label htmlFor="answer">Your answer</label>
        <textarea
          id="answer"
          rows={8}
          maxLength={MAX}
          value={text}
          readOnly={busy}
          onChange={(e) => change(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) submit(e);
          }}
          aria-describedby="answer-hint"
        />
        <p id="answer-hint" className="hint">
          Start with the point, then explain. If you don't know, say so.
        </p>
      </div>
      <div className="row">
        <button className="button" disabled={busy || !text.trim()}>
          Submit answer
        </button>
      </div>
    </form>
  );
}
