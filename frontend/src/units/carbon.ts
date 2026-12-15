/**
 * Embodied carbon for display (UI-006 §10). Carbon has no imperial unit in common use, so both systems
 * show the same: tonnes CO2e to one decimal on summaries (a figure under 1 t in kilograms), whole
 * kilograms on the detailed pages; factors in kg CO2e per m³, per kg, or each (stored as grams).
 */

const kgText = (kg: number) => Math.round(kg).toLocaleString("en-US");
const tText = (kg: number) => (kg / 1000).toLocaleString("en-US", { minimumFractionDigits: 1, maximumFractionDigits: 1 });

/** "5.4–10.4 t", "380–520 kg", or "5.4 t" for a range of zero width: the summaries' form. */
export function carbonRangeSummary(lowKg: number, highKg: number): string {
  if (highKg < 1000) return lowKg === highKg ? `${kgText(lowKg)} kg` : `${kgText(lowKg)}–${kgText(highKg)} kg`;
  return lowKg === highKg ? `${tText(lowKg)} t` : `${tText(lowKg)}–${tText(highKg)} t`;
}

/** "5,380–10,358 kg CO2e": the detailed pages' form. */
export function carbonRangeDetail(lowKg: number, highKg: number): string {
  return lowKg === highKg ? `${kgText(lowKg)} kg CO2e` : `${kgText(lowKg)}–${kgText(highKg)} kg CO2e`;
}

/** A factor in grams per unit as kg CO2e per unit: "100 kg CO2e per m³", "0.1–0.2 kg CO2e per kg". */
export function factorText(lowG: number, highG: number, unit: "m3" | "kg" | "each"): string {
  const kg = (g: number) => (g / 1000).toLocaleString("en-US", { maximumFractionDigits: 3 });
  const per = unit === "m3" ? "per m³" : unit === "kg" ? "per kg" : "each";
  return `${lowG === highG ? kg(lowG) : `${kg(lowG)}–${kg(highG)}`} kg CO2e ${per}`;
}

/** "12.5" kg (as typed) → whole grams, or null when the text is not a non-negative number with at most three decimals. */
export function parseKgToGrams(text: string): number | null {
  const match = /^(\d+)(?:\.(\d{1,3}))?$/.exec(text.trim());
  if (!match) return null;
  const grams = Number(match[1]) * 1000 + Number((match[2] ?? "").padEnd(3, "0") || "0");
  return Number.isSafeInteger(grams) ? grams : null;
}

/** Grams → the kg text a field shows ("12.5"). */
export function gramsToKgText(grams: number): string {
  return (grams / 1000).toLocaleString("en-US", { maximumFractionDigits: 3, useGrouping: false });
}
