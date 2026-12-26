import { Link } from "react-router";
import { LEVELS, ROLES, type HistoryItem } from "../api";
import { Marks } from "./Counts";
import { shortDate } from "./format";

export function HistoryList({ items, showProject = true }: { items: HistoryItem[]; showProject?: boolean }) {
  return (
    <ul className="list">
      {items.map((item) => {
        const done = item.status === "completed";
        const kind = `${ROLES[item.role]}, ${LEVELS[item.level]}`;
        return (
          <li key={item.id}>
            <span className="stack-tight">
              <Link to={done ? `/reports/${item.id}` : `/interviews/${item.id}`} className="list-main">
                {showProject ? item.project_name : kind}
              </Link>
              <span className="soft small">
                {showProject && `${kind}, `}
                {shortDate(item.created_at)}
              </span>
            </span>
            <span className="history-result small">
              {done ? (
                <>
                  <Marks tally={{ ...item, total: item.answered }} />
                  {item.clear} of {item.answered} clear
                </>
              ) : (
                <span className="soft">
                  {item.status === "active" ? `Continue at question ${item.answered + 1}` : "Not ready yet"}
                </span>
              )}
            </span>
          </li>
        );
      })}
    </ul>
  );
}
