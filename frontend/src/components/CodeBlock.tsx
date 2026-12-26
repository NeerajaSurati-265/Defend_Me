import type { CodeSource } from "../api";

export function CodeBlock({ source }: { source: CodeSource }) {
  const lines = source.snippet.split("\n");
  return (
    <figure className="code">
      <figcaption>
        <a href={source.url} target="_blank" rel="noreferrer">
          {source.path}
        </a>{" "}
        <span className="soft">
          lines {source.start} to {source.end}
        </span>
      </figcaption>
      <pre tabIndex={0} aria-label={`Code from ${source.path}`}>
        <code>
          {lines.map((line, i) => (
            <span key={i} className="code-line" data-line={source.start + i}>
              {line || " "}
              {"\n"}
            </span>
          ))}
        </code>
      </pre>
    </figure>
  );
}
