import { useState } from "react";
import { Link, Navigate, useParams, useSearchParams } from "react-router";
import { call, LEVELS, ROLES, type Growth, type Level, type Role } from "../api";
import { TotalCounts } from "../components/Counts";
import { plural, shortDate } from "../components/format";
import { GapList } from "../components/GapList";
import { GrowthChart } from "../components/GrowthChart";
import { Section } from "../components/Section";
import { Problem, Working } from "../components/States";
import { useLoad } from "../components/useLoad";
import { VerdictMark } from "../components/VerdictMark";

/** /growth opens the project of the latest interview. */
export function GrowthEntry() {
  const { data, loaded, error, reload } = useLoad<Growth | null>("/growth");
  if (error) return <Problem message={error} onRetry={reload} />;
  if (!loaded) return <Working>Loading your growth</Working>;
  if (data) {
    return <Navigate replace to={`/projects/${data.project_id}/growth?role=${data.role}&level=${data.level}`} />;
  }
  return (
    <div className="stack">
      <title>My Growth · Defend It</title>
      <h1>My Growth</h1>
      <NoInterviews />
    </div>
  );
}

function NoInterviews({ projectId }: { projectId?: number }) {
  return (
    <div className="notice">
      <p>Finish one interview to set your starting point. Your progress will be shown here.</p>
      <Link className="button" to={projectId ? `/projects/${projectId}` : "/new"}>
        Start an interview
      </Link>
    </div>
  );
}

const STAGE_TEXT = {
  none: "",
  start: "This is your starting point. The next interviews will be compared with it.",
  too_few: "Two interviews are too few to call it a trend. One more will show the direction.",
  trend: "",
};

export function changeText(change: number): string {
  if (change === 0) return "The same number of clear answers as in your first interview.";
  const count = Math.abs(change);
  return `${count} ${change > 0 ? "more" : "fewer"} clear ${count === 1 ? "answer" : "answers"} than in your first interview.`;
}

export function GrowthPage() {
  const { id } = useParams();
  const [search, setSearch] = useSearchParams();
  const query = search.get("role") && search.get("level") ? `?role=${search.get("role")}&level=${search.get("level")}` : "";
  const { data: growth, error, reload, setData } = useLoad<Growth>(`/projects/${id}/growth${query}`);
  if (error) return <Problem message={error} onRetry={reload} />;
  if (!growth) return <Working>Loading your growth</Working>;

  const latest = growth.interviews.at(-1);
  const choose = (role: Role, level: Level) => setSearch({ role, level }, { replace: true });
  return (
    <div className="stack-lg">
      <title>{`My Growth: ${growth.project_name} · Defend It`}</title>
      <header className="stack">
        <h1>My Growth</h1>
        <p className="soft">
          <Link to={`/projects/${growth.project_id}`}>{growth.project_name}</Link>
        </p>
        <div className="filters">
          <label>
            Role
            <select value={growth.role} onChange={(e) => choose(e.target.value as Role, growth.level)}>
              {(Object.keys(ROLES) as Role[]).map((key) => (
                <option key={key} value={key}>
                  {ROLES[key]}
                </option>
              ))}
            </select>
          </label>
          <label>
            Level
            <select value={growth.level} onChange={(e) => choose(growth.role, e.target.value as Level)}>
              {(Object.keys(LEVELS) as Level[]).map((key) => (
                <option key={key} value={key}>
                  {LEVELS[key]}
                </option>
              ))}
            </select>
          </label>
        </div>
        <p className="soft small">Only interviews with the same role and level are compared.</p>
      </header>

      {growth.stage === "none" && (
        <>
          <NoInterviews projectId={growth.project_id} />
          {growth.choices.length > 0 && (
            <ul className="stack-tight">
              {growth.choices.map((c) => (
                <li key={c.role + c.level}>
                  <button type="button" className="link-button" onClick={() => choose(c.role, c.level)}>
                    See {ROLES[c.role]}, {LEVELS[c.level]} ({plural(c.interviews, "interview")})
                  </button>
                </li>
              ))}
            </ul>
          )}
        </>
      )}

      {latest && (
        <>
          <Section title="Progress">
            <p className="lead">{growth.change === null ? STAGE_TEXT[growth.stage] : changeText(growth.change)}</p>
            {growth.stage === "start" ? <TotalCounts tally={latest} /> : <GrowthChart points={growth.interviews} />}
          </Section>
          <Section title="How much to improve">
            <ToImprove key={`${growth.role}-${growth.level}`} growth={growth} onSaved={setData} />
          </Section>
          <Section title={growth.stage === "start" ? "By area" : "By area, first and latest"}>
            <ul className="areas compare">
              {growth.areas.map((area) => (
                <li key={area.area}>
                  <span>{area.area}</span>
                  <span className="soft">{areaText(area, growth.stage === "start")}</span>
                </li>
              ))}
            </ul>
          </Section>
          {growth.walkthrough && <Walkthroughs walkthrough={growth.walkthrough} />}
        </>
      )}
      <GapGroups gaps={growth.gaps} />
    </div>
  );
}

