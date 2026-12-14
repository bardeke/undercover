import type { Decision, Status } from "./api";
import { DECISION_LABELS, STATUS_LABELS, money } from "./format";

export function StatusBadge({ status }: Readonly<{ status: Status }>) {
  return <span className={`badge ${status}`}>{STATUS_LABELS[status]}</span>;
}

export function DecisionText({ decision }: Readonly<{ decision: Decision }>) {
  const label = DECISION_LABELS[decision.decision];
  if (decision.decision === "refer") {
    return <span className="badge refer">{label}</span>;
  }
  if (decision.decision === "decline") return <span>{label}</span>;
  return (
    <span>
      {label} <span className="mono">{money(decision.payout)}</span>
    </span>
  );
}
