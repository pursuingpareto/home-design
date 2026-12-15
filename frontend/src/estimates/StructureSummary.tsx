/**
 * The structure summary (UI-006 §6.1; D134): the server's summary text, the four counts in D134's words, the
 * standing notice always shown, what was not checked, and Show them for the over-capacity members (D176).
 * No verdict, no percentage, and no color.
 */

import type { ChecksEnvelope } from "../api/types";
import { ErrorNotice } from "../app/ErrorNotice";
import { RESULT_LABEL, RESULT_ORDER } from "./words";

export function overCapacityIds(checks: ChecksEnvelope | null): string[] {
  return (checks?.payload?.members ?? []).filter((m) => m.result === "over_capacity").map((m) => m.member_id);
}

export function StructureSummary({
  checks,
  detailsHref,
  onShowThem,
  readinessHref = null,
}: {
  checks: ChecksEnvelope | null;
  detailsHref: string | null;
  onShowThem: (ids: string[]) => void;
  /** UI-007 §10 (D181): What's missing, linked when members have missing information. */
  readinessHref?: string | null;
}) {
  const payload = checks?.status === "CURRENT" ? (checks.payload ?? null) : null;
  const notice = checks?.warnings.find((w) => w.code === "ANALYSIS_NOT_VERIFIED");
  const others = checks?.warnings.filter((w) => w.code !== "PRELIMINARY_UNVERIFIED" && w.code !== "ANALYSIS_NOT_VERIFIED") ?? [];
  const summary = payload?.summary;
  return (
    <section className="structure-summary" aria-labelledby="structure-heading" data-testid="structure-summary" data-status={checks?.status ?? "LOADING"}>
      <h2 id="structure-heading">Structure (automated estimate)</h2>
      {notice && (
        <p className="standing-notice" role="note" data-testid="analysis-notice">
          {notice.message}
        </p>
      )}
      {!checks ? (
        <p>Updating…</p>
      ) : checks.status === "FAILED" ? (
        <>
          <p>The checks could not be generated.</p>
          {checks.error && <ErrorNotice error={new Error(checks.error.message)} />}
        </>
      ) : !payload || !summary ? (
        <p>Not available ({checks.status}).</p>
      ) : (
        <>
          <p data-testid="checks-summary-text">{summary.text}</p>
          <table className="counts" data-testid="checks-counts">
            <tbody>
              {RESULT_ORDER.map((r) => (
                <tr key={r} data-result={r}>
                  <th scope="row">{RESULT_LABEL[r]}</th>
                  <td>{summary[r]}</td>
                </tr>
              ))}
              <tr data-result="connections">
                <th scope="row">Connections not checked</th>
                <td>{summary.connections_not_checked}</td>
              </tr>
            </tbody>
          </table>
          {summary.over_capacity > 0 && (
            <p data-testid="over-capacity">
              {summary.over_capacity} members need a larger member or a professional's design.{" "}
              <button type="button" onClick={() => onShowThem(overCapacityIds(checks))}>
                Show them
              </button>
            </p>
          )}
          <h3>Not checked anywhere in this house</h3>
          <ul className="not-checked" data-testid="not-checked">
            {payload.not_checked.map((t) => (
              <li key={t.topic}>{t.summary}</li>
            ))}
          </ul>
        </>
      )}
      {others.length > 0 && (
        <ul className="warnings">
          {others.map((w) => (
            <li key={w.code}>{w.message}</li>
          ))}
        </ul>
      )}
      {((detailsHref && payload) || (readinessHref && (summary?.missing_information ?? 0) > 0)) && (
        <p className="actions">
          {detailsHref && payload && (
            <a href={detailsHref} target="_blank" rel="opener">
              Details
            </a>
          )}{" "}
          {readinessHref && ((summary?.missing_information ?? 0) > 0) && (
          <a href={readinessHref} target="_blank" rel="opener" data-testid="whats-missing-link">
            What's missing
          </a>
        )}
        </p>
      )}
    </section>
  );
}
