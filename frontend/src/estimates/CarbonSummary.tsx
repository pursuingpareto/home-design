/**
 * The carbon summary (UI-006 §8.1; D137): embodied carbon (A1–A3) or "Partial", and beside it the carbon stored
 * in straw and timber, never subtracted and never in the total's sentence. No net figure exists, and none is
 * computed here.
 */

import type { CarbonEnvelope } from "../api/types";
import { carbonRangeSummary } from "../units/carbon";

const GROUP_LABEL = { frame: "Frame", walls: "Walls", connections: "Connections" } as const;

export function CarbonSummary({
  carbon,
  detailsHref,
  onEditFactors,
  readinessHref = null,
}: {
  carbon: CarbonEnvelope | null;
  detailsHref: string | null;
  onEditFactors: (() => void) | null;
  /** UI-007 §10 (D181): What's missing, linked when the carbon is partial or not available. */
  readinessHref?: string | null;
}) {
  const payload = carbon?.payload ?? null;
  const notices = carbon?.warnings.filter((w) => w.code !== "PRELIMINARY_UNVERIFIED") ?? [];
  const unavailable = carbon?.status === "UNAVAILABLE";
  return (
    <section
      className="carbon-summary"
      aria-labelledby="carbon-heading"
      data-testid="carbon-summary"
      data-coverage={unavailable ? "unavailable" : (payload?.coverage ?? "")}
      data-stored-coverage={payload?.stored.coverage ?? ""}
    >
      <h2 id="carbon-heading">Carbon</h2>
      {payload && (
        <p className="scope" data-testid="carbon-scope">
          <strong>{payload.scope.label}.</strong>
        </p>
      )}
      {!carbon ? (
        <p>Updating…</p>
      ) : unavailable ? (
        <p data-testid="carbon-unavailable">Carbon factors not available: no line has a factor from the carbon table or your own.</p>
      ) : carbon.status !== "CURRENT" || !payload ? (
        <p>Not available ({carbon.status}).</p>
      ) : (
        <>
          <div className="carbon-figures">
            <div data-testid="carbon-total">
              {payload.totals ? (
                <p>
                  Embodied carbon: <strong>{carbonRangeSummary(payload.totals.low_kg, payload.totals.high_kg)} CO2e</strong> (materials' manufacture)
                </p>
              ) : (
                <>
                  <p>Partial: no total until every material has a carbon factor.</p>
                  <details className="missing">
                    <summary>What is missing?</summary>
                    <ul className="missing-list">
                      {payload.missing.map((m) => (
                        <li key={`${m.key}:${m.part}`}>{m.text}</li>
                      ))}
                    </ul>
                  </details>
                </>
              )}
            </div>
            <div data-testid="carbon-stored" className="stored">
              {payload.stored.total && payload.stored.coverage === "complete" ? (
                <p>
                  Carbon stored in straw and timber: {carbonRangeSummary(payload.stored.total.low_kg, payload.stored.total.high_kg)} (not subtracted)
                </p>
              ) : (
                <p>Stored carbon: partial</p>
              )}
            </div>
          </div>
          <p className="boundary">{payload.boundary.label}</p>
          <table data-testid="carbon-subtotals">
            <tbody>
              {payload.subtotals.map((s) => (
                <tr key={s.group} data-group={s.group}>
                  <th scope="row">{GROUP_LABEL[s.group]}</th>
                  <td>{s.fossil.status === "complete" && s.fossil.low_kg !== null && s.fossil.high_kg !== null ? `${carbonRangeSummary(s.fossil.low_kg, s.fossil.high_kg)}` : "Missing information"}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="source" data-testid="carbon-source">
            Factors: {payload.carbon_table.source}, {payload.carbon_table.region}, as of {payload.carbon_table.as_of}.
            {payload.carbon_book && <strong> Includes your factors.</strong>}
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
        {readinessHref && (unavailable || (payload !== null && payload.totals === null)) && (
          <a href={readinessHref} target="_blank" rel="opener" data-testid="whats-missing-link">
            What's missing
          </a>
        )}
        {onEditFactors && (
          <button type="button" onClick={onEditFactors}>
            Your carbon factors
          </button>
        )}
      </div>
    </section>
  );
}
