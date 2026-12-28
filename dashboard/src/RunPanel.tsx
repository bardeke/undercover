import type { Run } from "./api";
import { TODO_LABELS, moment } from "./format";
import { POLL_MS, useApi } from "./useApi";

function capLabel(cap: number | null): string {
  if (cap === null) return "The whole queue";
  return `Up to ${String(cap)} ${cap === 1 ? "claim" : "claims"}`;
}

function RunLine({ run }: Readonly<{ run: Run }>) {
  return (
    <p className="muted">
      Run <span className="mono">{run.run_id}</span> · started{" "}
      {moment(run.started_at)} · {capLabel(run.cap)} ·{" "}
      {run.finished_at ? `finished ${moment(run.finished_at)}` : "running"}
    </p>
  );
}

export function RunPanel() {
  const { data: run } = useApi<Run | null>("/api/runs/current", POLL_MS);
  if (run === undefined) return null;
  return (
    <section className="panel run" aria-label="The agent's run">
      <h2>The agent's run</h2>
      {run === null ? (
        <p className="muted">The agent hasn't run yet.</p>
      ) : (
        <>
          <RunLine run={run} />
          {run.todos.length === 0 ? (
            <p className="muted">No to-do list yet.</p>
          ) : (
            <ol className="todos">
              {run.todos.map((todo, index) => (
                <li key={`${String(index)} ${todo.text}`}>
                  <span className={`badge ${todo.status}`}>
                    {TODO_LABELS[todo.status]}
                  </span>{" "}
                  <span>{todo.text}</span>
                </li>
              ))}
            </ol>
          )}
          {run.summary && <p className="summary">{run.summary}</p>}
        </>
      )}
    </section>
  );
}
