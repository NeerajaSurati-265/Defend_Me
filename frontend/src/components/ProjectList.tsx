import { Link } from "react-router";
import type { ProjectSummary } from "../api";
import { shortDate } from "./format";

export function ProjectList({ projects }: { projects: ProjectSummary[] }) {
  return (
    <ul className="list">
      {projects.map((project) => (
        <li key={project.id}>
          <Link to={`/projects/${project.id}`} className="list-main">
            {project.name}
          </Link>
          <span className="soft small">Read {shortDate(project.updated_at)}</span>
        </li>
      ))}
    </ul>
  );
}
