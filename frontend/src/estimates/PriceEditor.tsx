/**
 * Your prices (UI-006 §9.1, §9.2, §9.4; D135, D160, D162, D175): one form over the format 2 price book, replacing
 * UI-001's price-book form. Not a model command: no revision, no preview.
 *
 * - Lines: one row per estimate line, with Material and Labor as From and an optional To, a Labor choice (a price,
 *   included in the material price, or the table), and the row's optional source and date; the table's range is
 *   shown for comparison when the estimate's part comes from the table.
 * - Allowances (subcontractors, site work, permits): the table (or not entered), an amount, or excluded with a reason.
 * - Contingency: the table, or a percentage range (stored as basis points). Labor: excluded with a reason (D160).
 * - Parts the form does not show are kept as stored: rows for keys no longer in the estimate (shown, marked unused),
 *   and each row's note. A stored VS-01 book opens with its prices as material prices (D162); saving writes format 2.
 * - Timber and wall framing prices are typed per foot or per meter, wall layers per square foot or square meter,
 *   connections per piece, and allowances as amounts, converted exactly to the stored whole cents (`units/money.ts`).
 */

import { useEffect, useMemo, useState, type FormEvent } from "react";

import { ApiError, type Api } from "../api/client";
import type { EstimatePayload, ErrorDetail, LegacyPriceBook, PriceBook, PriceRow, StoredPriceBook } from "../api/types";
import { ErrorNotice } from "../app/ErrorNotice";
import type { UnitSystem } from "../units/length";
import { approxPerFoot, approxPerSquareFoot, areaPriceInputText, centsPerMeter, centsPerSquareMeter, formatCents, parseMoney, priceInputText } from "../units/money";
import { lineLabel, type ConnectionCatalog } from "../workspace/lineItems";
import { UnitRange } from "./costParts";
import { FieldErrors, rangeField, RangeInputs, rangeResult, type RangeField, type RangeResult } from "./range";
import { CATEGORY_LABEL, percentRange } from "./words";

type Unit = PriceRow["unit"];
type LineItem = EstimatePayload["line_items"][number];
export type AllowanceName = "subcontractors" | "site_work" | "permits";
export const ALLOWANCES: readonly AllowanceName[] = ["subcontractors", "site_work", "permits"];
type LaborMode = "price" | "included" | "table";
type AllowanceMode = "table" | "amount" | "excluded";

export interface LineRow {
  key: string;
  label: string;
  unit: Unit;
  kind: LineItem["kind"] | null;
  /** A stored row matching no line: kept unchanged, shown read-only. */
  unused: boolean;
  kept: PriceRow | null;
  material: RangeField;
  laborMode: LaborMode;
  labor: RangeField;
  source: string;
  asOf: string;
  line: LineItem | null;
}

export interface AllowanceState {
  mode: AllowanceMode;
  amount: RangeField;
  source: string;
  reason: string;
}

export interface PriceForm {
  meta: { source: string; geography: string; as_of: string };
  rows: LineRow[];
  allowances: Record<AllowanceName, AllowanceState>;
  contingency: { mode: "table" | "percent"; percent: RangeField; source: string };
  laborExcluded: { on: boolean; reason: string };
}

function isLegacy(book: PriceBook | LegacyPriceBook): book is LegacyPriceBook {
  return !("format" in book);
}

/** A stored book's rows in format 2: a VS-01 row is a material price of zero width (D162). */
export function storedRows(stored: StoredPriceBook | null): PriceRow[] {
  if (!stored) return [];
  const book = stored.book;
  if (isLegacy(book)) {
    return book.rows.map((r) => ({ key: r.key, unit: r.unit, material: { low_minor: r.unit_price_minor, high_minor: r.unit_price_minor }, labor: null, source: null, as_of: null, note: null }));
  }
  return book.rows;
}

/** Text for a per-unit price: per foot or meter ("m"), per sf or m² ("m2"), per piece ("each"). */
export function unitPriceText(cents: number, unit: Unit, units: UnitSystem): string {
  if (unit === "each") return (cents / 100).toFixed(2);
  return unit === "m2" ? areaPriceInputText(cents, units) : priceInputText(cents, units);
}

