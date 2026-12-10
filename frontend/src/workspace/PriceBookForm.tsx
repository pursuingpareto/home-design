/**
 * Price-book form (UI-001 §5.1; artifacts.md §8.2). Not a model command: no revision, no preview.
 *
 * - Rows come from the estimate's line items, plus stored rows that match none (kept, marked unused,
 *   with their stored unit).
 * - EST-002 §14: the book is written in format 2. Each field is the line's **material point price** (a range of zero
 *   width, "your price"); every other part of a stored book (a row's labor, source, date, and note; the allowances,
 *   the contingency, and the labor exclusion) is kept unchanged when it saves. A stored VS-01 book (no format) is read
 *   as material prices (D162) and saved in format 2. Labor, allowance, contingency, and exclusion editors are UI-006's.
 * - Timber and wall framing prices are typed per foot (imperial) or per meter (metric) and parsed exactly to
 *   cents; the book stores whole cents per meter, so per-foot prices are converted and rounded half-even,
 *   and the stored value is shown before saving. Assembly prices ("m2", ART-003 §10, D085) are typed per
 *   square foot or per square meter and converted the same way to whole cents per square meter.
 *   Connection prices are per piece ("each", ART-002 §7.3, §9): whole cents, never converted. An untouched
 *   row keeps its stored value exactly.
 */

import { useEffect, useMemo, useState, type FormEvent } from "react";

import { ApiError, type Api } from "../api/client";
import type { EstimatePayload, LegacyPriceBook, PriceBook, PriceRow, StoredPriceBook } from "../api/types";
import { ErrorNotice } from "../app/ErrorNotice";
import type { UnitSystem } from "../units/length";
import { approxPerFoot, approxPerSquareFoot, areaPriceInputText, centsPerMeter, centsPerSquareMeter, formatCents, parseMoney, priceInputText } from "../units/money";
import { describeDetail, placeDetails } from "./commands";
import { lineLabel, type ConnectionCatalog } from "./lineItems";

type Unit = PriceRow["unit"];

interface Row {
  key: string;
  label: string;
  unit: Unit;
  unused: boolean;
  stored: number | null; // the material point price: whole cents per meter ("m"), per square meter ("m2"), or per piece ("each")
  text: string;
  dirty: boolean;
  /** The stored row, whose other parts (labor, source, date, note) are kept when the form saves (EST-002 §14). */
  kept?: PriceRow | null;
}

type BookMeta = { source: string; geography: string; as_of: string };
type Extras = Pick<PriceBook, "allowances" | "contingency" | "labor_excluded">;
const NO_EXTRAS: Extras = { allowances: { subcontractors: null, site_work: null, permits: null }, contingency: null, labor_excluded: null };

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

/** The parts of a stored book the form does not edit (allowances, contingency, labor exclusion), kept as stored. */
export function storedExtras(stored: StoredPriceBook | null): Extras {
  if (!stored || isLegacy(stored.book)) return NO_EXTRAS;
  return { allowances: stored.book.allowances, contingency: stored.book.contingency, labor_excluded: stored.book.labor_excluded };
}

/** The point price a field shows: the stored material's, when it is a point; a range is shown as its low end. */
function pointPrice(row: PriceRow | undefined): number | null {
  return row?.material ? row.material.low_minor : null;
}

export type RowResult = { kind: "blank" } | { kind: "price"; unitPriceMinor: number } | { kind: "invalid"; error: string };

export function rowResult(row: Pick<Row, "unit" | "stored" | "text" | "dirty">, units: UnitSystem): RowResult {
  if (!row.dirty) return row.stored === null ? { kind: "blank" } : { kind: "price", unitPriceMinor: row.stored };
  if (row.text.trim() === "") return { kind: "blank" };
  const parsed = parseMoney(row.text);
  if (!parsed.ok) return { kind: "invalid", error: parsed.error };
  const cents = row.unit === "each" ? parsed.cents : row.unit === "m2" ? centsPerSquareMeter(parsed.cents, units) : centsPerMeter(parsed.cents, units);
  return { kind: "price", unitPriceMinor: Number(cents) };
}

/** Text for a row's input: per foot or meter for "m" rows, per sf or m² for "m2" rows, per piece for "each" rows. */
export function rowText(stored: number | null, unit: Unit, units: UnitSystem): string {
  if (stored === null) return "";
  if (unit === "each") return (stored / 100).toFixed(2);
  return unit === "m2" ? areaPriceInputText(stored, units) : priceInputText(stored, units);
}

