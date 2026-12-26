import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router";
import { call, LEVELS, ROLES, type Level, type Role } from "../api";
import { Problem } from "./States";

const LEVEL_HINTS: Record<Level, string> = {
  simple: "What does it do?",
  medium: "Why this way?",
  high: "What if? The Startup Grill",
};

function Choices<T extends string>(props: {
  legend: string;
  name: string;
  options: Record<T, string>;
  hints?: Record<T, string>;
  value: T;
  onChange: (value: T) => void;
}) {
  return (
    <fieldset className="field">
      <legend>{props.legend}</legend>
      <div className="choices">
        {(Object.keys(props.options) as T[]).map((key) => (
          <label key={key} className="choice">
            <input
              type="radio"
              name={props.name}
              checked={props.value === key}
              onChange={() => props.onChange(key)}
            />
            <span>
              <span className="choice-name">{props.options[key]}</span>
              {props.hints && <span className="soft small">{props.hints[key]}</span>}
            </span>
          </label>
        ))}
      </div>
    </fieldset>
  );
}

export function InterviewForm({ projectId }: { projectId: number }) {
  const navigate = useNavigate();
  const [role, setRole] = useState<Role>((localStorage.getItem("defend-it-role") as Role) || "ai");
  const [level, setLevel] = useState<Level>((localStorage.getItem("defend-it-level") as Level) || "simple");
  const resumeKey = `defend-it-resume-${projectId}`;
  const [resume, setResume] = useState(localStorage.getItem(resumeKey) ?? "");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    localStorage.setItem("defend-it-role", role);
    localStorage.setItem("defend-it-level", level);
    localStorage.setItem(resumeKey, resume);
    try {
      const { id } = await call<{ id: number }>("/sessions", "POST", {
        project_id: projectId,
        role,
        level,
        resume_text: resume,
      });
      navigate(`/interviews/${id}`);
    } catch (problem) {
      setError((problem as Error).message);
      setBusy(false);
    }
  }

  return (
    <form className="stack form" onSubmit={submit}>
      <Choices legend="Role" name="role" options={ROLES} value={role} onChange={setRole} />
      <Choices
        legend="Level"
        name="level"
        options={LEVELS}
        hints={LEVEL_HINTS}
        value={level}
        onChange={setLevel}
      />
      <div className="field">
        <label htmlFor="resume">Resume lines about this project (optional)</label>
        <textarea
          id="resume"
          rows={3}
          maxLength={5000}
          value={resume}
          onChange={(e) => setResume(e.target.value)}
          aria-describedby="resume-hint"
        />
        <p id="resume-hint" className="hint">
          One per row, up to 8. Each is checked against the code, and you defend the ones that are there.
        </p>
      </div>
      {error && <Problem message={error} />}
      <div className="row">
        <button className="button" disabled={busy}>
          Start interview
        </button>
        <span className="soft small">10 questions, one at a time. You can stop and continue later.</span>
      </div>
    </form>
  );
}
