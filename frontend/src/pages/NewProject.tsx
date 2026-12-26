import { ProjectList } from "../components/ProjectList";
import { RepoForm } from "../components/RepoForm";
import { Section } from "../components/Section";
import { Problem, Working } from "../components/States";
import { useLoad } from "../components/useLoad";
import type { ProjectSummary } from "../api";

export function NewProject() {
  const { data: projects, error, reload } = useLoad<ProjectSummary[]>("/projects");
  return (
    <div className="stack-lg">
      <title>Start an interview · Defend It</title>
      <div className="stack">
        <h1>Which project will you defend?</h1>
        <RepoForm />
      </div>
      {error && <Problem message={error} onRetry={reload} />}
      {!projects && !error && <Working>Loading your projects</Working>}
      {projects && projects.length > 0 && (
        <Section title="Your projects">
          <ProjectList projects={projects} />
        </Section>
      )}
    </div>
  );
}
