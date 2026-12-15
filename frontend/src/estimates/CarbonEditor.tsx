/**
 * Your carbon factors (UI-006 §9.3, §9.4; D135, D137, D167, D175): one form over the format 1 carbon book. One row
 * per material in the carbon artifact's `materials` (per m³, or per kg with a density) and per connection type in
 * its `connections` (each), with fossil and stored (biogenic) factors as From and an optional To, typed in kg CO2e
 * and stored as grams, and an optional source and date. Rows for materials no longer in the design are kept.
 */

import { useEffect, useMemo, useState, type FormEvent } from "react";

import { ApiError, type Api } from "../api/client";
import type { CarbonBook, CarbonPayload, ConnectionFactor, MaterialFactor, StoredCarbonBook } from "../api/types";
import { ErrorNotice } from "../app/ErrorNotice";
import { typeLabel } from "../display/labels";
import { factorText, gramsToKgText, parseKgToGrams } from "../units/carbon";
import { placeByPrefix } from "./PriceEditor";
import { FieldErrors, rangeField, RangeInputs, rangeResult, type RangeField, type RangeResult } from "./range";

type FactorUnit = "m3" | "kg" | "each";

export interface FactorRow {
  kind: "material" | "connection";
  /** The material name or the connection type. */
  name: string;
  label: string;
  unused: boolean;
  kept: MaterialFactor | ConnectionFactor | null;
  unit: FactorUnit;
  density: string;
  fossil: RangeField;
  stored: RangeField;
  source: string;
  asOf: string;
  /** The table's factors, for comparison. */
  table: { fossil: string | null; stored: string | null };
}

export interface CarbonForm {
  meta: { source: string; as_of: string };
  rows: FactorRow[];
}

const gramsParser = (text: string): { ok: true; value: number } | { ok: false; error: string } => {
  const grams = parseKgToGrams(text);
  return grams === null ? { ok: false, error: "Enter kg CO2e such as 0.12 (at most three decimal places)." } : { ok: true, value: grams };
};
const kgField = (r: { low_g: number; high_g: number } | null | undefined) => rangeField(r ? { low: r.low_g, high: r.high_g } : null, gramsToKgText);

type Part = CarbonPayload["materials"][number]["fossil"];
function tableText(part: Part): string | null {
  if (part.from !== "table" || part.low_g === null || part.high_g === null || part.unit === null) return null;
  return `${factorText(part.low_g, part.high_g, part.unit)}${part.unit === "kg" && part.density_kg_m3 !== null ? ` at ${part.density_kg_m3} kg/m³` : ""}`;
}

export function initialCarbonForm(carbon: CarbonPayload, stored: StoredCarbonBook | null): CarbonForm {
  const book = stored?.book ?? null;
  const materials = new Map((book?.materials ?? []).map((m) => [m.material, m]));
  const connections = new Map((book?.connections ?? []).map((c) => [c.connection_type, c]));
  const row = (kind: FactorRow["kind"], name: string, label: string, kept: MaterialFactor | ConnectionFactor | null, unused: boolean, table: FactorRow["table"]): FactorRow => ({
    kind,
    name,
    label,
    unused,
    kept,
    unit: kept?.unit ?? (kind === "connection" ? "each" : "m3"),
    density: kept && "density_kg_m3" in kept && kept.density_kg_m3 != null ? String(kept.density_kg_m3) : "",
    fossil: kgField(kept?.fossil),
    stored: kgField(kept?.biogenic),
    source: kept?.source ?? "",
    asOf: kept?.as_of ?? "",
    table,
  });
  const rows: FactorRow[] = [
    ...carbon.materials.map((m) => row("material", m.material_name, m.material_name, materials.get(m.material_name) ?? null, false, { fossil: tableText(m.fossil), stored: tableText(m.stored) })),
    ...carbon.connections.map((c) => row("connection", c.connection_type, typeLabel(c.connection_type), connections.get(c.connection_type) ?? null, false, { fossil: tableText(c.fossil), stored: tableText(c.stored) })),
  ];
  for (const m of book?.materials ?? []) if (!carbon.materials.some((x) => x.material_name === m.material)) rows.push(row("material", m.material, m.material, m, true, { fossil: null, stored: null }));
  for (const c of book?.connections ?? [])
    if (!carbon.connections.some((x) => x.connection_type === c.connection_type)) rows.push(row("connection", c.connection_type, typeLabel(c.connection_type), c, true, { fossil: null, stored: null }));
  return { meta: book ? { source: book.source, as_of: book.as_of } : { source: "", as_of: new Date().toISOString().slice(0, 10) }, rows };
}

