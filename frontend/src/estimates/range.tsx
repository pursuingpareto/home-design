/**
 * Entering a range as From and an optional To (UI-006 §9.2; D175): a blank To is a single price (a range of
 * zero width, D136's point price); a To below From is refused in the form ("To must be at least From") before
 * the server's OUT_OF_RANGE. The form's checks are display aids; the server validates everything (D028).
 */

import type { ErrorDetail } from "../api/types";
import { describeDetail } from "../workspace/commands";

/** A range field's text and the stored value it was opened with; an untouched field keeps the stored value exactly. */
export interface RangeField {
  from: string;
  to: string;
  dirty: boolean;
  stored: { low: number; high: number } | null;
}

export type RangeResult = { kind: "blank" } | { kind: "range"; low: number; high: number } | { kind: "invalid"; error: string };

export function rangeField(stored: { low: number; high: number } | null, text: (v: number) => string): RangeField {
  if (!stored) return { from: "", to: "", dirty: false, stored: null };
  return { from: text(stored.low), to: stored.high === stored.low ? "" : text(stored.high), dirty: false, stored };
}

/**
 * The stored range a field gives: `parse` turns one end's text into the stored unit (whole cents, basis points, or
 * grams) or an error message.
 */
export function rangeResult(field: RangeField, parse: (text: string) => { ok: true; value: number } | { ok: false; error: string }): RangeResult {
  if (!field.dirty) return field.stored ? { kind: "range", low: field.stored.low, high: field.stored.high } : { kind: "blank" };
  const fromText = field.from.trim();
  const toText = field.to.trim();
  if (fromText === "" && toText === "") return { kind: "blank" };
  if (fromText === "") return { kind: "invalid", error: "Enter From (To is optional)." };
  const from = parse(fromText);
  if (!from.ok) return { kind: "invalid", error: from.error };
  if (toText === "") return { kind: "range", low: from.value, high: from.value };
  const to = parse(toText);
  if (!to.ok) return { kind: "invalid", error: to.error };
  if (to.value < from.value) return { kind: "invalid", error: "To must be at least From" };
  return { kind: "range", low: from.value, high: to.value };
}

export function FieldErrors({ details }: { details: readonly ErrorDetail[] | undefined }) {
  if (!details || details.length === 0) return null;
  return (
    <>
      {details.map((d, i) => (
        <p className="field-error" key={i} title={d.path}>
          {describeDetail(d)}
        </p>
      ))}
    </>
  );
}

/** From and To inputs. `name` is the book path of the range ("rows[timber.POST.8x8].labor"); the inputs are `{name}.from` and `{name}.to`. */
export function RangeInputs({
  id,
  label,
  name,
  field,
  unit,
  result,
  onChange,
  disabled = false,
}: {
  id: string;
  label: string;
  name: string;
  field: RangeField;
  unit: string;
  result: RangeResult;
  onChange: (field: RangeField) => void;
  disabled?: boolean;
}) {
  const set = (patch: Partial<RangeField>) => onChange({ ...field, ...patch, dirty: true });
  return (
    <div className="range" role="group" aria-labelledby={`${id}-label`}>
      <span id={`${id}-label`} className="range-label">
        {label}
      </span>{" "}
      <label htmlFor={`${id}-from`} className="visually-hidden">
        {label} from
      </label>
      <span aria-hidden="true">From </span>
      <input id={`${id}-from`} name={`${name}.from`} inputMode="decimal" size={8} value={field.from} disabled={disabled} aria-invalid={result.kind === "invalid"} onChange={(e) => set({ from: e.target.value })} />
      <label htmlFor={`${id}-to`} className="visually-hidden">
        {label} to
      </label>
      <span aria-hidden="true"> To </span>
      <input id={`${id}-to`} name={`${name}.to`} inputMode="decimal" size={8} placeholder="same" value={field.to} disabled={disabled} aria-invalid={result.kind === "invalid"} onChange={(e) => set({ to: e.target.value })} />
      <span className="unit"> {unit}</span>
      {result.kind === "invalid" && <p className="field-error">{result.error}</p>}
    </div>
  );
}
