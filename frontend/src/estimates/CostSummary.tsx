/**
 * The cost summary (UI-006 §7.1; D136, D161), in the side column: the scope label, the total or "Partial" with
 * what is missing (never a partial sum), the six categories, the price table's source, and Details and Your prices.
 */

import type { EstimateEnvelope } from "../api/types";
import { CategoryValue } from "./costParts";
import { CATEGORY_LABEL, formatDollarRange } from "./words";

export function CostSummary({
  estimate,
  detailsHref,
  onEditPrices,
  readinessHref = null,
}: {
  estimate: EstimateEnvelope | null;
  detailsHref: string | null;
  onEditPrices: (() => void) | null;
  /** UI-007 §10 (D181): What's missing, linked when the cost is partial or not available. */
  readinessHref?: string | null;
}) {
  const payload = estimate?.payload ?? null;
  const notices = estimate?.warnings.filter((w) => w.code !== "PRELIMINARY_UNVERIFIED") ?? [];
  const coverage = estimate?.status === "UNAVAILABLE" ? "unavailable" : (payload?.coverage ?? "");
  return (
    <section className="estimate cost-summary" aria-labelledby="cost-heading" data-testid="cost-summary" data-coverage={coverage}>
      <h2 id="cost-heading">Cost</h2>
      {payload && (
        <p className="scope" data-testid="estimate-scope">
          <strong>{payload.scope.label}.</strong> Not included: {payload.scope.not_included.join(", ")}.
        </p>
      )}
      {!estimate ? (
        <p>Updating…</p>
      ) : estimate.status === "UNAVAILABLE" ? (
        <p data-testid="estimate-unavailable">
          <strong>Costs not configured.</strong> Missing information: no line has a price from the price table or a price of your own, so no total is shown.
        </p>
      ) : estimate.status !== "CURRENT" || !payload ? (
        <p>Not available ({estimate.status}).</p>
      ) : (
        <>
          <div data-testid="estimate-total">
            {payload.totals !== null ? (
              <p className="total">
                Frame and walls: <strong>{formatDollarRange(payload.totals.low_minor, payload.totals.high_minor)}</strong>
              </p>
            ) : (
              <>
                <p>Partial: no total until every line and category is priced or excluded.</p>
                <p>
                  {payload.missing.length} {payload.missing.length === 1 ? "item is" : "items are"} missing.
                </p>
                <details className="missing">
                  <summary>What is missing?</summary>
                  <ul className="missing-list">
                    {payload.missing.map((m) => (
                      <li key={`${m.category}:${m.key ?? ""}:${m.part ?? ""}`}>{m.text}</li>
                    ))}
                  </ul>
                </details>
              </>
            )}
          </div>
          <table data-testid="estimate-categories">
            <tbody>
              {payload.categories.map((c) => (
                <tr key={c.category} data-category={c.category} title={c.description ?? undefined}>
                  <th scope="row">{CATEGORY_LABEL[c.category]}</th>
                  <td>
                    <CategoryValue category={c} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="source" data-testid="estimate-coverage">
            Prices: {payload.price_table.source}, {payload.price_table.region}, as of {payload.price_table.as_of}.
            {payload.price_book && <strong> Includes your prices.</strong>}
          </p>
        </>
      )}
      {notices.length > 0 && (
        <ul className="warnings">
          {notices.map((w) => (
            <li key={w.code}>{w.message}</li>
          ))}
        </ul>
      )}
      <div className="actions">
        {detailsHref && payload && (
          <a href={detailsHref} target="_blank" rel="opener">
            Details
          </a>
        )}
        {readinessHref && (estimate?.status === "UNAVAILABLE" || (payload !== null && payload.totals === null)) && (
          <a href={readinessHref} target="_blank" rel="opener" data-testid="whats-missing-link">
            What's missing
          </a>
        )}
        {onEditPrices && (
          <button type="button" onClick={onEditPrices}>
            Your prices
          </button>
        )}
      </div>
    </section>
  );
}
