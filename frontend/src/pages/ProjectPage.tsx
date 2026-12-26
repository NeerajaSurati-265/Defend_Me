import { Link, useParams } from "react-router";
import type { HistoryItem, Project } from "../api";
import { FileMap } from "../components/FileMap";
import { HistoryList } from "../components/HistoryList";
import { InterviewForm } from "../components/InterviewForm";
import { Section } from "../components/Section";
import { Problem, Working } from "../components/States";
import { useLoad } from "../components/useLoad";

export function ProjectPage() {
  const { id } = useParams();
  const { data: project, error, reload } = useLoad<Project>(`/projects/${id}`);
  const { data: history } = useLoad<HistoryItem[]>(`/history?project_id=${id}`);
  if (error) return <Problem message={error} onRetry={reload} />;
  if (!project) return <Working>Loading the project</Working>;
  return (
    <div className="stack-lg">
      <title>{`${project.name} · Defend It`}</title>
      <div className="stack">
        <h1>{project.name}</h1>
        <p className="soft">
          {project.file_map.languages.slice(0, 4).join(", ") || "No code found"}, read at commit{" "}
          <a href={`${project.repo_url}/tree/${project.commit_sha}`}>
            <code>{project.commit_sha.slice(0, 7)}</code>
          </a>
        </p>
        {project.live_url && (
          <p className="soft small">
            Live app:{" "}
            <a href={project.live_url} target="_blank" rel="noreferrer">
              {project.live_url.replace(/^https?:\/\//, "")}
            </a>
            {project.live_note && `. ${project.live_note}`}
          </p>
        )}
      </div>
      <Section title="New interview">
        <InterviewForm projectId={project.id} />
      </Section>
      {history && history.length > 0 && (
        <Section title="Interviews">
          <HistoryList items={history} showProject={false} />
          <p>
            <Link to={`/projects/${id}/growth`}>See your growth on this project</Link>
          </p>
        </Section>
      )}
      <Section title="Files">
        <FileMap map={project.file_map} />
      </Section>
    </div>
  );
}
