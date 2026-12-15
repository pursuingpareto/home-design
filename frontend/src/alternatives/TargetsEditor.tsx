/**
 * Your targets (UI-007 §9; D141): a frame-and-walls budget, an embodied carbon ceiling, and a wall U-value target, each
 * optional. Compared, never enforced: the words are "target" only. Saving creates no revision. The fields are named by
 * their body paths (§16), and a 422's details land on them with the values kept (as UI-006 §9.4).
 */

import { useEffect, useState, type FormEvent } from "react";

import { ApiError, type Api } from "../api/client";
import type { ErrorDetail, StoredTargets, Targets } from "../api/types";
import { ErrorNotice } from "../app/ErrorNotice";
import { formatCents, parseMoney } from "../units/money";
import { R_IP_PER_SI } from "../units/thermal";
import type { UnitSystem } from "../units/length";
import { DetailLine } from "../workspace/DetailLine";
import { snapshotLabels } from "../workspace/wallLabels";

type Key = "budget" | "carbon" | "u";
const PATH: Record<Key, string> = { budget: "budget.amount_minor", carbon: "carbon_kg", u: "wall_u_value_w_m2_k" };

interface Field {
  text: string;
  notSet: boolean;
  dirty: boolean;
}

/** Tonnes as typed, to three decimals, as whole kilograms; null when it is not such a number. */
export function tonnesToKg(text: string): number | null {
  const match = /^(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d{1,3}))?$/.exec(text.trim());
  if (!match) return null;
  const kg = Number((match[1] ?? "0").replace(/,/g, "")) * 1000 + Number((match[2] ?? "").padEnd(3, "0") || "0");
  return Number.isSafeInteger(kg) ? kg : null;
}

/** A U-value typed in the units switch's system (D089), in W/(m²·K): imperial × R_IP_PER_SI, exactly as `uValue` divides. */
export function uToSi(text: string, units: UnitSystem): number | null {
  const trimmed = text.trim();
  if (!/^\d+(?:\.\d+)?$/.test(trimmed)) return null;
  const value = Number(trimmed);
  return units === "metric" ? value : value * R_IP_PER_SI;
}

const uText = (si: number, units: UnitSystem) => (units === "metric" ? si : si / R_IP_PER_SI).toFixed(3);
const kgToTonnesText = (kg: number) => (kg / 1000).toLocaleString("en-US", { minimumFractionDigits: 0, maximumFractionDigits: 3, useGrouping: false });

function fieldsOf(stored: StoredTargets | null, units: UnitSystem): Record<Key, Field> {
  const t = stored?.targets;
  return {
    budget: { text: t?.budget ? formatCents(t.budget.amount_minor).replace(/^\$/, "") : "", notSet: !t?.budget, dirty: false },
    carbon: { text: t?.carbon_kg != null ? kgToTonnesText(t.carbon_kg) : "", notSet: t?.carbon_kg == null, dirty: false },
    u: { text: t?.wall_u_value_w_m2_k != null ? uText(t.wall_u_value_w_m2_k, units) : "", notSet: t?.wall_u_value_w_m2_k == null, dirty: false },
  };
}

