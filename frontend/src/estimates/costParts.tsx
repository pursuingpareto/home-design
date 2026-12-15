/** Cost cells shared by the summary and the detailed page (moved from `EstimatePanel`, UI-006 §7; EST-002 §7, §14). */

import type { EstimatePayload } from "../api/types";
import type { UnitSystem } from "../units/length";
import { approxPerFoot, approxPerSquareFoot, formatCents } from "../units/money";
import { formatDollarRange, formatRange, percentRange, provenance } from "./words";

export type EstimatePart = EstimatePayload["line_items"][number]["material"];
export type EstimateCategory = EstimatePayload["categories"][number];

/** A line's unit price range, per piece, per m², or per m, with the imperial equivalent (ART-002 §9, ART-003 §10). */
export function UnitRange({ part, kind, units }: { part: EstimatePart; kind: string; units: UnitSystem }) {
  const low = part.unit_low_minor!;
  const high = part.unit_high_minor!;
  const per = kind === "connection" ? " each" : kind === "assembly" ? "/m²" : "/m";
  const approx = (v: number) => (kind === "assembly" ? approxPerSquareFoot(v) : approxPerFoot(v));
  return (
    <span className="unit-price">
      {low === high ? `${formatCents(low)}${per}` : `${formatCents(low)}–${formatCents(high)}${per}`}
      {units === "imperial" && kind !== "connection" && <span className="approx"> {low === high ? approx(low) : `${approx(low)}–${approx(high).replace(/^≈ /, "")}`}</span>}
    </span>
  );
}

/** A material or labor cell: its range, "included", "excluded", or "Missing information"; "your price" where overridden; its source, date, and region (AC4-06). */
export function PartCell({ part, kind, units }: { part: EstimatePart; kind: string; units: UnitSystem }) {
  if (part.status === "missing") return <td className="missing">Missing information</td>;
  if (part.status === "included") return <td>included</td>;
  if (part.status === "excluded") return <td>excluded{part.reason && <span className="source">: {part.reason}</span>}</td>;
  const where = provenance(part);
  return (
    <td>
      {formatRange(part.low_minor!, part.high_minor!)} <UnitRange part={part} kind={kind} units={units} />
      {part.from === "override" && <span className="badge"> your price</span>}
      {where && <span className="source"> {where}</span>}
    </td>
  );
}

/** A category's range (whole dollars on the summary, cents on the page), "Excluded: {reason}", or "Missing information". */
export function CategoryValue({ category, detail = false }: { category: EstimateCategory; detail?: boolean }) {
  const rate = category.low_bp !== null && category.high_bp !== null ? ` (${percentRange(category.low_bp, category.high_bp)})` : "";
  if (category.status === "priced") return <>{(detail ? formatRange : formatDollarRange)(category.low_minor!, category.high_minor!)}{rate}</>;
  if (category.status === "excluded") return <>Excluded: {category.reason}</>;
  return <>Missing information{rate}</>;
}