const rowId = (r: Pick<FactorRow, "kind" | "name">) => `${r.kind}:${r.name}`;

export interface CarbonResults {
  fossil: Map<string, RangeResult>;
  stored: Map<string, RangeResult>;
  density: Map<string, string | null>; // an error, or null
}

export function carbonResults(form: CarbonForm): CarbonResults {
  const fossil = new Map<string, RangeResult>();
  const stored = new Map<string, RangeResult>();
  const density = new Map<string, string | null>();
  for (const r of form.rows) {
    if (r.unused) continue;
    fossil.set(rowId(r), rangeResult(r.fossil, gramsParser));
    stored.set(rowId(r), rangeResult(r.stored, gramsParser));
    const hasFactor = fossil.get(rowId(r))!.kind === "range" || stored.get(rowId(r))!.kind === "range";
    density.set(rowId(r), r.unit === "kg" && hasFactor && !/^[1-9]\d*$/.test(r.density.trim()) ? "A factor per kg needs the material's density, in whole kg/m³." : null);
  }
  return { fossil, stored, density };
}

const carbonValid = (r: CarbonResults) => [...r.fossil.values(), ...r.stored.values()].every((x) => x.kind !== "invalid") && [...r.density.values()].every((d) => d === null);
const grams = (r: RangeResult) => (r.kind === "range" ? { low_g: r.low, high_g: r.high } : null);
const text = (s: string) => (s.trim() === "" ? null : s.trim());

/** The whole format 1 book to PUT, with the material names and connection types in submitted order, or null on a problem. */
export function buildCarbonBook(form: CarbonForm): { book: CarbonBook; materials: string[]; connections: string[] } | null {
  const results = carbonResults(form);
  if (!carbonValid(results)) return null;
  const materials: MaterialFactor[] = [];
  const connections: ConnectionFactor[] = [];
  for (const r of form.rows) {
    if (r.unused) {
      if (r.kind === "material" && r.kept) materials.push(r.kept as MaterialFactor);
      if (r.kind === "connection" && r.kept) connections.push(r.kept as ConnectionFactor);
      continue;
    }
    const fossil = grams(results.fossil.get(rowId(r))!);
    const biogenic = grams(results.stored.get(rowId(r))!);
    if (fossil === null && biogenic === null) continue;
    const common = { unit: r.unit, fossil, biogenic, source: text(r.source), as_of: text(r.asOf), note: r.kept?.note ?? null };
    if (r.kind === "material") materials.push({ material: r.name, ...common, density_kg_m3: r.unit === "kg" ? Number(r.density.trim()) : null });
    else connections.push({ connection_type: r.name as ConnectionFactor["connection_type"], ...common });
  }
  return {
    book: { format: 1, as_of: form.meta.as_of, source: form.meta.source.trim(), materials, connections },
    materials: materials.map((m) => m.material),
    connections: connections.map((c) => c.connection_type),
  };
}

