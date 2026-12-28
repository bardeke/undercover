import { useCallback } from "react";
import { listSteps, type Step } from "./api";
import { moment } from "./format";
import { POLL_MS, useApi } from "./useApi";

const LABELS: Record<Step["kind"], string> = {
  tool_call: "Called",
  tool_result: "Result",
  message: "Agent",
  read: "Read",
  failed: "Failed",
};

function pretty(text: string): string {
  try {
    return JSON.stringify(JSON.parse(text), null, 2);
  } catch {
    return text;
  }
}

function StepText({ step }: Readonly<{ step: Step }>) {
  if (step.kind === "tool_call") {
    return <code className="mono">{step.text}</code>;
  }
  if (step.kind === "tool_result") {
    const split = step.text.indexOf(": ");
    const tool = step.text.slice(0, split);
    return (
      <details>
        <summary>
          <span className="mono">{tool}</span> returned
        </summary>
        <pre>{pretty(step.text.slice(split + 2))}</pre>
      </details>
    );
  }
  return <span>{step.text}</span>;
}

// Each section the agent read, once, in the order it first read them.
function ReadingPanel({ steps }: Readonly<{ steps: Step[] }>) {
  const read = [
    ...new Set(
      steps.filter((step) => step.kind === "read").map((step) => step.text),
    ),
  ];
  return (
    <section className="panel" aria-label="What the agent read">
      <h2>What the agent read</h2>
      {read.length === 0 ? (
        <p className="muted">No sections read yet.</p>
      ) : (
        <ul className="reading">
          {read.map((text) => (
            <li key={text}>{text}</li>
          ))}
        </ul>
      )}
    </section>
  );
}

export function StepsPanel({ claimId }: Readonly<{ claimId: string }>) {
  const load = useCallback(() => listSteps(claimId), [claimId]);
  const { data: steps } = useApi(load, POLL_MS);
  return (
    <>
      <ReadingPanel steps={steps ?? []} />
      <section className="panel" aria-label="The agent's steps">
        <h2>The agent's steps</h2>
        {!steps?.length ? (
          <p className="muted">The agent hasn't worked this claim yet.</p>
        ) : (
          <ol className="steps">
            {steps.map((step) => (
              <li key={step.step_id} className={step.kind}>
                <span className="when mono">{moment(step.created_at)}</span>
                <span className="kind">{LABELS[step.kind]}</span>
                <StepText step={step} />
              </li>
            ))}
          </ol>
        )}
      </section>
    </>
  );
}
