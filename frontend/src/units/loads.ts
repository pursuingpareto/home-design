/**
 * Loads, stresses, and deflections for display (UI-006 §10). The checks serve SI (kN, kN/m, kPa, MPa,
 * kN·m, m); metric shows them as served, imperial converts with exact factors. Display only: the SI
 * value is kept and converted once, like lengths (D089's pattern).
 */

import type { UnitSystem } from "./length";

/** One pound-force in newtons (exact). */
export const NEWTONS_PER_POUND = 4.4482216152605;
/** One psf in kPa (ANL-001 §21). */
export const KPA_PER_PSF = 0.04788025898033584;
/** One psi in MPa (ANL-001 §21). */
export const MPA_PER_PSI = 0.006894757293168362;
/** One lb/ft in kN/m. */
export const KN_M_PER_LB_FT = NEWTONS_PER_POUND / 0.3048 / 1000;
/** One lb·ft in kN·m. */
export const KNM_PER_LB_FT = (NEWTONS_PER_POUND * 0.3048) / 1000;

export type Quantity = "force" | "lineLoad" | "pressure" | "stress" | "moment" | "deflection";
export type Measure = { value: number; unit: string };

const METRIC: Record<Quantity, string> = { force: "kN", lineLoad: "kN/m", pressure: "kPa", stress: "MPa", moment: "kN·m", deflection: "mm" };
const IMPERIAL: Record<Quantity, string> = { force: "lb", lineLoad: "lb/ft", pressure: "psf", stress: "psi", moment: "lb·ft", deflection: "in" };

/** An SI value (kN, kN/m, kPa, MPa, kN·m, or m for a deflection) in the display system. */
export function convert(quantity: Quantity, si: number, system: UnitSystem): Measure {
  if (system === "metric") return { value: quantity === "deflection" ? si * 1000 : si, unit: METRIC[quantity] };
  const value = {
    force: (si * 1000) / NEWTONS_PER_POUND,
    lineLoad: si / KN_M_PER_LB_FT,
    pressure: si / KPA_PER_PSF,
    stress: si / MPA_PER_PSI,
    moment: si / KNM_PER_LB_FT,
    deflection: si / 0.0254,
  }[quantity];
  return { value, unit: IMPERIAL[quantity] };
}

/** A number to `digits` significant figures, without exponent notation or trailing noise. */
export function significant(value: number, digits: number): string {
  if (value === 0 || !Number.isFinite(value)) return String(value);
  const magnitude = Math.floor(Math.log10(Math.abs(value)));
  const decimals = Math.max(0, digits - 1 - magnitude);
  const rounded = Number(value.toPrecision(digits));
  return rounded.toLocaleString("en-US", { minimumFractionDigits: 0, maximumFractionDigits: decimals });
}

/** "2.39 kPa" or "50.0 psf": a value in the display system to `digits` significant figures. */
export function formatQuantity(quantity: Quantity, si: number, system: UnitSystem, digits = 3): string {
  const m = convert(quantity, si, system);
  return `${significant(m.value, digits)} ${m.unit}`;
}

/** The quantity a payload key names by its unit suffix (ANL-001 §21: `M_kNm`, `V_kN`, `Fb_adj_MPa`, `limit_m`, …). */
export function quantityOfKey(key: string): { quantity: Quantity; si: (v: number) => number } | null {
  if (/_MPa$/.test(key)) return { quantity: "stress", si: (v) => v };
  if (/_kPa$|_kpa$/.test(key)) return { quantity: "pressure", si: (v) => v };
  if (/_kNm$/.test(key)) return { quantity: "moment", si: (v) => v };
  if (/_kN_m$|_kN_per_m$/.test(key)) return { quantity: "lineLoad", si: (v) => v };
  if (/_kN$/.test(key)) return { quantity: "force", si: (v) => v };
  if (/(deflection|limit)_m$/.test(key)) return { quantity: "deflection", si: (v) => v };
  return null;
}
