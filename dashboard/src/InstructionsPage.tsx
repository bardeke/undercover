import { getInstructions } from "./api";
import { useApi } from "./useApi";

function Panel({
  title,
  markdown,
}: Readonly<{ title: string; markdown: string }>) {
  return (
    <section className="panel" aria-label={title}>
      <h2>{title}</h2>
      <pre className="instructions">{markdown}</pre>
    </section>
  );
}

export function InstructionsPage() {
  const { data, failed } = useApi(getInstructions);
  return (
    <>
      <h1>The agent's instructions</h1>
      <p className="muted">
        Read only. They live in{" "}
        <code className="mono">backend/instructions/</code>, where every change
        is reviewed and kept in git.
      </p>
      {data ? (
        <>
          <Panel title="Running the queue" markdown={data.queue} />
          <Panel title="Working a claim" markdown={data.claim} />
        </>
      ) : (
        <p>{failed ? "Can't load the instructions." : "Loading."}</p>
      )}
    </>
  );
}