export function CarbonEditor({ api, projectId, carbon, onSaved, onClose }: { api: Api; projectId: string; carbon: CarbonPayload; onSaved: () => void; onClose: () => void }) {
  const [stored, setStored] = useState<StoredCarbonBook | null | undefined>(undefined);
  const [form, setForm] = useState<CarbonForm | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [saving, setSaving] = useState(false);
  const [submitted, setSubmitted] = useState<{ materials: string[]; connections: string[] }>({ materials: [], connections: [] });

  useEffect(() => {
    api.getCarbonBook(projectId).then((book) => {
      setStored(book);
      setForm(initialCarbonForm(carbon, book));
    }, setError);
  }, [api, projectId]); // eslint-disable-line react-hooks/exhaustive-deps

  const results = useMemo(() => (form ? carbonResults(form) : null), [form]);
  const details = error instanceof ApiError && error.code === "VALIDATION_FAILED" ? error.details : [];
  // Paths name rows by submitted index; read them as `materials[<name>]` and `connections[<type>]`.
  const named = details.map((d) => {
    const rename = (p: string) =>
      p
        .replace(/^materials\[(\d+)\]/, (w, i: string) => (submitted.materials[Number(i)] !== undefined ? `material[${submitted.materials[Number(i)]}]` : w))
        .replace(/^connections\[(\d+)\]/, (w, i: string) => (submitted.connections[Number(i)] !== undefined ? `connection[${submitted.connections[Number(i)]}]` : w));
    return { ...d, path: rename(d.path), related_paths: d.related_paths?.map(rename) };
  });
  const prefixes = [...(form?.rows.map((r) => `${r.kind}[${r.name}]`) ?? []), "source", "as_of"];
  const { byPrefix, other } = placeByPrefix(named, prefixes, []);

  if (!form || !results) return error ? <ErrorNotice error={error} /> : <p>Loading your carbon factors…</p>;
  const setRow = (id: string, patch: Partial<FactorRow>) => setForm((f) => f && { ...f, rows: f.rows.map((r) => (rowId(r) === id ? { ...r, ...patch } : r)) });
  const valid = carbonValid(results);

  async function save(event: FormEvent) {
    event.preventDefault();
    if (!form) return;
    const built = buildCarbonBook(form);
    if (!built) return;
    setSaving(true);
    setError(null);
    setSubmitted({ materials: built.materials, connections: built.connections });
    try {
      await api.setCarbonBook(projectId, built.book);
      onSaved();
    } catch (e) {
      setError(e);
    } finally {
      setSaving(false);
    }
  }

  return (
    <form className="price-book carbon-editor" onSubmit={(e) => void save(e)} aria-labelledby="carbon-editor-heading" data-testid="carbon-editor" noValidate>
      <h3 id="carbon-editor-heading">Your carbon factors</h3>
      <p className="hint">
        Use a factor from an environmental product declaration (EPD) for the product you will buy. Stored carbon is shown beside the total and never subtracted. Enter kg CO2e; leave a
        row blank to use the carbon table's factor.{stored && ` Current book: version ${stored.version}.`}
      </p>
      {other.length > 0 && (
        <ul className="field-error" data-testid="carbon-editor-errors">
          {other.map((d, i) => (
            <li key={i}>
              <code>{d.path || "(book)"}</code>: <FieldErrors details={[d]} />
            </li>
          ))}
        </ul>
      )}
      <fieldset>
        <legend>About these factors</legend>
        <div className="field">
          <label htmlFor="ce-source">Source of these factors</label>
          <input id="ce-source" name="source" required placeholder="for example: Manufacturer EPDs" value={form.meta.source} onChange={(e) => setForm({ ...form, meta: { ...form.meta, source: e.target.value } })} />
          <FieldErrors details={byPrefix.source} />
        </div>
        <div className="field">
          <label htmlFor="ce-as-of">Factors as of</label>
          <input id="ce-as-of" name="as_of" type="date" required value={form.meta.as_of} onChange={(e) => setForm({ ...form, meta: { ...form.meta, as_of: e.target.value } })} />
          <FieldErrors details={byPrefix.as_of} />
        </div>
      </fieldset>
      {(["material", "connection"] as const).map((kind) => (
        <div key={kind}>
          <h4>{kind === "material" ? "Materials" : "Connections"}</h4>
          {form.rows
            .filter((r) => r.kind === kind)
            .map((r) => {
              const id = rowId(r);
              const htmlId = `ce-${kind}-${form.rows.indexOf(r)}`;
              const path = `${kind === "material" ? "materials" : "connections"}[${r.name}]`;
              const per = r.unit === "m3" ? "kg CO2e per m³" : r.unit === "kg" ? "kg CO2e per kg" : "kg CO2e each";
              return (
                <fieldset key={id} className="price-row" data-key={r.name} data-testid={`carbon-row-${r.name}`}>
                  <legend>
                    {r.label}
                    {r.unused && <span className="badge"> unused: no longer in the design</span>}
                  </legend>
                  {r.unused ? (
                    <p className="hint">Kept as stored.</p>
                  ) : (
                    <>
                      {kind === "material" && (
                        <div className="field inline">
                          <label htmlFor={`${htmlId}-unit`}>Per</label>
                          <select id={`${htmlId}-unit`} name={`${path}.unit`} value={r.unit} onChange={(e) => setRow(id, { unit: e.target.value as FactorUnit })}>
                            <option value="m3">m³</option>
                            <option value="kg">kg (with a density)</option>
                          </select>
                          {r.unit === "kg" && (
                            <>
                              <label htmlFor={`${htmlId}-density`}>Density (kg/m³)</label>
                              <input id={`${htmlId}-density`} name={`${path}.density_kg_m3`} inputMode="numeric" size={6} value={r.density} onChange={(e) => setRow(id, { density: e.target.value })} />
                            </>
                          )}
                        </div>
                      )}
                      {results.density.get(id) && <p className="field-error">{results.density.get(id)}</p>}
                      <RangeInputs id={`${htmlId}-fossil`} label={`Fossil, ${r.label}`} name={`${path}.fossil`} field={r.fossil} unit={per} result={results.fossil.get(id)!} onChange={(fossil) => setRow(id, { fossil })} />
                      <RangeInputs id={`${htmlId}-stored`} label={`Stored, ${r.label}`} name={`${path}.biogenic`} field={r.stored} unit={per} result={results.stored.get(id)!} onChange={(stored) => setRow(id, { stored })} />
                      {(r.table.fossil || r.table.stored) && (
                        <p className="hint table-value">
                          Table: fossil {r.table.fossil ?? "—"}; stored {r.table.stored ?? "—"}
                        </p>
                      )}
                      <details className="row-source">
                        <summary>Source and date</summary>
                        <div className="field">
                          <label htmlFor={`${htmlId}-source`}>Source</label>
                          <input id={`${htmlId}-source`} name={`${path}.source`} value={r.source} onChange={(e) => setRow(id, { source: e.target.value })} />
                        </div>
                        <div className="field">
                          <label htmlFor={`${htmlId}-as-of`}>Date</label>
                          <input id={`${htmlId}-as-of`} name={`${path}.as_of`} type="date" value={r.asOf} onChange={(e) => setRow(id, { asOf: e.target.value })} />
                        </div>
                      </details>
                    </>
                  )}
                  <FieldErrors details={byPrefix[`${kind}[${r.name}]`]} />
                </fieldset>
              );
            })}
        </div>
      ))}
      {!(error instanceof ApiError && error.code === "VALIDATION_FAILED") && <ErrorNotice error={error} />}
      {error instanceof ApiError && error.code === "VALIDATION_FAILED" && (
        <p className="error" role="alert">
          Not saved: {error.message}
        </p>
      )}
      <div className="actions">
        <button type="submit" disabled={saving || !valid || form.meta.source.trim() === ""}>
          {saving ? "Sending…" : "Save carbon factors"}
        </button>
        <button type="button" onClick={onClose} disabled={saving}>
          Cancel
        </button>
      </div>
    </form>
  );
}
