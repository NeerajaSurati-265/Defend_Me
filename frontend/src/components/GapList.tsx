import type { Gap } from "../api";
import { plural } from "./format";

export function GapList({ gaps, showProject = false }: { gaps: Gap[]; showProject?: boolean }) {
  return (
    <ul className="list">
      {gaps.map((gap) => (
        <li key={gap.id}>
          <span className="stack-tight">
            <span className="list-main">{gap.topic}</span>
            <span className="soft small">
              {gap.source ? (
                <a href={gap.source.url} target="_blank" rel="noreferrer">
                  {gap.source.path}
                </a>
              ) : (
                gap.area
              )}
              {showProject && `, ${gap.project_name}`}
            </span>
          </span>
          <span className="soft small">
            Missed {plural(gap.times_missed, "time")}
            {gap.status === "open" && `, ${gap.clear_count} of 2 clear answers`}
          </span>
        </li>
      ))}
    </ul>
  );
}
