import { useCallback } from "react";
import { useParams } from "react-router";
import { getClaim, type Claim } from "./api";
import { StatusBadge } from "./Badges";
import { ClaimDetails, HistoryPanel, PolicyPanel } from "./ClaimRecords";
import { DECISION_LABELS, day, moment, money, words } from "./format";
import { SignOffForm } from "./SignOffForm";
import { StepsPanel } from "./StepsPanel";
import { POLL_MS, useApi } from "./useApi";

function PaymentLine({ claim }: Readonly<{ claim: Claim }>) {
  if (claim.payment) {
    return (
      <p>
        Paid <span className="mono">{money(claim.payment.amount)}</span> on{" "}
        {moment(claim.payment.paid_at)}
        {claim.sign_off && `, signed off by ${claim.sign_off.handler_name}`}.
      </p>
    );
  }
  if (claim.status === "waiting_for_sign_off") {
    return (
      <p className="notice">The payment waits for a handler's sign-off.</p>
    );
  }
  return <p className="notice">Not paid.</p>;
}

interface DecisionProps {
  claim: Claim;
  onChange: () => void;
}

function DecisionPanel({ claim, onChange }: Readonly<DecisionProps>) {
  const { decision } = claim;
  if (!decision) {
    return (
      <section className="panel decision" aria-label="The agent's decision">
        <h2>The agent's decision</h2>
        <p className="muted">No decision yet.</p>
      </section>
    );
  }
  return (
    <section className="panel decision" aria-label="The agent's decision">
      <h2>The agent's decision</h2>
      <div className="outcome">
        <span
          className={decision.decision === "refer" ? "badge refer" : "badge"}
        >
          {DECISION_LABELS[decision.decision]}
        </span>
        {decision.decision === "approve" && (
          <span className="payout">{money(decision.payout)}</span>
        )}
      </div>
      <p>{decision.reason}</p>
      <dl>
        <dt>Policy section</dt>
        <dd>{decision.policy_section}</dd>
        <dt>Decided</dt>
        <dd>{moment(decision.decided_at)}</dd>
      </dl>
      {decision.decision === "approve" && <PaymentLine claim={claim} />}
      {claim.status === "waiting_for_sign_off" && (
        <SignOffForm claimId={claim.claim_id} onSignedOff={onChange} />
      )}
    </section>
  );
}

export function ClaimPage() {
  const { claimId = "" } = useParams();
  const load = useCallback(() => getClaim(claimId), [claimId]);
  const { data: claim, failed, reload } = useApi(load, POLL_MS);
  if (!claim) {
    return <p>{failed ? `Can't load ${claimId}.` : "Loading the claim."}</p>;
  }
  return (
    <>
      <div className="claim-header">
        <h1>
          <span className="mono">{claim.claim_id}</span>{" "}
          <StatusBadge status={claim.status} />
        </h1>
        <p>{claim.summary}</p>
        <p className="muted">
          {claim.customer_name} · {words(claim.claim_type)} ·{" "}
          {claim.incident_location} on{" "}
          <span className="mono">{day(claim.incident_date)}</span> · submitted{" "}
          <span className="mono">{day(claim.submitted_on)}</span>
        </p>
      </div>
      <div className="claim-grid">
        <div>
          <DecisionPanel claim={claim} onChange={reload} />
          <StepsPanel claimId={claim.claim_id} />
          <ClaimDetails claim={claim} />
        </div>
        <div>
          <PolicyPanel policyId={claim.policy_id} />
          <HistoryPanel customerId={claim.customer_id} />
        </div>
      </div>
    </>
  );
}