export function unitPriceLabel(unit: Unit, units: UnitSystem): string {
  if (unit === "each") return "$ each";
  if (unit === "m2") return units === "imperial" ? "$ per square foot" : "$ per square meter";
  return units === "imperial" ? "$ per ft" : "$ per m";
}

const amountText = (cents: number) => (cents / 100).toFixed(2);
const toRange = (r: { low_minor: number; high_minor: number } | null | undefined) => (r ? { low: r.low_minor, high: r.high_minor } : null);

function unitParser(unit: Unit | "total", units: UnitSystem) {
  return (text: string): { ok: true; value: number } | { ok: false; error: string } => {
    const parsed = parseMoney(text);
    if (!parsed.ok) return parsed;
    const cents = unit === "each" || unit === "total" ? parsed.cents : unit === "m2" ? centsPerSquareMeter(parsed.cents, units) : centsPerMeter(parsed.cents, units);
    return { ok: true, value: Number(cents) };
  };
}

/** "12.5" percent → 1250 basis points, exactly. */
export function parsePercent(text: string): { ok: true; value: number } | { ok: false; error: string } {
  const match = /^(\d{1,3})(?:\.(\d{1,2}))?\s*%?$/.exec(text.trim());
  if (!match) return { ok: false, error: "Enter a percentage such as 12.5 (at most two decimal places)." };
  return { ok: true, value: Number(match[1]) * 100 + Number((match[2] ?? "").padEnd(2, "0")) };
}
const percentText = (bp: number) => (bp / 100).toLocaleString("en-US", { maximumFractionDigits: 2, useGrouping: false });

export function initialForm(estimate: EstimatePayload, stored: StoredPriceBook | null, units: UnitSystem, catalog: ConnectionCatalog | null = null): PriceForm {
  const rows = storedRows(stored);
  const byKey = new Map(rows.map((r) => [r.key, r]));
  const line = (li: LineItem): LineRow => {
    const kept = byKey.get(li.key) ?? null;
    const text = (v: number) => unitPriceText(v, li.quantity_unit, units);
    const labor = kept?.labor ?? null;
    return {
      key: li.key,
      label: lineLabel(li, catalog),
      unit: li.quantity_unit,
      kind: li.kind,
      unused: false,
      kept,
      material: rangeField(toRange(kept?.material), text),
      laborMode: labor === "included" ? "included" : labor ? "price" : "table",
      labor: rangeField(labor && labor !== "included" ? toRange(labor) : null, text),
      source: kept?.source ?? "",
      asOf: kept?.as_of ?? "",
      line: li,
    };
  };
  const lines = estimate.line_items.map(line);
  for (const row of rows) {
    if (!lines.some((r) => r.key === row.key)) {
      const text = (v: number) => unitPriceText(v, row.unit, units);
      lines.push({
        key: row.key, label: row.key, unit: row.unit, kind: null, unused: true, kept: row,
        material: rangeField(toRange(row.material), text), laborMode: row.labor === "included" ? "included" : row.labor ? "price" : "table",
        labor: rangeField(row.labor && row.labor !== "included" ? toRange(row.labor) : null, text), source: row.source ?? "", asOf: row.as_of ?? "", line: null,
      });
    }
  }
  const book = stored && !isLegacy(stored.book) ? stored.book : null;
  const allowance = (name: AllowanceName): AllowanceState => {
    const entry = book?.allowances?.[name] ?? null;
    if (entry && "excluded" in entry) return { mode: "excluded", amount: rangeField(null, amountText), source: "", reason: entry.excluded };
    if (entry) return { mode: "amount", amount: rangeField(toRange(entry), amountText), source: entry.source ?? "", reason: "" };
    return { mode: "table", amount: rangeField(null, amountText), source: "", reason: "" };
  };
  const contingency = book?.contingency ?? null;
  return {
    meta: stored ? { source: stored.book.source, geography: stored.book.geography, as_of: stored.book.as_of } : { source: "", geography: "", as_of: new Date().toISOString().slice(0, 10) },
    rows: lines,
    allowances: { subcontractors: allowance("subcontractors"), site_work: allowance("site_work"), permits: allowance("permits") },
    contingency: contingency
      ? { mode: "percent", percent: rangeField({ low: contingency.low_bp, high: contingency.high_bp }, percentText), source: contingency.source ?? "" }
      : { mode: "table", percent: rangeField(null, percentText), source: "" },
    laborExcluded: book?.labor_excluded ? { on: true, reason: book.labor_excluded.reason } : { on: false, reason: "" },
  };
}