export function TargetsEditor({ api, projectId, units, onSaved, onClose }: { api: Api; projectId: string; units: UnitSystem; onSaved: () => void; onClose: () => void }) {
  const [stored, setStored] = useState<StoredTargets | null | undefined>(undefined);
  const [fields, setFields] = useState<Record<Key, Field> | null>(null);
  const [problems, setProblems] = useState<Partial<Record<Key, string>>>({});
  const [failure, setFailure] = useState<unknown>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    let live = true;
    api.getTargets(projectId).then(
      (t) => {
        if (!live) return;
        setStored(t);
        setFields(fieldsOf(t, units));
      },
      (e) => live && setFailure(e),
    );
    return () => {
      live = false;
    };
  }, [api, projectId]); // eslint-disable-line react-hooks/exhaustive-deps -- read once per opening; the unit switch re-labels below

  // The unit switch re-expresses an untouched U-value in the new system; a typed one is kept as typed.
  useEffect(() => {
    setFields((f) => (f && !f.u.dirty && stored !== undefined ? { ...f, u: fieldsOf(stored, units).u } : f));
  }, [units]); // eslint-disable-line react-hooks/exhaustive-deps

  const set = (key: Key, patch: Partial<Field>) => setFields((f) => (f ? { ...f, [key]: { ...f[key], ...patch, dirty: true } } : f));

  function body(): Targets | null {
    if (!fields) return null;
    const t = stored?.targets;
    const next: Partial<Record<Key, string>> = {};
    let budget: Targets["budget"] = null;
    if (!fields.budget.notSet) {
      if (!fields.budget.dirty && t?.budget) budget = t.budget;
      else {
        const parsed = parseMoney(fields.budget.text);
        if (parsed.ok) budget = { currency: "USD", amount_minor: Number(parsed.cents) };
        else next.budget = parsed.error.replace("Prices", "A budget");
      }
    }
    let carbon: number | null = null;
    if (!fields.carbon.notSet) {
      if (!fields.carbon.dirty && t?.carbon_kg != null) carbon = t.carbon_kg;
      else {
        carbon = tonnesToKg(fields.carbon.text);
        if (carbon === null) next.carbon = "Enter tonnes such as 10.4 (at most three decimal places).";
      }
    }
    let u: number | null = null;
    if (!fields.u.notSet) {
      if (!fields.u.dirty && t?.wall_u_value_w_m2_k != null) u = t.wall_u_value_w_m2_k;
      else {
        u = uToSi(fields.u.text, units);
        if (u === null) next.u = "Enter a number such as 0.2.";
      }
    }
    setProblems(next);
    if (Object.keys(next).length > 0) return null;
    return { format: 1, budget, carbon_kg: carbon, wall_u_value_w_m2_k: u };
  }

  async function save(event: FormEvent) {
    event.preventDefault();
    const targets = body();
    if (!targets) return;
    setSaving(true);
    setFailure(null);
    try {
      await api.setTargets(projectId, targets);
      onSaved();
    } catch (e) {
      setFailure(e); // the values are kept
    } finally {
      setSaving(false);
    }
  }

  const details: ErrorDetail[] = failure instanceof ApiError ? failure.details : [];
  const on = (key: Key) => details.filter((d) => (key === "budget" ? d.path.startsWith("budget") : d.path === PATH[key]));
  const other = details.filter((d) => !(["budget", "carbon", "u"] as Key[]).some((k) => on(k).includes(d)));
  const labels = snapshotLabels(null, units);
  const uUnit = units === "metric" ? "W/(m²·K)" : "Btu/(h·ft²·°F)";

  const row = (key: Key, id: string, label: string, unit: string, note?: string) => {
    if (!fields) return null;
    const field = fields[key];
    const fieldDetails = on(key);
    const invalid = problems[key] !== undefined || fieldDetails.length > 0;
    return (
      <fieldset className="target-field" data-target={key}>
        <legend>{label}</legend>
        {note && <p className="hint">{note}</p>}
        <label>
          <input type="checkbox" checked={field.notSet} onChange={(e) => set(key, { notSet: e.target.checked })} /> Not set
        </label>
        <div className="field">
          <label htmlFor={id}>
            Target ({unit})
          </label>
          <input id={id} name={PATH[key]} inputMode="decimal" value={field.text} aria-invalid={invalid} onChange={(e) => set(key, { text: e.target.value, notSet: false })} />
        </div>
        {problems[key] && <p className="field-error">{problems[key]}</p>}
        {fieldDetails.map((d, i) => (
          <p className="field-error" key={i}>
            <DetailLine detail={d} labels={labels} />
          </p>
        ))}
      </fieldset>
    );
  };

  return (
    <form className="targets-editor" onSubmit={(e) => void save(e)} aria-labelledby="targets-heading" data-testid="targets-editor" noValidate>
      <h2 id="targets-heading">Your targets</h2>
      <p className="hint">Targets are compared with each design in the comparison. They are never enforced, and setting them changes nothing in the design.</p>
      {stored === undefined && failure === null && <p>Loading…</p>}
      {row("budget", "target-budget", "Budget for the frame and walls", "US dollars", "Compared with the cost of the frame and walls only, not the whole house.")}
      {row("carbon", "target-carbon", "Embodied carbon ceiling, frame and walls (A1–A3)", "t CO2e")}
      {row("u", "target-u", "Wall heat loss (area-weighted U-value)", uUnit)}
      {other.length > 0 && (
        <ul className="field-error" data-testid="targets-errors">
          {other.map((d, i) => (
            <li key={i}>
              <DetailLine detail={d} labels={labels} />
            </li>
          ))}
        </ul>
      )}
      <ErrorNotice error={failure} />
      <div className="actions">
        <button type="submit" disabled={saving || !fields}>
          {saving ? "Saving…" : "Save targets"}
        </button>
        <button type="button" onClick={onClose} disabled={saving}>
          Close
        </button>
      </div>
    </form>
  );
}
