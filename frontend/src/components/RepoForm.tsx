import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router";
import { call, type Project } from "../api";
import { Problem, Working } from "./States";

export function RepoForm() {
  const navigate = useNavigate();
  const [url, setUrl] = useState("");
  const [live, setLive] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const project = await call<Project>("/projects", "POST", { repo_url: url, live_url: live });
      navigate(`/projects/${project.id}`);
    } catch (problem) {
      setError((problem as Error).message);
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="stack reading" noValidate>
      <div className="field">
        <label htmlFor="repo">Public GitHub repo</label>
        <input
          id="repo"
          type="url"
          value={url}
          onChange={(e) => setUrl(e.target.value)}
          placeholder="https://github.com/owner/repo"
          autoComplete="off"
          spellCheck={false}
          aria-describedby="repo-hint"
        />
        <p id="repo-hint" className="hint">
          The code is read, never run. Keys, emails and phone numbers are hidden first.
        </p>
      </div>
      <div className="field">
        <label htmlFor="live">Live app URL (optional)</label>
        <input
          id="live"
          type="url"
          value={live}
          onChange={(e) => setLive(e.target.value)}
          placeholder="https://your-app.com"
          autoComplete="off"
          spellCheck={false}
          aria-describedby="live-hint"
        />
        <p id="live-hint" className="hint">
          One public page is read as extra context. Nothing is clicked, sent or logged in to.
        </p>
      </div>
      {error && <Problem message={error} />}
      <div className="row">
        <button className="button" disabled={busy || !url.trim()}>
          Read this repo
        </button>
        {busy && <Working>Reading the repo. This can take a few seconds.</Working>}
      </div>
    </form>
  );
}