export interface FormResults {
  material: Map<string, RangeResult>;
  labor: Map<string, RangeResult>;
  allowances: Record<AllowanceName, RangeResult>;
  contingency: RangeResult;
  /** Client-side problems by field path: "allowances.site_work.excluded", "labor_excluded.reason". */
  problems: Record<string, string>;
}

export function formResults(form: PriceForm, units: UnitSystem): FormResults {
  const material = new Map<string, RangeResult>();
  const labor = new Map<string, RangeResult>();
  for (const row of form.rows) {
    if (row.unused) continue;
    material.set(row.key, rangeResult(row.material, unitParser(row.unit, units)));
    labor.set(row.key, row.laborMode === "price" ? rangeResult(row.labor, unitParser(row.unit, units)) : { kind: "blank" });
  }
  const problems: Record<string, string> = {};
  const allowances = {} as Record<AllowanceName, RangeResult>;
  for (const name of ALLOWANCES) {
    const a = form.allowances[name];
    allowances[name] = a.mode === "amount" ? rangeResult(a.amount, unitParser("total", units)) : { kind: "blank" };
    if (a.mode === "amount" && allowances[name].kind === "blank") problems[`allowances.${name}`] = "Enter an amount, or choose another option.";
    if (a.mode === "excluded" && a.reason.trim() === "") problems[`allowances.${name}.excluded`] = "Enter a reason, for example owner-builder.";
  }
  const contingency = form.contingency.mode === "percent" ? rangeResult(form.contingency.percent, parsePercent) : ({ kind: "blank" } as RangeResult);
  if (form.contingency.mode === "percent" && contingency.kind === "blank") problems.contingency = "Enter a percentage, or use the table.";
  if (form.laborExcluded.on && form.laborExcluded.reason.trim() === "") problems["labor_excluded.reason"] = "Enter a reason, for example we build it ourselves.";
  return { material, labor, allowances, contingency, problems };
}

export function formValid(results: FormResults): boolean {
  const all = [...results.material.values(), ...results.labor.values(), ...Object.values(results.allowances), results.contingency];
  return all.every((r) => r.kind !== "invalid") && Object.keys(results.problems).length === 0;
}

const money = (r: RangeResult) => (r.kind === "range" ? { low_minor: r.low, high_minor: r.high } : null);
const text = (s: string) => (s.trim() === "" ? null : s.trim());

/** The whole format 2 book to PUT, and the keys in its row order (for placing 422 details), or null when the form has a problem. */
export function buildPriceBook(form: PriceForm, units: UnitSystem): { book: PriceBook; keys: string[] } | null {
  const results = formResults(form, units);
  if (!formValid(results)) return null;
  const rows: PriceRow[] = [];
  for (const row of form.rows) {
    if (row.unused) {
      if (row.kept) rows.push(row.kept);
      continue;
    }
    const material = money(results.material.get(row.key)!);
    const labor = row.laborMode === "included" ? "included" : row.laborMode === "price" ? money(results.labor.get(row.key)!) : null;
    if (material === null && labor === null) continue;
    rows.push({ key: row.key, unit: row.unit, material, labor, source: text(row.source), as_of: text(row.asOf), note: row.kept?.note ?? null });
  }
  const allowances = Object.fromEntries(
    ALLOWANCES.map((name) => {
      const a = form.allowances[name];
      if (a.mode === "excluded") return [name, { excluded: a.reason.trim() }];
      const amount = money(results.allowances[name]);
      return [name, a.mode === "amount" && amount ? { ...amount, source: text(a.source) } : null];
    }),
  ) as PriceBook["allowances"];
  const c = results.contingency;
  return {
    book: {
      format: 2,
      currency: "USD",
      as_of: form.meta.as_of,
      source: form.meta.source.trim(),
      geography: form.meta.geography.trim(),
      rows,
      allowances,
      contingency: form.contingency.mode === "percent" && c.kind === "range" ? { low_bp: c.low, high_bp: c.high, source: text(form.contingency.source) } : null,
      labor_excluded: form.laborExcluded.on ? { reason: form.laborExcluded.reason.trim() } : null,
    },
    keys: rows.map((r) => r.key),
  };
}

