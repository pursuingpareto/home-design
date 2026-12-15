/**
 * The checks' detailed page body (UI-006 §6.3; D134): the basis (standards, the site's derived values as
 * recorded, never the coordinates; the snow calculation; tables; dead loads; walls), the assumptions, what was not
 * checked, and one section per shared calculation with its inputs, factors, loads, checks, and ratios to four
 * decimals. Values follow the units switch, with the payload's SI value beside them.
 */

import type { ChecksPayload } from "../api/types";
import { roleLabel } from "../display/labels";
import { checkLabel } from "../estimates/ChecksTable";
import { RESULT_LABEL } from "../estimates/words";
import { formatLength, type UnitSystem } from "../units/length";
import { convert, formatQuantity, quantityOfKey, significant, type Quantity } from "../units/loads";

type Member = ChecksPayload["members"][number];
type Calculation = ChecksPayload["calculations"][number];

/** "50.00 psf [2.394 kPa]" in imperial; "2.394 kPa" in metric (the SI value as served). */
export function both(quantity: Quantity, si: number, units: UnitSystem): string {
  const metric = formatQuantity(quantity, si, "metric", 4);
  return units === "metric" ? metric : `${formatQuantity(quantity, si, "imperial", 4)} [${metric}]`;
}

function keyValue(key: string, value: number, units: UnitSystem): string {
  const q = quantityOfKey(key);
  const name = key.replace(/_(MPa|kPa|kpa|kNm|kN_m|kN|m)$/, "");
  if (q) return `${name} = ${both(q.quantity, q.si(value), units)}`;
  if (/_m$/.test(key)) return `${name} = ${formatLength(value, units)} [${significant(value, 4)} m]`;
  return `${key} = ${significant(value, 4)}`;
}

const memberName = (m: Pick<Member, "role" | "generation_key">) => `${roleLabel(m.role)} ${m.generation_key}`;

function DesignValues({ row }: { row: Record<string, unknown> | undefined }) {
  if (!row) return <p>Design value row not found.</p>;
  const values = Object.entries(row).filter(([, v]) => v !== null && typeof v === "object" && "psi" in (v as object)) as [string, { psi: number; cite: string | null }][];
  const mpa = (row.MPa ?? {}) as Record<string, number>;
  const label = ["species", "grade", "size_class"].map((k) => row[k]).filter((v) => typeof v === "string").join(", ");
  return (
    <div>
      <p>Design values{label && `: ${label}`}</p>
      <ul className="design-values">
        {values.map(([name, v]) => (
          <li key={name}>
            {name} = {v.psi.toLocaleString("en-US")} psi{mpa[name] !== undefined && ` [${significant(mpa[name]!, 4)} MPa]`}
            {v.cite && <span className="source"> ({v.cite})</span>}
          </li>
        ))}
        {row.CF !== null && typeof row.CF === "object" && (
          <li>
            Size factors CF:{" "}
            {Object.entries(row.CF as Record<string, unknown>)
              .filter(([k]) => k !== "cite")
              .map(([k, v]) => `${k} ${String(v)}`)
              .join(", ")}
            {typeof (row.CF as { cite?: unknown }).cite === "string" && <span className="source"> ({(row.CF as { cite: string }).cite})</span>}
          </li>
        )}
      </ul>
    </div>
  );
}

