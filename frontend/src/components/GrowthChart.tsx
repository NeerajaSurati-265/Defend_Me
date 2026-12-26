import { useEffect, useRef, useState, type KeyboardEvent, type PointerEvent } from "react";
import type { GrowthPoint, Verdict } from "../api";
import { shortDate } from "./format";
import { VerdictShape } from "./VerdictMark";

const SERIES: { key: "clear" | "partly" | "gap"; verdict: Verdict; label: string }[] = [
  { key: "clear", verdict: "Clear", label: "Clear" },
  { key: "partly", verdict: "Partly clear", label: "Partly clear" },
  { key: "gap", verdict: "Gap", label: "Gap" },
];
const HEIGHT = 260;
const PAD = { top: 12, right: 20, bottom: 34, left: 34 };
const MAX = 10;

export function GrowthChart({ points }: { points: GrowthPoint[] }) {
  const box = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(640);
  const [active, setActive] = useState<number | null>(null);

  useEffect(() => {
    if (!box.current || typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(([entry]) => setWidth(entry!.contentRect.width));
    observer.observe(box.current);
    return () => observer.disconnect();
  }, []);

  const inner = width - PAD.left - PAD.right;
  const x = (i: number) => PAD.left + (points.length === 1 ? inner / 2 : (i / (points.length - 1)) * inner);
  const y = (count: number) => PAD.top + (1 - count / MAX) * (HEIGHT - PAD.top - PAD.bottom);
  const labelEvery = Math.ceil(points.length / Math.max(Math.floor(inner / 44), 1));

  function follow(event: PointerEvent<SVGSVGElement>) {
    const left = event.clientX - event.currentTarget.getBoundingClientRect().left - PAD.left;
    const nearest = Math.round((left / inner) * (points.length - 1));
    setActive(Math.min(Math.max(nearest, 0), points.length - 1));
  }
  function step(event: KeyboardEvent) {
    const move = { ArrowLeft: -1, ArrowRight: 1 }[event.key];
    if (!move) return;
    event.preventDefault();
    setActive((now) => Math.min(Math.max((now ?? (move > 0 ? -1 : points.length)) + move, 0), points.length - 1));
  }

  const shown = active === null ? null : points[active];
  return (
    <figure className="chart">
      <ul className="legend small">
        {SERIES.map((s) => (
          <li key={s.key}>
            <VerdictShape verdict={s.verdict} size={12} /> {s.label}
          </li>
        ))}
      </ul>
      <div className="chart-box" ref={box}>
        <svg
          width={width}
          height={HEIGHT}
          role="img"
          tabIndex={0}
          aria-label="Clear, partly clear and gap answers in each interview. The same numbers are in the table below."
          onPointerMove={follow}
          onPointerLeave={() => setActive(null)}
          onKeyDown={step}
          onBlur={() => setActive(null)}
        >
          {[0, 5, 10].map((tick) => (
            <g key={tick}>
              <line className="grid" x1={PAD.left} x2={width - PAD.right} y1={y(tick)} y2={y(tick)} />
              <text className="tick" x={PAD.left - 10} y={y(tick)} dy="0.35em" textAnchor="end">
                {tick}
              </text>
            </g>
          ))}
          {points.map(
            (p, i) =>
              i % labelEvery === 0 && (
                <text key={p.id} className="tick" x={x(i)} y={HEIGHT - 10} textAnchor="middle">
                  {i + 1}
                </text>
              ),
          )}
          {active !== null && (
            <line className="crosshair" x1={x(active)} x2={x(active)} y1={PAD.top} y2={HEIGHT - PAD.bottom} />
          )}
          {SERIES.map((s) => (
            <g key={s.key} className={`series ${s.key}`}>
              <polyline points={points.map((p, i) => `${x(i)},${y(p[s.key])}`).join(" ")} />
              {points.map((p, i) => (
                <Marker key={p.id} kind={s.key} x={x(i)} y={y(p[s.key])} />
              ))}
            </g>
          ))}
        </svg>
        {shown && active !== null && (
          <div
            className="tooltip small"
            role="status"
            style={x(active) > width / 2 ? { right: width - x(active) + 12 } : { left: x(active) + 12 }}
          >
            <strong>Interview {active + 1}</strong>
            <span className="soft">{shortDate(shown.date)}</span>
            {SERIES.map((s) => (
              <span key={s.key} className="tooltip-row">
                <VerdictShape verdict={s.verdict} size={12} /> {s.label} <strong>{shown[s.key]}</strong>
              </span>
            ))}
          </div>
        )}
      </div>
      <figcaption className="soft tiny">Number of answers in each interview, first to latest.</figcaption>
      <details>
        <summary>Show as a table</summary>
        <table>
          <thead>
            <tr>
              <th scope="col">Interview</th>
              {SERIES.map((s) => (
                <th scope="col" key={s.key}>
                  {s.label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {points.map((p, i) => (
              <tr key={p.id}>
                <th scope="row">
                  {i + 1}, {shortDate(p.date)}
                </th>
                {SERIES.map((s) => (
                  <td key={s.key}>{p[s.key]}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </figure>
  );
}

/** The same shapes as the verdicts, so lines can be told apart without colour. */
function Marker({ kind, x, y }: { kind: "clear" | "partly" | "gap"; x: number; y: number }) {
  if (kind === "clear") return <circle className="solid" cx={x} cy={y} r={5} />;
  if (kind === "partly") {
    return (
      <>
        <circle className="open" cx={x} cy={y} r={5} />
        <path className="half" d={`M${x} ${y - 5}a5 5 0 0 1 0 10z`} />
      </>
    );
  }
  return <path className="open" d={`M${x} ${y - 6}l6 11h-12z`} />;
}