/** A 422 detail's path in the form's terms: `rows[3]…` becomes `rows[<key>]…` by the submitted row order. */
export function localPath(path: string, keys: readonly string[]): string {
  return path.replace(/^rows\[(\d+)\]/, (whole, index: string) => (keys[Number(index)] !== undefined ? `rows[${keys[Number(index)]}]` : whole));
}

/** Details grouped by the form part their path (or a related path) falls under; the rest are listed at the top. */
export function placeByPrefix(details: readonly ErrorDetail[], prefixes: readonly string[], keys: readonly string[]): { byPrefix: Record<string, ErrorDetail[]>; other: ErrorDetail[] } {
  const byPrefix: Record<string, ErrorDetail[]> = {};
  const other: ErrorDetail[] = [];
  for (const detail of details) {
    const paths = [detail.path, ...(detail.related_paths ?? [])].map((p) => localPath(p, keys));
    const prefix = prefixes.find((pre) => paths.some((p) => p === pre || p.startsWith(`${pre}.`) || p.startsWith(`${pre}[`)));
    if (prefix) (byPrefix[prefix] ??= []).push({ ...detail, path: localPath(detail.path, keys) });
    else other.push(detail);
  }
  return { byPrefix, other };
}

/** What a typed range is stored as, shown before saving (UI-001 §5.1): whole cents per m, m², or piece. */
function StoredAs({ result, unit, units, testId }: { result: RangeResult | undefined; unit: Unit; units: UnitSystem; testId: string }) {
  if (!result || result.kind !== "range") return null;
  const text = (v: number) => formatCents(v);
  const range = result.low === result.high ? text(result.low) : `${text(result.low)}–${text(result.high)}`;
  const approx = (v: number) => (unit === "m2" ? approxPerSquareFoot(v) : approxPerFoot(v));
  return (
    <p className="hint stored-as" data-testid={testId}>
      Stored as {range}
      {unit === "each" ? " each" : unit === "m2" ? "/m²" : "/m"}
      {units === "imperial" && unit !== "each" && <span className="approx"> {result.low === result.high ? approx(result.low) : `${approx(result.low)}–${approx(result.high).replace(/^≈ /, "")}`}</span>}
    </p>
  );
}

function TableValue({ row, units }: { row: LineRow; units: UnitSystem }) {
  const parts = [
    { name: "Material", part: row.line?.material },
    { name: "Labor", part: row.line?.labor },
  ].filter((p) => p.part && p.part.from === "table" && p.part.status === "priced" && p.part.unit_low_minor !== null);
  if (parts.length === 0) return null;
  return (
    <p className="hint table-value">
      Table:{" "}
      {parts.map((p, i) => (
        <span key={p.name}>
          {i > 0 && "; "}
          {p.name.toLowerCase()} <UnitRange part={p.part!} kind={row.kind ?? "timber"} units={units} />
        </span>
      ))}
    </p>
  );
}

