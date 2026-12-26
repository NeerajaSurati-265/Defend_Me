import type { Tally } from "../api";
import { VerdictShape } from "./VerdictMark";

/** One shape per answer, so a row can be read without counting numbers. */
export function Marks({ tally }: { tally: Tally }) {
  return (
    <span className="marks" aria-hidden="true">
      {Array.from({ length: tally.clear }, (_, i) => (
        <VerdictShape key={`c${i}`} verdict="Clear" size={14} />
      ))}
      {Array.from({ length: tally.partly }, (_, i) => (
        <VerdictShape key={`p${i}`} verdict="Partly clear" size={14} />
      ))}
      {Array.from({ length: tally.gap }, (_, i) => (
        <VerdictShape key={`g${i}`} verdict="Gap" size={14} />
      ))}
    </span>
  );
}

export function TotalCounts({ tally }: { tally: Tally }) {
  return (
    <ul className="totals">
      <li>
        <VerdictShape verdict="Clear" size={18} />
        <strong>{tally.clear}</strong> clear
      </li>
      <li>
        <VerdictShape verdict="Partly clear" size={18} />
        <strong>{tally.partly}</strong> partly clear
      </li>
      <li>
        <VerdictShape verdict="Gap" size={18} />
        <strong>{tally.gap}</strong> {tally.gap === 1 ? "gap" : "gaps"}
      </li>
    </ul>
  );
}
