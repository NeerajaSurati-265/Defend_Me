import type { Project } from "../api";
import { plural } from "./format";

const KINDS = {
  entry: "Entry point",
  core: "Core logic",
  config: "Config",
  test: "Test",
  docs: "Docs",
  other: "Other",
};

const SHOWN = 10;

function FileList({ files }: { files: Project["file_map"]["files"] }) {
  return (
    <ul className="file-list">
      {files.map((file) => (
        <li key={file.path}>
          <code>{file.path}</code>
          <span className="soft tiny">
            {KINDS[file.kind]}, {plural(file.lines, "line")}
          </span>
        </li>
      ))}
    </ul>
  );
}

export function FileMap({ map }: { map: Project["file_map"] }) {
  const read = map.files.filter((f) => f.read);
  const rest = map.files.length - read.length;
  const skipped = Object.entries(map.skipped).sort((a, b) => b[1] - a[1]);
  if (read.length === 0) {
    return (
      <p>
        No source code was found in this repo, so there is nothing to ask about yet. Notebooks are not
        supported. Push some code files, then read the repo again.
      </p>
    );
  }
  return (
    <>
      <p className="soft small">
        Questions come from {plural(read.length, "file")}, most important first.
        {rest > 0 && ` ${plural(rest, "less important file")} not used.`}
      </p>
      <FileList files={read.slice(0, SHOWN)} />
      {read.length > SHOWN && (
        <details>
          <summary>Show {plural(read.length - SHOWN, "more file")}</summary>
          <FileList files={read.slice(SHOWN)} />
        </details>
      )}
      {skipped.length > 0 && (
        <p className="soft small">
          Skipped: {skipped.map(([reason, count]) => `${reason} (${count})`).join(", ")}.
        </p>
      )}
    </>
  );
}