/**
 * The format 2 book to PUT, or null when a row is invalid. A field's price is the row's material point price; a stored
 * row's other parts are kept; a blank field leaves the material to the price table, and a row with nothing left is
 * left out. ``extras`` (allowances, contingency, labor exclusion) are kept as stored.
 */
export function buildBook(
  meta: BookMeta,
  rows: Pick<Row, "key" | "unit" | "stored" | "text" | "dirty" | "kept">[],
  units: UnitSystem,
  extras: Extras = NO_EXTRAS,
): { book: PriceBook; keys: string[] } | null {
  const out: PriceBook["rows"] = [];
  for (const row of rows) {
    const result = rowResult(row, units);
    if (result.kind === "invalid") return null;
    const kept = row.kept ?? null;
    const unchanged = kept !== null && !row.dirty;
    const material = unchanged ? kept.material : result.kind === "price" ? { low_minor: result.unitPriceMinor, high_minor: result.unitPriceMinor } : null;
    const base: PriceRow = kept ?? { key: row.key, unit: row.unit, material: null, labor: null, source: null, as_of: null, note: null };
    const next: PriceRow = { ...base, material };
    if (next.material !== null || next.labor !== null) out.push(next);
  }
  return {
    book: { format: 2, currency: "USD", as_of: meta.as_of, source: meta.source.trim(), geography: meta.geography.trim(), rows: out, ...extras },
    keys: out.map((r) => r.key),
  };
}

export function initialRows(estimate: EstimatePayload, stored: StoredPriceBook | null, units: UnitSystem, catalog: ConnectionCatalog | null = null): Row[] {
  const byKey = new Map(storedRows(stored).map((r) => [r.key, r]));
  const rows: Row[] = estimate.line_items.map((li) => {
    const kept = byKey.get(li.key) ?? null;
    const price = pointPrice(kept ?? undefined);
    return { key: li.key, label: lineLabel(li, catalog), unit: li.quantity_unit, unused: false, stored: price, text: rowText(price, li.quantity_unit, units), dirty: false, kept };
  });
  for (const row of storedRows(stored)) {
    if (!rows.some((r) => r.key === row.key)) {
      const price = pointPrice(row);
      rows.push({ key: row.key, label: row.key, unit: row.unit, unused: true, stored: price, text: rowText(price, row.unit, units), dirty: false, kept: row });
    }
  }
  return rows;
}