export function PriceEditor({
  api,
  projectId,
  estimate,
  catalog,
  units,
  onSaved,
  onClose,
}: {
  api: Api;
  projectId: string;
  estimate: EstimatePayload;
  catalog: ConnectionCatalog | null;
  units: UnitSystem;
  onSaved: () => void;
  onClose: () => void;
}) {
  const [stored, setStored] = useState<StoredPriceBook | null | undefined>(undefined);
  const [form, setForm] = useState<PriceForm | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [saving, setSaving] = useState(false);
  const [submittedKeys, setSubmittedKeys] = useState<string[]>([]);

  useEffect(() => {
    api.getPriceBook(projectId).then((book) => {
      setStored(book);
      setForm(initialForm(estimate, book, units, catalog));
    }, setError);
  }, [api, projectId]); // eslint-disable-line react-hooks/exhaustive-deps

  // Untouched fields follow the display units; typed text is kept as typed.
  useEffect(() => {
    setForm((f) => {
      if (!f) return f;
      const follow = (field: RangeField, unit: Unit) =>
        field.dirty || !field.stored ? field : { ...field, from: unitPriceText(field.stored.low, unit, units), to: field.stored.high === field.stored.low ? "" : unitPriceText(field.stored.high, unit, units) };
      return { ...f, rows: f.rows.map((r) => ({ ...r, material: follow(r.material, r.unit), labor: follow(r.labor, r.unit) })) };
    });
  }, [units]);

  const results = useMemo(() => (form ? formResults(form, units) : null), [form, units]);
  const details = error instanceof ApiError && error.code === "VALIDATION_FAILED" ? error.details : [];
  const prefixes = useMemo(
    () => [
      ...(form?.rows.map((r) => `rows[${r.key}]`) ?? []),
      ...ALLOWANCES.map((a) => `allowances.${a}`),
      "contingency",
      "labor_excluded",
      "source",
      "geography",
      "as_of",
    ],
    [form?.rows],
  );
  const { byPrefix, other } = placeByPrefix(details, prefixes, submittedKeys);

  if (!form || !results) return error ? <ErrorNotice error={error} /> : <p>Loading your prices…</p>;
  const setRow = (key: string, patch: Partial<LineRow>) => setForm((f) => f && { ...f, rows: f.rows.map((r) => (r.key === key ? { ...r, ...patch } : r)) });
  const setAllowance = (name: AllowanceName, patch: Partial<AllowanceState>) =>
    setForm((f) => f && { ...f, allowances: { ...f.allowances, [name]: { ...f.allowances[name], ...patch } } });
  const categories = new Map(estimate.categories.map((c) => [c.category, c]));
  const contingencyTable = categories.get("contingency");
  const valid = formValid(results);

  async function save(event: FormEvent) {
    event.preventDefault();
    if (!form) return;
    const built = buildPriceBook(form, units);
    if (!built) return;
    setSaving(true);
    setError(null);
    setSubmittedKeys(built.keys);
    try {
      await api.setPriceBook(projectId, built.book);
      onSaved();
    } catch (e) {
      setError(e); // the form keeps its values after every refusal (§9.4)
    } finally {
      setSaving(false);
    }
  }

  return (
    <form className="price-book price-editor" onSubmit={(e) => void save(e)} aria-labelledby="price-editor-heading" data-testid="price-editor" noValidate>
      <h3 id="price-editor-heading">Your prices</h3>
      <p className="hint">
        Your own prices, in place of the price table's. Currency: USD. Enter a single price in From, or a range in From and To. Leave a line blank to use the price table's price, or to
        leave it as missing information.{stored && ` Current book: version ${stored.version}.`}
      </p>
      {other.length > 0 && (
        <ul className="field-error" data-testid="price-editor-errors">
          {other.map((d, i) => (
            <li key={i}>
              <code>{d.path || "(book)"}</code>: <FieldErrors details={[d]} />
            </li>
          ))}
        </ul>
      )}
      <fieldset>
        <legend>About these prices</legend>
        {(
          [
            ["source", "Source of these prices"],
            ["geography", "Region"],
          ] as const
        ).map(([field, label]) => (
          <div className="field" key={field}>
            <label htmlFor={`pe-${field}`}>{label}</label>
            <input
              id={`pe-${field}`}
              name={field}
              required
              placeholder={field === "source" ? "for example: Quotes from our framer" : "for example: Addison County, VT"}
              value={form.meta[field]}
              onChange={(e) => setForm({ ...form, meta: { ...form.meta, [field]: e.target.value } })}
            />
            <FieldErrors details={byPrefix[field]} />
          </div>
        ))}
        <div className="field">
          <label htmlFor="pe-as-of">Prices as of</label>
          <input id="pe-as-of" name="as_of" type="date" required value={form.meta.as_of} onChange={(e) => setForm({ ...form, meta: { ...form.meta, as_of: e.target.value } })} />
          <FieldErrors details={byPrefix.as_of} />
        </div>
      </fieldset>
      <h4>Lines</h4>
      {form.rows.map((row, index) => {
        const id = `pe-row-${index}`;
        const unit = unitPriceLabel(row.unit, units);
        return (
          <fieldset key={row.key} className="price-row" data-key={row.key} data-testid={`price-row-${row.key}`}>
            <legend>
              {row.label}
              {row.unused && <span className="badge"> unused: matches no line item</span>}
            </legend>
            {row.unused ? (
              <p className="hint">Kept as stored.</p>
            ) : (
              <>
                <RangeInputs
                  id={`${id}-material`}
                  label={`Material, ${row.label}`}
                  name={`rows[${row.key}].material`}
                  field={row.material}
                  unit={unit}
                  result={results.material.get(row.key)!}
                  onChange={(material) => setRow(row.key, { material })}
                />
                <StoredAs result={results.material.get(row.key)} unit={row.unit} units={units} testId={`stored-${row.key}`} />
                <div className="field inline">
                  <label htmlFor={`${id}-labor-mode`}>Labor</label>
                  <select id={`${id}-labor-mode`} name={`rows[${row.key}].labor.mode`} value={row.laborMode} onChange={(e) => setRow(row.key, { laborMode: e.target.value as LaborMode })}>
                    <option value="table">Use the table</option>
                    <option value="price">A price</option>
                    <option value="included">Included in the material price</option>
                  </select>
                </div>
                {row.laborMode === "price" && (
                  <RangeInputs
                    id={`${id}-labor`}
                    label={`Labor, ${row.label}`}
                    name={`rows[${row.key}].labor`}
                    field={row.labor}
                    unit={unit}
                    result={results.labor.get(row.key)!}
                    onChange={(labor) => setRow(row.key, { labor })}
                  />
                )}
                <TableValue row={row} units={units} />
                <details className="row-source">
                  <summary>Source and date</summary>
                  <div className="field">
                    <label htmlFor={`${id}-source`}>Source</label>
                    <input id={`${id}-source`} name={`rows[${row.key}].source`} value={row.source} onChange={(e) => setRow(row.key, { source: e.target.value })} />
                  </div>
                  <div className="field">
                    <label htmlFor={`${id}-as-of`}>Date</label>
                    <input id={`${id}-as-of`} name={`rows[${row.key}].as_of`} type="date" value={row.asOf} onChange={(e) => setRow(row.key, { asOf: e.target.value })} />
                  </div>
                </details>
              </>
            )}
            <FieldErrors details={byPrefix[`rows[${row.key}]`]} />
          </fieldset>
        );
      })}
      <h4>Allowances</h4>
      {ALLOWANCES.map((name) => {
        const a = form.allowances[name];
        const category = categories.get(name);
        const tableHasRow = category?.from === "table";
        const nullLabel = tableHasRow ? "Use the table" : category?.status === "missing" && a.mode === "table" ? "Not entered" : "Use the table, if it has a row";
        const id = `pe-allowance-${name}`;
        return (
          <fieldset key={name} className="allowance" data-allowance={name}>
            <legend>{CATEGORY_LABEL[name]}</legend>
            {category?.description && <p className="hint">{category.description}</p>}
            {(
              [
                ["table", nullLabel],
                ["amount", "Enter an amount"],
                ["excluded", "Excluded"],
              ] as const
            ).map(([mode, label]) => (
              <label key={mode} className="choice">
                <input type="radio" name={`allowances.${name}.mode`} value={mode} checked={a.mode === mode} onChange={() => setAllowance(name, { mode })} /> {label}
              </label>
            ))}
            {a.mode === "amount" && (
              <>
                <RangeInputs
                  id={`${id}-amount`}
                  label={`${CATEGORY_LABEL[name]} amount`}
                  name={`allowances.${name}`}
                  field={a.amount}
                  unit="$"
                  result={results.allowances[name]}
                  onChange={(amount) => setAllowance(name, { amount })}
                />
                <div className="field">
                  <label htmlFor={`${id}-source`}>Source (optional)</label>
                  <input id={`${id}-source`} name={`allowances.${name}.source`} value={a.source} onChange={(e) => setAllowance(name, { source: e.target.value })} />
                </div>
              </>
            )}
            {a.mode === "excluded" && (
              <div className="field">
                <label htmlFor={`${id}-reason`}>Reason</label>
                <input id={`${id}-reason`} name={`allowances.${name}.excluded`} placeholder="for example: owner-builder" value={a.reason} onChange={(e) => setAllowance(name, { reason: e.target.value })} />
              </div>
            )}
            {(results.problems[`allowances.${name}`] || results.problems[`allowances.${name}.excluded`]) && (
              <p className="field-error">{results.problems[`allowances.${name}`] ?? results.problems[`allowances.${name}.excluded`]}</p>
            )}
            <FieldErrors details={byPrefix[`allowances.${name}`]} />
          </fieldset>
        );
      })}
      <fieldset className="contingency">
        <legend>Contingency</legend>
        <label className="choice">
          <input type="radio" name="contingency.mode" checked={form.contingency.mode === "table"} onChange={() => setForm({ ...form, contingency: { ...form.contingency, mode: "table" } })} /> Use the table
          {contingencyTable?.from === "table" && contingencyTable.low_bp !== null && contingencyTable.high_bp !== null && ` (${percentRange(contingencyTable.low_bp, contingencyTable.high_bp)})`}
        </label>
        <label className="choice">
          <input type="radio" name="contingency.mode" checked={form.contingency.mode === "percent"} onChange={() => setForm({ ...form, contingency: { ...form.contingency, mode: "percent" } })} /> A
          percentage
        </label>
        {form.contingency.mode === "percent" && (
          <>
            <RangeInputs
              id="pe-contingency"
              label="Contingency"
              name="contingency"
              field={form.contingency.percent}
              unit="%"
              result={results.contingency}
              onChange={(percent) => setForm({ ...form, contingency: { ...form.contingency, percent } })}
            />
            <div className="field">
              <label htmlFor="pe-contingency-source">Source (optional)</label>
              <input id="pe-contingency-source" name="contingency.source" value={form.contingency.source} onChange={(e) => setForm({ ...form, contingency: { ...form.contingency, source: e.target.value } })} />
            </div>
          </>
        )}
        {results.problems.contingency && <p className="field-error">{results.problems.contingency}</p>}
        <FieldErrors details={byPrefix.contingency} />
      </fieldset>
      <fieldset className="labor-excluded">
        <legend>Labor</legend>
        <label className="choice">
          <input type="checkbox" name="labor_excluded" checked={form.laborExcluded.on} onChange={(e) => setForm({ ...form, laborExcluded: { ...form.laborExcluded, on: e.target.checked } })} /> Exclude all labor (we
          build it ourselves)
        </label>
        <p className="hint">A labor price entered on a line still counts.</p>
        {form.laborExcluded.on && (
          <div className="field">
            <label htmlFor="pe-labor-reason">Reason</label>
            <input id="pe-labor-reason" name="labor_excluded.reason" value={form.laborExcluded.reason} onChange={(e) => setForm({ ...form, laborExcluded: { ...form.laborExcluded, reason: e.target.value } })} />
          </div>
        )}
        {results.problems["labor_excluded.reason"] && <p className="field-error">{results.problems["labor_excluded.reason"]}</p>}
        <FieldErrors details={byPrefix.labor_excluded} />
      </fieldset>
      {!(error instanceof ApiError && error.code === "VALIDATION_FAILED") && <ErrorNotice error={error} />}
      {error instanceof ApiError && error.code === "VALIDATION_FAILED" && (
        <p className="error" role="alert">
          Not saved: {error.message}
        </p>
      )}
      <div className="actions">
        <button type="submit" disabled={saving || !valid || form.meta.source.trim() === "" || form.meta.geography.trim() === ""}>
          {saving ? "Sending…" : "Save prices"}
        </button>
        <button type="button" onClick={onClose} disabled={saving}>
          Cancel
        </button>
      </div>
    </form>
  );
}
