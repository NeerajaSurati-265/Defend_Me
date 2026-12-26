import { Link } from "react-router";
import type { HistoryItem } from "../api";
import { HistoryList } from "../components/HistoryList";
import { Problem, Working } from "../components/States";
import { useLoad } from "../components/useLoad";

export function History() {
  const { data: items, error, reload } = useLoad<HistoryItem[]>("/history");
  return (
    <div className="stack-lg">
      <title>History · Defend It</title>
      <h1>Your interviews</h1>
      {error && <Problem message={error} onRetry={reload} />}
      {!items && !error && <Working>Loading your interviews</Working>}
      {items?.length === 0 && (
        <div className="notice">
          <p>No interviews yet. Your reports will be kept here.</p>
          <Link to="/new" className="button">
            Start an interview
          </Link>
        </div>
      )}
      {items && items.length > 0 && <HistoryList items={items} />}
    </div>
  );
}
