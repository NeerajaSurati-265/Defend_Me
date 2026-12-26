import type { Verdict } from "../api";

/** Each verdict has its own shape, so colour is never the only sign. */
export function VerdictShape({ verdict, size = 16 }: { verdict: Verdict; size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 16 16" aria-hidden="true" className={`shape ${CLASS[verdict]}`}>
      {verdict === "Clear" && <circle cx="8" cy="8" r="7" fill="currentColor" />}
      {verdict === "Partly clear" && (
        <>
          <circle cx="8" cy="8" r="6" fill="none" stroke="currentColor" strokeWidth="2" />
          <path d="M8 2a6 6 0 0 1 0 12z" fill="currentColor" />
        </>
      )}
      {verdict === "Gap" && <path d="M8 1 15 14.5H1z" fill="none" stroke="currentColor" strokeWidth="2" strokeLinejoin="round" />}
    </svg>
  );
}

const CLASS: Record<Verdict, string> = { Clear: "clear", "Partly clear": "partly", Gap: "gap" };

export function VerdictMark({ verdict, large = false }: { verdict: Verdict; large?: boolean }) {
  return (
    <span className={`verdict ${CLASS[verdict]}${large ? " large" : ""}`}>
      <VerdictShape verdict={verdict} size={large ? 24 : 14} />
      {verdict}
    </span>
  );
}
