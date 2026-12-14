import type { Text } from "./api";
import { useApi } from "./useApi";

export function InstructionsPage() {
  const { data, failed } = useApi<Text>("/api/instructions");
  return (
    <>
      <h1>The agent's instructions</h1>
      <p className="muted">
        Read only. They live in{" "}
        <code className="mono">backend/instructions.md</code>, where every
        change is reviewed and kept in git.
      </p>
      <section className="panel" aria-label="Instructions">
        {data ? (
          <pre className="instructions">{data.markdown}</pre>
        ) : (
          <p>{failed ? "Can't load the instructions." : "Loading."}</p>
        )}
      </section>
    </>
  );
}
