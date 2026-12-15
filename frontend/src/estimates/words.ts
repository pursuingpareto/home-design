/** D134's four result words, the cost categories (FR-08's order), and shared figure formats (UI-006 §6, §7, §10). */

import type { ChecksPayload, EstimatePayload } from "../api/types";
import { formatCents } from "../units/money";

export type MemberResult = ChecksPayload["members"][number]["result"];

/** D134's words, in D134's order. Nothing else names a result. */
export const RESULT_ORDER: readonly MemberResult[] = ["within_estimated_loads", "over_capacity", "not_checked", "missing_information"];
export const RESULT_LABEL: Record<MemberResult, string> = {
  within_estimated_loads: "Within estimated loads",
  over_capacity: "Over capacity",
  not_checked: "Not checked",
  missing_information: "Missing information",
};

export type CategoryName = EstimatePayload["categories"][number]["category"];
export const CATEGORY_LABEL: Record<CategoryName, string> = {
  materials: "Materials",
  labor: "Labor",
  subcontractors: "Subcontractors",
  site_work: "Site work",
  permits: "Permits and fees",
  contingency: "Contingency",
};

/** "$1,235": whole dollars, for the summaries (§10). */
export function formatDollars(cents: number): string {
  return formatCents(Math.round(cents / 100) * 100).replace(/\.00$/, "");
}

/** "$1.00–$2.00", or "$1.00" for a range of zero width (D136): cents, for the detailed page. */
export function formatRange(low: number, high: number): string {
  return low === high ? formatCents(low) : `${formatCents(low)}–${formatCents(high)}`;
}

/** Whole dollars, for the summaries. */
export function formatDollarRange(low: number, high: number): string {
  return low === high ? formatDollars(low) : `${formatDollars(low)}–${formatDollars(high)}`;
}

export function percent(bp: number): string {
  return `${(bp / 100).toLocaleString("en-US", { maximumFractionDigits: 2 })}%`;
}

export function percentRange(low: number, high: number): string {
  return low === high ? percent(low) : `${percent(low)}–${percent(high)}`;
}

/** "source · date · region" for a part or category, leaving out what is null (AC4-06). */
export function provenance(part: { source?: string | null; as_of?: string | null; region?: string | null }): string {
  return [part.source, part.as_of, part.region].filter((v): v is string => typeof v === "string" && v !== "").join(" · ");
}