export function PriceBookForm({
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
  const [rows, setRows] = useState<Row[]>([]);
  const [meta, setMeta] = useState({ source: "", geography: "", as_of: new Date().toISOString().slice(0, 10) });
  const [error, setError] = useState<unknown>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [submittedKeys, setSubmittedKeys] = useState<string[]>([]);

  useEffect(() => {
    api.getPriceBook(projectId).then((book) => {
      setStored(book);
      setRows(initialRows(estimate, book, units, catalog));
      if (book) setMeta({ source: book.book.source, geography: book.book.geography, as_of: book.book.as_of });
    }, setError);
  }, [api, projectId]); // eslint-disable-line react-hooks/exhaustive-deps

  // Untouched rows follow the display units; typed text is kept as typed.
  useEffect(() => {
    setRows((rs) => rs.map((r) => (r.dirty ? r : { ...r, text: rowText(r.stored, r.unit, units) })));
  }, [units]);

  const lengthLabel = units === "imperial" ? "per linear foot" : "per meter";
  const areaLabel = units === "imperial" ? "per square foot" : "per square meter";
  const unitLabel = (unit: Unit) => (unit === "each" ? "each" : unit === "m2" ? areaLabel : lengthLabel);
  const details = error instanceof ApiError ? error.details : [];
  // A row's errors are those at its price or its unit (PRICE_UNIT_MISMATCH, ART-002 §7.3).
  const rowFields = useMemo(
    () =>
      Object.fromEntries(
        submittedKeys.flatMap((key, k) => [
          [key, `rows[${k}].material.low_minor`],
          [`${key}\u0000high`, `rows[${k}].material.high_minor`],
          [`${key}\u0000unit`, `rows[${k}].unit`],
        ]),
      ),
    [submittedKeys],
  );
  const { byField: rowErrors, other } = placeDetails(details, { ...rowFields, source: "source", geography: "geography", as_of: "as_of" } as Record<string, string>);

  async function save(event: FormEvent) {
    event.preventDefault();
    const built = buildBook(meta, rows, units, storedExtras(stored ?? null));
    if (!built) return;
    setSaving(true);
    setError(null);
    setNotice(null);
    setSubmittedKeys(built.keys);
    try {
      const loadedVersion = stored?.version ?? 0;
      const result = await api.setPriceBook(projectId, built.book);
      const latest = await api.getPriceBook(projectId);
      setStored(latest);
      setRows(initialRows(estimate, latest, units, catalog));
      setNotice(
        result.version === loadedVersion + 1
          ? `Saved as version ${result.version}.`
          : `Saved as version ${result.version}. Another change was saved after this form was opened; the current book is shown.`,
      );
      onSaved();
    } catch (e) {
      setError(e);
    } finally {
      setSaving(false);
    }
  }

  if (stored === undefined && !error) return <p>Loading price book…</p>;
  return (
    <form className="price-book" onSubmit={save} aria-labelledby="price-book-heading" data-testid="price-book-form">
      <h3 id="price-book-heading">Unit prices</h3>
      <p className="hint">
        Your material prices, in place of the price table's (labor, allowances, and contingency come from the table or stay as you set them). Currency: USD. Timber and wall framing prices are entered {lengthLabel} and stored in whole cents per meter; wall layer prices are entered {areaLabel} and
        stored in whole cents per square meter; connection prices are entered and stored per piece. Leave a price blank to use the price table's, or to leave it as missing information.
        {stored && ` Current book: version ${stored.version}.`}
      </p>
      {(["source", "geography"] as const).map((field) => (
        <div className="field" key={field}>
          <label htmlFor={`pb-${field}`}>{field === "source" ? "Source" : "Geography"}</label>
          <input id={`pb-${field}`} required value={meta[field]} onChange={(e) => setMeta((m) => ({ ...m, [field]: e.target.value }))} />
          {(rowErrors[field] ?? []).map((d, i) => (
            <p className="field-error" key={i}>
              {describeDetail(d)}
            </p>
          ))}
        </div>
      ))}
      <div className="field">
        <label htmlFor="pb-as-of">Prices as of</label>
        <input id="pb-as-of" type="date" required value={meta.as_of} onChange={(e) => setMeta((m) => ({ ...m, as_of: e.target.value }))} />
      </div>
      <table>
        <thead>
          <tr>
            <th scope="col">Item</th>
            <th scope="col">Price</th>
            <th scope="col">Stored</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row, index) => {
            const result = rowResult(row, units);
            const id = `pb-row-${index}`;
            return (
              <tr key={row.key} data-key={row.key}>
                <td>
                  <label htmlFor={id}>{row.label}</label>
                  {row.unused && <span className="badge"> unused: matches no line item</span>}
                </td>
                <td>
                  <input
                    id={id}
                    inputMode="decimal"
                    value={row.text}
                    aria-invalid={result.kind === "invalid"}
                    onChange={(e) => setRows((rs) => rs.map((r, i) => (i === index ? { ...r, text: e.target.value, dirty: true } : r)))}
                  />
                  <span className="unit"> {unitLabel(row.unit)}</span>
                  {result.kind === "invalid" && <p className="field-error">{result.error}</p>}
                  {[...(rowErrors[row.key] ?? []), ...(rowErrors[`${row.key}\u0000high`] ?? []), ...(rowErrors[`${row.key}\u0000unit`] ?? [])].map((d, i) => (
                    <p className="field-error" key={i}>
                      {describeDetail(d)}
                    </p>
                  ))}
                </td>
                <td data-testid={`stored-${row.key}`}>
                  {result.kind === "price" && row.unit === "each" ? (
                    `${formatCents(result.unitPriceMinor)} each`
                  ) : result.kind === "price" && row.unit === "m2" ? (
                    <>
                      {formatCents(result.unitPriceMinor)}/m²
                      {units === "imperial" && <span className="approx"> {approxPerSquareFoot(result.unitPriceMinor)}</span>}
                    </>
                  ) : result.kind === "price" ? (
                    <>
                      {formatCents(result.unitPriceMinor)}/m
                      {units === "imperial" && <span className="approx"> {approxPerFoot(result.unitPriceMinor)}</span>}
                    </>
                  ) : (
                    "Not set"
                  )}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
      {other.length > 0 && (
        <ul className="field-error">
          {other.map((d, i) => (
            <li key={i}>
              <code>{d.path || "(book)"}</code>: {describeDetail(d)}
            </li>
          ))}
        </ul>
      )}
      <ErrorNotice error={error} />
      {notice && (
        <p className="notice" role="status">
          {notice}
        </p>
      )}
      <div className="actions">
        <button type="submit" disabled={saving || rows.some((r) => rowResult(r, units).kind === "invalid")}>
          {saving ? "Saving…" : "Save prices"}
        </button>
        <button type="button" onClick={onClose}>
          Close
        </button>
      </div>
    </form>
  );
}
