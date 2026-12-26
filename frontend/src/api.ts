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
  live_url: string | null;
  live_note: string | null;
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
    follow_ups: FollowUp[];
  } | null;
}

export type Verdict = "Clear" | "Partly clear" | "Gap";

export interface CodeSource {
  type: "code" | "docs";
  docs?: { library: string; title: string; url: string; quote: string };
  path: string;
  start: number;
  end: number;
  url: string;
  snippet: string;
}

export interface FollowUp {
  id: number;
  text: string;
  answer_text: string | null;
}

export interface Clarity {
  starts_with_point: boolean;
  easy_to_follow: boolean;
  fixes: { original: string; better: string; why: string }[];
  clearer_version: string;
}

export interface Answer {
  question_id: number;
  position: number;
  kind: string;
  question: string;
  area: string;
  text: string;
  follow_ups: FollowUp[];
  status: "pending" | "judging" | "follow_up" | "judged";
  verdict: Verdict | null;
  reason: string | null;
  recommended_answer: string | null;
  source: CodeSource | null;
  clarity: Clarity | null;
  error: string | null;
  retry_at: string | null;
}

export interface Tally {
  clear: number;
  partly: number;
  gap: number;
  total: number;
}

export interface Report {
  session_id: number;
  project_id: number;
  project_name: string;
  role: Role;
  level: Level;
  session_status: string;
  completed_at: string | null;
  status: "none" | "counted" | "writing" | "done";
  counts: {
    all: Tally;
    areas: (Tally & { area: string })[];
    compared: { first: boolean; fixed: string[]; still_open: string[]; new: string[] };
    resume_checked: number;
    english: { checked: number; starts_with_point: number; easy_to_follow: number };
  } | null;
  content: {
    summary: string;
    did_well: { position: number; quote: string; point: string }[];
    improve: {
      position: number;
      what_went_wrong: string;
      why_it_matters: string;
      practice_question: string;
    }[];
    resume: { bullet: string; reason: string; position: number | null; safer_wording: string | null }[];
    english_habit: string;
    next_step: string;
  } | null;
  answers: Answer[];
  tokens_used: number;
  error: string | null;
  retry_at: string | null;
}

export interface HistoryItem {
  id: number;
  project_id: number;
  project_name: string;
  role: Role;
  level: Level;
  status: Session["status"];
  created_at: string;
  answered: number;
  clear: number;
  partly: number;
  gap: number;
}

export interface Gap {
  id: number;
  project_id: number;
  project_name: string;
  topic: string;
  area: string;
  question: string;
  source: CodeSource | null;
  status: "open" | "fixed";
  times_missed: number;
  clear_count: number;
  keeps_coming_back: boolean;
}

export interface Daily {
  id: string;
  kind: "gap" | "general";
  question: string;
  area: string;
  project_name?: string;
  reviewed?: boolean;
  date: string;
  answered: boolean;
  answer_text: string | null;
  explanation?: string;
  points?: string[];
  source?: CodeSource | null;
}

interface Walkthrough {
  session_id: number;
  date: string;
  text: string;
  verdict: Verdict;
}

export interface GrowthPoint extends Tally {
  id: number;
  date: string;
}

export interface Growth {
  project_id: number;
  project_name: string;
  role: Role;
  level: Level;
  choices: { role: Role; level: Level; interviews: number }[];
  interviews: GrowthPoint[];
  target: number;
  stage: "none" | "start" | "too_few" | "trend";
  change: number | null;
  areas: {
    area: string;
    first: { clear: number; total: number };
    latest: { clear: number; total: number };
  }[];
  to_improve: {
    clear: number;
    more_needed: number;
    areas_behind: { area: string; not_clear: number; gap: number; total: number }[];
  } | null;
  walkthrough: { first: Walkthrough; latest: Walkthrough | null } | null;
  gaps: { fixed: Gap[]; keep_coming_back: Gap[]; open: Gap[] };
}
