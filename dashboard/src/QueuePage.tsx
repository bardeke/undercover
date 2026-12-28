import { Link, useSearchParams } from "react-router";
import { listClaims, type ClaimSummary } from "./api";
import { DecisionText, StatusBadge } from "./Badges";
import {
  DECISION_FILTERS,
  DECISIONS,
  STATUS_LABELS,
  STATUSES,
  day,
  money,
  paymentLabel,
  words,
} from "./format";
import { claimPage } from "./paths";
import { RunPanel } from "./RunPanel";
import { POLL_MS, useApi } from "./useApi";

interface FilterProps {
  name: "status" | "decision";
  title: string;
  options: [string, string, number][];
}

function FilterRow({ name, title, options }: Readonly<FilterProps>) {
  const [params] = useSearchParams();
  const current = params.get(name);
  const link = (value: string | null) => {
    const next = new URLSearchParams(params);
    if (value === null) next.delete(name);
    else next.set(name, value);
    return `?${next.toString()}`;
  };
  return (
    <div className="filter-row">
      <h2>{title}</h2>
      <Link to={link(null)} aria-current={current === null}>
        All
      </Link>
      {options.map(([value, label, count]) => (
        <Link
          key={value}
          to={link(current === value ? null : value)}
          aria-current={current === value}
        >
          {label} <span className="count">{count}</span>
        </Link>
      ))}
    </div>
  );
}

function ClaimRow({ claim }: Readonly<{ claim: ClaimSummary }>) {
  return (
    <tr>
      <td>
        <Link to={claimPage(claim.claim_id)} className="mono">
          {claim.claim_id}
        </Link>
      </td>
      <td>{claim.customer_name}</td>
      <td>{words(claim.claim_type)}</td>
      <td>{claim.summary}</td>
      <td className="amount mono">{money(claim.amount_claimed)}</td>
      <td className="mono">{day(claim.submitted_on)}</td>
      <td>
        <StatusBadge status={claim.status} />
      </td>
      <td>{claim.decision && <DecisionText decision={claim.decision} />}</td>
      <td>{paymentLabel(claim)}</td>
    </tr>
  );
}

export function QueuePage() {
  const { data: claims, failed } = useApi(listClaims, POLL_MS);
  const [params] = useSearchParams();
  if (!claims) {
    return <p>{failed ? "Can't reach the backend." : "Loading the queue."}</p>;
  }
  const status = params.get("status");
  const decision = params.get("decision");
  const shown = claims.filter(
    (claim) =>
      (status === null || claim.status === status) &&
      (decision === null || claim.decision?.decision === decision),
  );
  const count = (match: (claim: ClaimSummary) => boolean) =>
    claims.filter(match).length;

  return (
    <>
      <h1>Claims queue</h1>
      <RunPanel />
      <section className="panel filters" aria-label="Filters">
        <FilterRow
          name="status"
          title="Status"
          options={STATUSES.map((value) => [
            value,
            STATUS_LABELS[value],
            count((claim) => claim.status === value),
          ])}
        />
        <FilterRow
          name="decision"
          title="Decision"
          options={DECISIONS.map((value) => [
            value,
            DECISION_FILTERS[value],
            count((claim) => claim.decision?.decision === value),
          ])}
        />
      </section>
      <section className="panel" aria-label="Claims">
        <table>
          <thead>
            <tr>
              <th>Claim</th>
              <th>Customer</th>
              <th>Type</th>
              <th>Summary</th>
              <th className="amount">Claimed</th>
              <th>Submitted</th>
              <th>Status</th>
              <th>Decision</th>
              <th>Payment</th>
            </tr>
          </thead>
          <tbody>
            {shown.map((claim) => (
              <ClaimRow key={claim.claim_id} claim={claim} />
            ))}
          </tbody>
        </table>
        {shown.length === 0 && <p className="muted">No claims match.</p>}
      </section>
    </>
  );
}
