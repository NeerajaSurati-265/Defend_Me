import type { ReactNode } from "react";

/** A section with its heading in the margin column. */
export function Section({ title, children }: { title: ReactNode; children: ReactNode }) {
  return (
    <section className="script">
      <div className="margin">
        <h2>{title}</h2>
      </div>
      <div className="stack">{children}</div>
    </section>
  );
}
