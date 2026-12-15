/**
 * The members table (UI-006 §6.2; D176), full width below the views: one row per member in the payload's
 * order, D134's word and the reason, a filter, row selection in the views and the schedule, and Show them.
 * Ratios appear only on the Details page (and, to two decimals, in a row's tooltip, §10).
 */

import { useState } from "react";

import type { ChecksEnvelope, ScheduleEnvelope } from "../api/types";
import { roleLabel } from "../display/labels";
import { isSelectedMember, type Highlight } from "../views/highlight";
import type { OnSelect } from "../workspace/panels";
import { overCapacityIds } from "./StructureSummary";
import { RESULT_LABEL, RESULT_ORDER, type MemberResult } from "./words";

type Member = NonNullable<ChecksEnvelope["payload"]>["members"][number];

const FILTERS: readonly MemberResult[] = ["over_capacity", "missing_information", "not_checked", "within_estimated_loads"];
const CHECK_LABEL: Record<string, string> = {
  bending: "bending",
  shear: "shear",
  compression: "compression",
  bending_compression: "bending with compression",
  tension_bending: "tension with bending",
  deflection_live: "deflection under live load",
  deflection_total: "total deflection",
};
export const checkLabel = (check: string) => CHECK_LABEL[check] ?? check;

function why(m: Member): string {
  if (m.result === "over_capacity") return m.advice ?? "";
  if (m.result === "not_checked") return m.reason ?? "";
  if (m.result === "missing_information") return (m.missing ?? []).join("; ");
  return "";
}

function tooltip(m: Member): string | undefined {
  const g = m.governing;
  if (!g || g.ratio === null || g.ratio === undefined) return undefined;
  return `Governing check: ${checkLabel(g.check)} (${g.combination}), ratio ${g.ratio.toFixed(2)}`;
}

export function ChecksTable({
  checks,
  schedule,
  highlight,
  onSelect,
}: {
  checks: ChecksEnvelope | null;
  /** The same revision's timber schedule, for each member's section. */
  schedule: ScheduleEnvelope | null;
  highlight: Highlight;
  onSelect: OnSelect;
}) {
  const [filter, setFilter] = useState<MemberResult | "all">("all");
  const payload = checks?.status === "CURRENT" ? (checks.payload ?? null) : null;
  const sections = new Map(
    (schedule?.status === "CURRENT" && schedule.source_revision_id === checks?.source_revision_id ? (schedule.payload?.members ?? []) : []).map((m) => [m.member_id, m.nominal_section]),
  );
  const members = payload?.members ?? [];
  const shown = filter === "all" ? members : members.filter((m) => m.result === filter);
  const count = (r: MemberResult) => members.filter((m) => m.result === r).length;
  return (
    <section className="schedule checks" aria-labelledby="checks-heading">
      <h2 id="checks-heading">Structural checks</h2>
      {!payload ? (
        <p>{checks ? (checks.status === "FAILED" ? "The checks could not be generated." : `Not available (${checks.status}).`) : "Updating…"}</p>
      ) : (
        <>
          <div className="filters" role="group" aria-label="Show members">
            <button type="button" aria-pressed={filter === "all"} onClick={() => setFilter("all")}>
              All ({members.length})
            </button>
            {FILTERS.map((r) => (
              <span key={r} className="filter">
                <button type="button" aria-pressed={filter === r} data-filter={r} onClick={() => setFilter(r)}>
                  {RESULT_LABEL[r]} ({count(r)})
                </button>
                {r === "over_capacity" && count(r) > 0 && (
                  <button type="button" onClick={() => onSelect({ kind: "members", ids: overCapacityIds(checks) }, false)}>
                    Show them
                  </button>
                )}
              </span>
            ))}
          </div>
          <div className="scroll">
            <table data-testid="checks-table" data-row-count={shown.length}>
              <thead>
                <tr>
                  <th scope="col">Member</th>
                  <th scope="col">Section</th>
                  <th scope="col">Result</th>
                  <th scope="col">Why</th>
                </tr>
              </thead>
              <tbody>
                {shown.map((m) => {
                  const selected = isSelectedMember(highlight, m.member_id);
                  return (
                    <tr
                      key={m.member_id}
                      data-member-id={m.member_id}
                      data-result={m.result}
                      aria-selected={selected}
                      className={selected ? "selected" : undefined}
                      onClick={() => onSelect({ kind: "member", id: m.member_id })}
                    >
                      <td>
                        {roleLabel(m.role)} <code>{m.generation_key}</code>
                      </td>
                      <td>{sections.get(m.member_id) ?? "—"}</td>
                      <td title={tooltip(m)}>{RESULT_LABEL[m.result]}</td>
                      <td>{why(m)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </>
      )}
    </section>
  );
}

export { RESULT_ORDER };
