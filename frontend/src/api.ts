/** One place for every call to the backend. */

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
  }
}

export async function call<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers: body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError("Can't reach the app's server. Check that the backend is running, then try again.", 0);
  }
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = data && typeof data.detail === "string" ? data.detail : null;
    throw new ApiError(detail ?? "Something went wrong on the server. Try again.", response.status);
  }
  return data as T;
}

export interface Health {
  status: string;
  mode: "fake" | "real" | "sample";
}

export interface MappedFile {
  path: string;
  lines: number;
  kind: "entry" | "core" | "config" | "test" | "docs" | "other";
  language: string | null;
  read: boolean;
}

export interface ProjectSummary {
  id: number;
  repo_url: string;
  name: string;
  commit_sha: string;
  updated_at: string;
}

export interface Project extends ProjectSummary {
  file_map: { files: MappedFile[]; skipped: Record<string, number>; languages: string[] };
}

export type Role = "ai" | "backend" | "devops" | "fullstack";
export type Level = "simple" | "medium" | "high";

export const ROLES: Record<Role, string> = {
  ai: "AI / GenAI",
  backend: "Backend",
  devops: "DevOps / Cloud",
  fullstack: "Full stack",
};
export const LEVELS: Record<Level, string> = { simple: "Simple", medium: "Medium", high: "High" };

export interface Session {
  id: number;
  project_id: number;
  project_name: string;
  role: Role;
  level: Level;
  status: "preparing" | "failed" | "active" | "completed";
  error: string | null;
  retry_at: string | null;
  created_at: string;
  total: number;
  verdicts: Verdict[];
  current: {
    id: number;
    position: number;
    kind: string;
    text: string;
    answer_text: string | null;
    answer_status: string | null;
  } | null;
}

export type Verdict = "Clear" | "Partly clear" | "Gap";

export interface CodeSource {
  type: "code";
  path: string;
  start: number;
  end: number;
  url: string;
  snippet: string;
}

export interface Answer {
  question_id: number;
  position: number;
  kind: string;
  question: string;
  area: string;
  text: string;
  status: "pending" | "judging" | "judged";
  verdict: Verdict | null;
  reason: string | null;
  recommended_answer: string | null;
  source: CodeSource | null;
  error: string | null;
  retry_at: string | null;
}