export function areaText(area: Growth["areas"][number], single: boolean): string {
  const say = ({ clear, total }: { clear: number; total: number }) =>
    total ? `${clear} of ${total} clear` : "not asked";
  if (!area.latest.total && (single || !area.first.total)) return "Not asked yet";
  const text = single ? say(area.latest) : `${say(area.first)}, now ${say(area.latest)}`;
  return text[0]!.toUpperCase() + text.slice(1);
}

function ToImprove({ growth, onSaved }: { growth: Growth; onSaved: (growth: Growth) => void }) {
  const [error, setError] = useState<string | null>(null);
  const { clear, more_needed, areas_behind } = growth.to_improve!;

  async function save(target: number) {
    setError(null);
    try {
      const body = { role: growth.role, level: growth.level, target };
      onSaved(await call<Growth>(`/projects/${growth.project_id}/target`, "PUT", body));
    } catch (problem) {
      setError((problem as Error).message);
    }
  }

  const first = [...growth.gaps.keep_coming_back, ...growth.gaps.open].slice(0, 3);
  return (
    <>
      <div className="filters">
        <label>
          Target
          <select value={growth.target} onChange={(e) => save(Number(e.target.value))}>
            {Array.from({ length: 10 }, (_, i) => i + 1).map((n) => (
              <option key={n} value={n}>
                {n} of 10 clear
              </option>
            ))}
          </select>
        </label>
      </div>
      {error && <Problem message={error} />}
      <p className="lead">
        {more_needed > 0
          ? `${plural(more_needed, "more clear answer")} needed. Your latest interview had ${clear}.`
          : `Target reached. Your latest interview had ${plural(clear, "clear answer")}.`}
      </p>
      {areas_behind.length > 0 && (
        <p>
          Furthest behind:{" "}
          {areas_behind.map((a) => `${a.area} (${a.not_clear} of ${a.total} not clear)`).join(", ")}.
        </p>
      )}
      {first.length > 0 && (
        <>
          <h3>Fix these gaps first</h3>
          <GapList gaps={first} />
        </>
      )}
    </>
  );
}

function Walkthroughs({ walkthrough }: { walkthrough: NonNullable<Growth["walkthrough"]> }) {
  const answers = [
    { title: walkthrough.latest ? "First answer" : "Your answer", answer: walkthrough.first },
    ...(walkthrough.latest ? [{ title: "Latest answer", answer: walkthrough.latest }] : []),
  ];
  return (
    <Section title="“Walk me through this project”">
      <div className="side-by-side">
        {answers.map(({ title, answer }) => (
          <div key={title} className="stack">
            <h3>{title}</h3>
            <p className="soft small">
              <Link to={`/reports/${answer.session_id}`}>{shortDate(answer.date)}</Link>
            </p>
            <VerdictMark verdict={answer.verdict} />
            <p className="prewrap">{answer.text}</p>
          </div>
        ))}
      </div>
      {!walkthrough.latest && <p className="soft small">Your next answer will appear next to this one.</p>}
    </Section>
  );
}

function GapGroups({ gaps }: { gaps: Growth["gaps"] }) {
  const groups = [
    ["Keep coming back", gaps.keep_coming_back],
    ["Still open", gaps.open],
    ["Fixed", gaps.fixed],
  ] as const;
  if (groups.every(([, list]) => list.length === 0)) return null;
  return (
    <Section title="Gaps in this project">
      <p className="soft small">From all roles and levels. Two clear answers in different interviews fix a gap.</p>
      {groups.map(
        ([title, list]) =>
          list.length > 0 && (
            <div key={title} className="stack">
              <h3>
                {title} ({list.length})
              </h3>
              <GapList gaps={list} />
            </div>
          ),
      )}
    </Section>
  );
}
