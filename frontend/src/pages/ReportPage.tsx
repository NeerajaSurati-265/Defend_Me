import { Fragment, useEffect, useState } from "react";
import { Link, useParams } from "react-router";
import { call, LEVELS, ROLES, type Answer, type Report } from "../api";
import { Marks, TotalCounts } from "../components/Counts";
import { Feedback } from "../components/Feedback";
import { clock, shortDate } from "../components/format";
import { Rich } from "../components/Rich";
import { Section } from "../components/Section";
import { Problem, Working } from "../components/States";
import { useLoad } from "../components/useLoad";
import { VerdictMark } from "../components/VerdictMark";

export function ReportPage() {
  const { id } = useParams();
  const { data: report, error, reload, setData } = useLoad<Report>(`/reports/${id}`);
  const [writing, setWriting] = useState(false);
  const [failed, setFailed] = useState<string | null>(null);

  async function write() {
    setWriting(true);
    setFailed(null);
    try {
      setData(await call<Report>(`/reports/${id}`, "POST"));
    } catch (problem) {
      setFailed((problem as Error).message);
    }
    setWriting(false);
  }

  const needsWriting = report?.session_status === "completed" && report.status === "none";
  useEffect(() => {
    if (needsWriting) void write();
  }, [needsWriting]);

  // Another tab may be writing it.
  const elsewhere = report?.status === "writing" && !writing;
  useEffect(() => {
    if (!elsewhere) return;
    const timer = setInterval(reload, 2000);
    return () => clearInterval(timer);
  }, [elsewhere, reload]);

  if (error) return <Problem message={error} onRetry={reload} />;
  if (!report) return <Working>Loading the report</Working>;
  if (report.session_status !== "completed") {
    return (
      <div className="notice">
        <p>This interview isn't finished, so there is no report yet.</p>
        <Link className="button" to={`/interviews/${report.session_id}`}>
          Continue the interview
        </Link>
      </div>
    );
  }
  return (
    <article className="report stack-lg">
      <title>{`Report: ${report.project_name} · Defend It`}</title>
      <header className="stack">
        <h1>How you defended {report.project_name.split("/")[1]}</h1>
        <p className="soft">
          {ROLES[report.role]}, {LEVELS[report.level]}
          {report.completed_at && `, ${shortDate(report.completed_at)}`}
        </p>
        {report.counts && <TotalCounts tally={report.counts.all} />}
        {report.content && (
          <p className="lead reading">
            <Rich text={report.content.summary} />
          </p>
        )}
        <div className="row no-print">
          <button type="button" className="button quiet" onClick={() => window.print()}>
            Print or save as PDF
          </button>
          <Link to={`/projects/${report.project_id}`}>Back to the project</Link>
        </div>
      </header>

      {(writing || elsewhere) && (
        <Working>Writing the explanations. This can take up to a minute.</Working>
      )}
      {!writing && !elsewhere && !report.content && (failed || report.status === "counted") && (
        <div className="notice error" role="alert">
          <p>{failed ?? report.error ?? "The explanations are not written yet. Your answers and results are saved."}</p>
          {report.retry_at && <p>You can continue after {clock(report.retry_at)}.</p>}
          <button type="button" className="button" onClick={write}>
            Write the explanations
          </button>
        </div>
      )}

      {report.counts && (
        <Section title="Results by area">
          <ul className="areas">
            {report.counts.areas.map((area) => (
              <li key={area.area}>
                <span>{area.area}</span>
                <Marks tally={area} />
                <span className={area.total ? "" : "soft"}>
                  {area.total ? `${area.clear} of ${area.total} clear` : "Not asked"}
                </span>
              </li>
            ))}
          </ul>
        </Section>
      )}
      {report.content && <Explanations report={report} content={report.content} />}
      {report.answers.length > 0 && (
        <Section title="All answers">
          <Answers answers={report.answers} />
        </Section>
      )}
      {report.tokens_used > 0 && (
        <p className="soft tiny">This interview used {report.tokens_used.toLocaleString()} AI tokens.</p>
      )}
    </article>
  );
}

