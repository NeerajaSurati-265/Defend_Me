import { useRef, useState, type FormEvent } from "react";
import { useSpeech } from "./useSpeech";

const MAX = 5000;
export type InputMode = "typed" | "voice";

/** The answer is kept in this browser while typing, so a reload does not lose it. */
export function AnswerBox({
  questionId,
  label = "Your answer",
  busy,
  onSubmit,
}: {
  questionId: string;
  label?: string;
  busy: boolean;
  onSubmit: (text: string, mode: InputMode) => void;
}) {
  const key = `defend-it-draft-${questionId}`;
  const [text, setText] = useState(() => sessionStorage.getItem(key) ?? "");
  const latest = useRef(text);
  const mode = useRef<InputMode>("typed");

  function change(value: string) {
    latest.current = value.slice(0, MAX);
    setText(latest.current);
    sessionStorage.setItem(key, latest.current);
  }

  const speech = useSpeech((words) => {
    mode.current = "voice";
    const before = latest.current.trimEnd();
    change(before ? `${before} ${words}` : words);
  });

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!text.trim() || busy) return;
    speech.stop();
    onSubmit(text, mode.current);
  }

  return (
    <form className="stack" onSubmit={submit}>
      <div className="field">
        <label htmlFor="answer">{label}</label>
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
          {speech.listening
            ? speech.hearing || "Listening. Speak your answer, then fix the text before you submit."
            : "Start with the point, then explain. If you don't know, say so."}
        </p>
      </div>
      {speech.problem && (
        <p className="small" role="alert">
          {speech.problem}
        </p>
      )}
      <div className="row">
        <button className="button" disabled={busy || speech.listening || !text.trim()}>
          Submit answer
        </button>
        {speech.supported && (
          <button
            type="button"
            className="button quiet"
            aria-pressed={speech.listening}
            disabled={busy}
            onClick={speech.listening ? speech.stop : speech.start}
          >
            <svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true">
              {speech.listening ? (
                <rect x="3" y="3" width="10" height="10" rx="1.5" fill="currentColor" />
              ) : (
                <path
                  d="M8 1.5a2 2 0 0 1 2 2V8a2 2 0 0 1-4 0V3.5a2 2 0 0 1 2-2zM3.5 7.5a4.5 4.5 0 0 0 9 0M8 12v2.5"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="1.5"
                  strokeLinecap="round"
                />
              )}
            </svg>
            {speech.listening ? "Stop" : "Speak"}
          </button>
        )}
      </div>
      <p className="soft tiny">
        {speech.supported
          ? "Your browser turns speech into text and may use its own online service. This app keeps only the text."
          : "This browser has no speech recognition, so type your answer. Chrome, Edge and Safari support it."}
      </p>
    </form>
  );
}
