import { useCallback } from "react";
import { getClaimHistory, getPolicy, type Claim } from "./api";
import { day, money, words } from "./format";
import { useApi } from "./useApi";

export function ClaimDetails({ claim }: Readonly<{ claim: Claim }>) {
  return (
    <section className="panel" aria-label="The claim">
      <h2>The customer's story</h2>
      <p>{claim.story}</p>
      <h2>Items claimed</h2>
      <table>
        <thead>
          <tr>
            <th>Item</th>
            <th>Category</th>
            <th className="amount">Amount</th>
          </tr>
        </thead>
        <tbody>
          {claim.items.map((item) => (
            <tr key={item.description}>
              <td>{item.description}</td>
              <td>{words(item.category)}</td>
              <td className="amount mono">{money(item.amount)}</td>
            </tr>
          ))}
          <tr>
            <td>Total claimed</td>
            <td />
            <td className="amount mono">{money(claim.amount_claimed)}</td>
          </tr>
        </tbody>
      </table>
      <h2>Documents</h2>
      {claim.documents.map((document) => (
        <div className="document" key={document.name}>
          <h3>{document.name}</h3>
          <p>{document.content}</p>
        </div>
      ))}
    </section>
  );
}

export function PolicyPanel({ policyId }: Readonly<{ policyId: string }>) {
  const load = useCallback(() => getPolicy(policyId), [policyId]);
  const { data: policy } = useApi(load);
  if (!policy) return null;
  const addOns = policy.add_ons.map((addOn) => addOn.name).join(", ");
  return (
    <section className="panel" aria-label="The policy">
      <h2>
        Policy <span className="mono">{policy.policy_id}</span>
      </h2>
      <dl>
        <dt>Plan</dt>
        <dd>{policy.plan.name}</dd>
        <dt>Add-ons</dt>
        <dd>{addOns || "None"}</dd>
        <dt>Trip</dt>
        <dd>{policy.trip.destination}</dd>
        <dt>Dates</dt>
        <dd className="mono">
          {day(policy.trip.departs_on)} to {day(policy.trip.returns_on)}
        </dd>
        <dt>Trip cost</dt>
        <dd className="mono">{money(policy.trip.trip_cost)}</dd>
        <dt>Travelers</dt>
        <dd>{policy.travelers.join(", ")}</dd>
        <dt>Bought</dt>
        <dd>
          <span className="mono">{day(policy.purchased_on)}</span>, through{" "}
          {policy.sold_through}
        </dd>
      </dl>
    </section>
  );
}

export function HistoryPanel({ customerId }: Readonly<{ customerId: string }>) {
  const load = useCallback(() => getClaimHistory(customerId), [customerId]);
  const { data: history } = useApi(load);
  if (!history) return null;
  return (
    <section className="panel" aria-label="Earlier claims">
      <h2>Earlier claims</h2>
      <p className="muted">
        {history.name}, a customer since {day(history.customer_since)}
      </p>
      {history.previous_claims.length === 0 ? (
        <p>No earlier claims.</p>
      ) : (
        <table>
          <tbody>
            {history.previous_claims.map((previous) => (
              <tr key={previous.claim_id}>
                <td className="mono">{day(previous.filed_on)}</td>
                <td>{previous.summary}</td>
                <td>{words(previous.outcome)}</td>
                <td className="amount mono">{money(previous.amount_paid)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}
