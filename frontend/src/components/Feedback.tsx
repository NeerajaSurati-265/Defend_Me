import type { Answer } from "../api";
import { CodeBlock } from "./CodeBlock";
import { Rich } from "./Rich";
import { VerdictMark } from "./VerdictMark";

export function Feedback({ answer, showAnswer = true }: { answer: Answer; showAnswer?: boolean }) {
  if (!answer.verdict) return null;
  return (
    <div className="feedback">
      <div className="stack feedback-head">
        <VerdictMark verdict={answer.verdict} large />
        <p>
          <Rich text={answer.reason ?? ""} />
        </p>
      </div>
      {answer.source && (
        <div className="feedback-part">
          <h3>Where this question came from</h3>
          <CodeBlock source={answer.source} />
        </div>
      )}
      <div className="feedback-part">
        <h3>Recommended answer</h3>
        <p className="recommended">
          <Rich text={answer.recommended_answer ?? ""} />
        </p>
        <p className="soft small">Built from your answer and the code. Say it in your own words.</p>
      </div>
      {showAnswer && (
        <div className="feedback-part">
          <h3>What you said</h3>
          <p className="prewrap soft">{answer.text}</p>
        </div>
      )}
    </div>
  );
}