function CalculationSection({ index, calc, members, payload, units }: { index: number; calc: Calculation; members: Member[]; payload: ChecksPayload; units: UnitSystem }) {
  const governing = members[0]?.governing ?? null;
  return (
    <section className="calculation" data-calculation={index} aria-labelledby={`calc-${index}`}>
      <h3 id={`calc-${index}`}>
        Calculation {index + 1}: {members.length} member{members.length === 1 ? "" : "s"}
      </h3>
      <ul className="calc-members">
        {members.map((m) => (
          <li key={m.member_id} data-member-id={m.member_id}>
            {memberName(m)}: {RESULT_LABEL[m.result]}
            {m.advice && ` (${m.advice})`}
          </li>
        ))}
      </ul>
      <p>
        Span {formatLength(calc.span_m, units)}
        {calc.tributary_width_m != null && <>, tributary width {formatLength(calc.tributary_width_m, units)}</>}, b × d {formatLength(calc.b_m, units)} × {formatLength(calc.d_m, units)} [
        {significant(calc.b_m * 1000, 4)} × {significant(calc.d_m * 1000, 4)} mm], size class {calc.size_class}, grade {calc.grade}
        {calc.grade_assumed && " (assumed)"}.
      </p>
      <DesignValues row={payload.basis.design_value_rows[calc.design_value_row] as Record<string, unknown> | undefined} />
      <p>
        Adjustment factors:{" "}
        {Object.entries({ ...payload.basis.factors, ...calc.factors })
          .map(([k, v]) => `${k} ${v}`)
          .join(", ")}
      </p>
      <table className="loads">
        <caption>Loads</caption>
        <thead>
          <tr>
            <th scope="col">Type</th>
            <th scope="col">Snow case</th>
            <th scope="col">From</th>
            <th scope="col">Uniform (start–end: load)</th>
            <th scope="col">Point (position: load)</th>
          </tr>
        </thead>
        <tbody>
          {calc.loads.map((l, i) => (
            <tr key={i}>
              <td>{l.type}</td>
              <td>{l.snow_case ?? "—"}</td>
              <td>{l.parts.join(", ")}</td>
              <td>
                {(l.uniform ?? []).map(([a, b, w], j) => (
                  <div key={j}>
                    {formatLength(a!, units)}–{formatLength(b!, units)}: {both("lineLoad", w!, units)}
                  </div>
                ))}
                {l.axial_kN != null && <div>Axial {both("force", l.axial_kN, units)}</div>}
              </td>
              <td>
                {(l.points ?? []).map(([x, p], j) => (
                  <div key={j}>
                    {formatLength(x!, units)}: {both("force", p!, units)}
                  </div>
                ))}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <table className="member-checks">
        <caption>Checks</caption>
        <thead>
          <tr>
            <th scope="col">Check</th>
            <th scope="col">Combination</th>
            <th scope="col">Demand</th>
            <th scope="col">Capacity</th>
            <th scope="col">Ratio</th>
          </tr>
        </thead>
        <tbody>
          {calc.checks.map((c, i) => (
            <tr key={i} data-check={c.check}>
              <td>{checkLabel(c.check)}</td>
              <td>
                {c.combination}
                {c.snow_case && ` (${c.snow_case})`}
                {c.CD != null && `, CD ${c.CD}`}
              </td>
              <td>
                {Object.entries(c.demand).map(([k, v]) => (
                  <div key={k}>{keyValue(k, v, units)}</div>
                ))}
              </td>
              <td>
                {Object.entries(c.capacity).map(([k, v]) => (
                  <div key={k}>{keyValue(k, v, units)}</div>
                ))}
              </td>
              <td className="ratio">{c.ratio != null ? c.ratio.toFixed(4) : "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {governing && (
        <p data-testid={`governing-${index}`}>
          Governing: {checkLabel(governing.check)} ({governing.combination}
          {governing.snow_case && `, ${governing.snow_case}`}), ratio {governing.ratio != null ? governing.ratio.toFixed(4) : "—"}.
        </p>
      )}
    </section>
  );
}

export function ChecksDetails({ payload, units }: { payload: ChecksPayload; units: UnitSystem }) {
  const b = payload.basis;
  const site = b.site;
  const snow = b.snow;
  const byCalc = new Map<number, Member[]>();
  const without: Member[] = [];
  for (const m of payload.members) {
    if (m.calculation != null) byCalc.set(m.calculation, [...(byCalc.get(m.calculation) ?? []), m]);
    else without.push(m);
  }
  return (
    <>
      <section aria-labelledby="basis-heading">
        <h2 id="basis-heading">Basis</h2>
        <p>
          Standards: {b.standards.join(", ")}. Design method: {b.design} (allowable stress design). Method: {b.method}.
        </p>
        <h3>Site values used</h3>
        {site ? (
          <ul data-testid="basis-site">
            <li>
              Snow: {site.snow.status}
              {site.snow.reason && ` (${site.snow.reason})`}
              {site.snow.reported && `, reported ${site.snow.reported.value} ${site.snow.reported.unit}`}
              {site.snow.ground_snow_load_kpa != null && ` = ${both("pressure", site.snow.ground_snow_load_kpa, units)}`}; {site.snow.standard}, Risk Category {site.snow.risk_category}; source{" "}
              {site.snow.source.provider} {site.snow.source.version}
              {site.snow.source.test_values && " (test values, not real data)"}
              {site.snow.retrieved_on && `; looked up ${site.snow.retrieved_on}`}.
            </li>
            <li>
              Elevation: {site.elevation.status}
              {site.elevation.reason && ` (${site.elevation.reason})`}
              {site.elevation.reported && `, reported ${site.elevation.reported.value} ${site.elevation.reported.unit}`}; source {site.elevation.source.provider} {site.elevation.source.version}
              {site.elevation.source.test_values && " (test values, not real data)"}. Shown, not used in loads.
            </li>
          </ul>
        ) : (
          <p data-testid="basis-site">No site: members that carry the roof say Missing information.</p>
        )}
        <h3>Snow</h3>
        {snow ? (
          <ul data-testid="basis-snow">
            <li>pg = {both("pressure", snow.pg_kpa, units)}</li>
            <li>
              Ce {snow.Ce}, Ct {snow.Ct}, Cs {snow.Cs}
            </li>
            <li>pf = {both("pressure", snow.pf_kpa, units)}</li>
            <li>ps = {both("pressure", snow.ps_kpa, units)}</li>
            <li>pm = {snow.pm_kpa != null ? both("pressure", snow.pm_kpa, units) : "not required"}</li>
            <li>
              Unbalanced:{" "}
              {snow.unbalanced
                ? `hd ${formatLength(snow.unbalanced.hd_m, units)}, extent ${formatLength(snow.unbalanced.extent_m, units)}, surcharge ${both("pressure", snow.unbalanced.surcharge_kpa, units)}, W2 ${snow.unbalanced.W2}, γ ${snow.unbalanced.gamma_kn_m3} kN/m³`
                : "none"}
              ; {snow.unbalanced_note}
            </li>
            <li>Cases checked: {snow.cases.join(", ")}</li>
          </ul>
        ) : (
          <p>No snow calculation: no ground snow load.</p>
        )}
        <h3>Live loads and geometry</h3>
        <p>
          Floor live load {both("pressure", Number(b.live_loads.floor_kpa), units)}; roof live load {both("pressure", Number(b.live_loads.roof_kpa), units)}; roof pitch{" "}
          {((b.pitch_rad * 180) / Math.PI).toFixed(2)}°; eave overhang {formatLength(b.eave_overhang_m, units)}.
        </p>
        <h3>Tables</h3>
        <ul>
          {b.tables.map((t) => (
            <li key={t.table}>
              {t.table} version {t.version}: {t.source}
              {t.test_values && " (test values, not real data)"}
            </li>
          ))}
        </ul>
        <h3>Dead loads</h3>
        <table>
          <thead>
            <tr>
              <th scope="col">Material</th>
              <th scope="col">Value</th>
              <th scope="col">Source</th>
            </tr>
          </thead>
          <tbody>
            {b.dead_loads.map((d) => (
              <tr key={`${d.kind}:${d.material}`}>
                <td>{d.material}</td>
                <td>
                  {d.unit === "kPa" ? both("pressure", d.value, units) : `${d.value} kg/m³`}
                  {d.per && ` per ${d.per}`}
                </td>
                <td>
                  {d.source}
                  {d.cite && `: ${d.cite}`}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        <h3>Walls</h3>
        <table>
          <thead>
            <tr>
              <th scope="col">Wall</th>
              <th scope="col">Length × height</th>
              <th scope="col">Layers</th>
              <th scope="col">Framing</th>
            </tr>
          </thead>
          <tbody>
            {b.walls.map((w) => (
              <tr key={w.generation_key}>
                <td>
                  <code>{w.generation_key}</code>
                </td>
                <td>
                  {formatLength(w.length_m, units)} × {formatLength(w.height_m, units)}
                </td>
                <td>{w.layers.map((l) => `${l.material} ${formatLength(l.thickness_m, units)}`).join(", ")}</td>
                <td>{w.framing.map((f) => `${f.material} ${significant(f.volume_m3, 4)} m³`).join(", ")}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
      <section aria-labelledby="assumptions-heading">
        <h2 id="assumptions-heading">Assumptions</h2>
        <ul data-testid="checks-assumptions">
          {payload.assumptions.map((a, i) => (
            <li key={`${a.code}:${i}`}>{a.message}</li>
          ))}
        </ul>
      </section>
      <section aria-labelledby="not-checked-heading">
        <h2 id="not-checked-heading">Not checked</h2>
        <dl data-testid="checks-not-checked">
          {payload.not_checked.map((t) => (
            <div key={t.topic}>
              <dt>{t.summary}</dt>
              <dd>{t.detail}</dd>
            </div>
          ))}
        </dl>
      </section>
      <section aria-labelledby="members-heading">
        <h2 id="members-heading">Members</h2>
        <p>
          Each section is one calculation shared by the members it lists. Forces in {convert("force", 0, units).unit}, loads in {convert("lineLoad", 0, units).unit}, stresses in{" "}
          {convert("stress", 0, units).unit}
          {units === "imperial" && ", with the SI values served in brackets"}.
        </p>
        {payload.calculations.map((calc, i) => (
          <CalculationSection key={i} index={i} calc={calc} members={byCalc.get(i) ?? []} payload={payload} units={units} />
        ))}
        <section aria-labelledby="without-heading" className="calculation">
          <h3 id="without-heading">Members without a calculation</h3>
          <table data-testid="members-without">
            <thead>
              <tr>
                <th scope="col">Member</th>
                <th scope="col">Result</th>
                <th scope="col">Why</th>
                <th scope="col">Inputs</th>
              </tr>
            </thead>
            <tbody>
              {without.map((m) => (
                <tr key={m.member_id} data-member-id={m.member_id}>
                  <td>{memberName(m)}</td>
                  <td>{RESULT_LABEL[m.result]}</td>
                  <td>{m.reason ?? (m.missing ?? []).join("; ")}</td>
                  <td>
                    {Object.entries(m.inputs ?? {})
                      .map(([k, v]) => keyValue(k, v, units))
                      .join("; ")}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      </section>
    </>
  );
}