function Explanations({ report, content }: { report: Report; content: NonNullable<Report["content"]> }) {
  const byPosition = new Map(report.answers.map((answer) => [answer.position, answer]));
  return (
    <>
      <Section title="What you did well">
        {content.did_well.length === 0 && (
          <p className="soft">Nothing stood out this time. Clear answers will be quoted here.</p>
        )}
        <ul className="stack">
          {content.did_well.map((item) => (
            <li key={item.position} className="did-well">
              <blockquote>{item.quote}</blockquote>
              <p>
                <Rich text={item.point} /> <QuestionLink position={item.position} />
              </p>
            </li>
          ))}
        </ul>
      </Section>
      <Section title="Improve first">
        {content.improve.length === 0 && <p className="soft">Every answer was clear. Try a harder level next.</p>}
        <ol className="improve">
          {content.improve.map((item, i) => (
            <li key={item.position}>
              <span className="number" aria-hidden="true">
                {i + 1}
              </span>
              <div className="stack">
                <h3>
                  <Rich text={byPosition.get(item.position)?.question ?? ""} />{" "}
                  <QuestionLink position={item.position} />
                </h3>
                <dl className="facts">
                  <dt>What went wrong</dt>
                  <dd>
                    <Rich text={item.what_went_wrong} />
                  </dd>
                  <dt>Why it matters</dt>
                  <dd>
                    <Rich text={item.why_it_matters} />
                  </dd>
                  <ReadThis answer={byPosition.get(item.position)} />
                  <dt>Practise</dt>
                  <dd>
                    <Rich text={item.practice_question} />
                  </dd>
                </dl>
              </div>
            </li>
          ))}
        </ol>
      </Section>
      {report.counts!.resume_checked > 0 && (
        <Section title="Resume lines at risk">
          {content.resume.length === 0 && (
            <p>None. The code supports every line, and you defended the ones you were asked about.</p>
          )}
          <ul className="stack">
            {content.resume.map((risk) => (
              <li key={risk.bullet} className="stack-tight">
                <p>
                  <strong>{risk.bullet}</strong>
                </p>
                <p className="soft">
                  {risk.reason} {risk.position && <QuestionLink position={risk.position} />}
                </p>
                {risk.safer_wording && <p>Safer: {risk.safer_wording}</p>}
              </li>
            ))}
          </ul>
        </Section>
      )}
      <Section title="English and clarity">
        <p className="lead">
          <Rich text={content.english_habit} />
        </p>
        {report.counts!.english.checked > 0 && (
          <p className="soft">
            You started with the point in {report.counts!.english.starts_with_point} of{" "}
            {report.counts!.english.checked} answers, and {report.counts!.english.easy_to_follow} of{" "}
            {report.counts!.english.checked} were easy to follow.
          </p>
        )}
      </Section>
      <Compared compared={report.counts!.compared} />
      <Section title="Tomorrow">
        <p className="lead">
          <Rich text={content.next_step} />
        </p>
      </Section>
    </>
  );
}

function Compared({ compared }: { compared: NonNullable<Report["counts"]>["compared"] }) {
  const groups: [string, string[]][] = [
    ["Fixed", compared.fixed],
    ["Still open", compared.still_open],
    ["New", compared.new],
  ];
  return (
    <Section title="Compared with last time">
      {compared.first && <p className="soft">This is your first interview for this project.</p>}
      <dl className="facts">
        {groups
          .filter(([name]) => !compared.first || name === "New")
          .map(([name, topics]) => (
            <Fragment key={name}>
              <dt>{name}</dt>
              <dd>{topics.length ? topics.join(", ") : "None"}</dd>
            </Fragment>
          ))}
      </dl>
    </Section>
  );
}

function ReadThis({ answer }: { answer?: Answer }) {
  if (!answer?.source) return null;
  return (
    <>
      <dt>Read</dt>
      <dd>
        <a href={answer.source.url} target="_blank" rel="noreferrer">
          <code>{answer.source.path}</code>
        </a>
        , lines {answer.source.start} to {answer.source.end}
        {answer.source.docs && (
          <>
            {" and the "}
            <a href={answer.source.docs.url} target="_blank" rel="noreferrer">
              {answer.source.docs.library} docs
            </a>
          </>
        )}
      </dd>
    </>
  );
}

function openAnswer(position: number) {
  const item = document.getElementById(`answer-${position}`) as HTMLDetailsElement | null;
  if (item) item.open = true;
}

function QuestionLink({ position }: { position: number }) {
  return (
    <a href={`#answer-${position}`} className="small question-link" onClick={() => openAnswer(position)}>
      Question {position}
    </a>
  );
}

function Answers({ answers }: { answers: Answer[] }) {
  // A closed <details> would be missing from the PDF, so open them all while printing.
  useEffect(() => {
    let closed: HTMLDetailsElement[] = [];
    const before = () => {
      closed = [...document.querySelectorAll<HTMLDetailsElement>(".answers details:not([open])")];
      closed.forEach((item) => (item.open = true));
    };
    const after = () => closed.forEach((item) => (item.open = false));
    window.addEventListener("beforeprint", before);
    window.addEventListener("afterprint", after);
    return () => {
      window.removeEventListener("beforeprint", before);
      window.removeEventListener("afterprint", after);
    };
  }, []);

  return (
    <div className="answers">
      {answers.map((answer) => (
        <details key={answer.position} id={`answer-${answer.position}`}>
          <summary>
            <span className="answer-number">{answer.position}</span>
            <span className="answer-question">
              <Rich text={answer.question} />
            </span>
            <VerdictMark verdict={answer.verdict!} />
          </summary>
          <Feedback answer={answer} />
        </details>
      ))}
    </div>
  );
}
