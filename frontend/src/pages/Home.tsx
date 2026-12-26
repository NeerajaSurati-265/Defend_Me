import { Link } from "react-router";
import { LEVELS, ROLES, type Gap, type Growth, type HistoryItem } from "../api";
import { DailyQuestion } from "../components/DailyQuestion";
import { plural } from "../components/format";
import { GapList } from "../components/GapList";
import { Section } from "../components/Section";
import { useLoad } from "../components/useLoad";

export function Home() {
  const { data: history } = useLoad<HistoryItem[]>("/history");
  const { data: gaps } = useLoad<Gap[]>("/gaps");
  const { data: growth } = useLoad<Growth | null>("/growth");
  const unfinished = history?.find((item) => item.status === "active");

  return (
    <div className="stack-lg">
      <title>Defend It</title>
      <header className="stack">
        <h1>You built it. Can you defend it?</h1>
        <p className="soft reading">
          Paste a public repo. The app reads the code, asks 10 questions about it, and shows you what to improve.
        </p>
        <div className="row">
          {unfinished && (
            <Link to={`/interviews/${unfinished.id}`} className="button">
              Continue at question {unfinished.answered + 1}
            </Link>
          )}
          <Link to="/new" className={unfinished ? "button quiet" : "button"}>
            Start an interview
          </Link>
        </div>
      </header>
      <Section title="Question of the day">
        <DailyQuestion />
      </Section>
      {history && history.length > 0 && gaps && (
        <Section title="Open gaps">
          {gaps.length === 0 ? (
            <p className="soft">No open gaps. Anything you can't explain in an interview will appear here.</p>
          ) : (
            <>
              <GapList gaps={gaps.slice(0, 4)} showProject />
              <p className="soft small">
                {gaps.length > 4 && `${gaps.length - 4} more. `}Up to 3 come back in your next interview.
              </p>
            </>
          )}
        </Section>
      )}
      {growth && <GrowthSummary growth={growth} />}
    </div>
  );
}

function GrowthSummary({ growth }: { growth: Growth }) {
  const { clear, more_needed } = growth.to_improve!;
  return (
    <Section title="Growth">
      <p className="lead">
        {clear} of 10 clear in your latest interview
        {more_needed > 0 ? `, ${more_needed} more to reach your target.` : ". Target reached."}
      </p>
      <p className="soft small">
        {growth.project_name}, {ROLES[growth.role]}, {LEVELS[growth.level]},{" "}
        {plural(growth.interviews.length, "interview")}.{" "}
        <Link to={`/projects/${growth.project_id}/growth?role=${growth.role}&level=${growth.level}`}>
          See My Growth
        </Link>
      </p>
    </Section>
  );
}
