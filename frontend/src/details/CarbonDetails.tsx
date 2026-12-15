/**
 * The carbon detailed page body (UI-006 §8.2; D137): per line, the quantity, the material, the mass where a part is
 * per kg, and the fossil and stored parts with their factors, amounts, "your factor", sources, dates, and regions;
 * then the material and connection summaries, the subtotals, the boundary, what is not computed, the missing list,
 * and the assumptions. Stored carbon is never subtracted; no net figure exists.
 */

import type { CarbonPayload } from "../api/types";
import { pieceKindLabel, roleLabel, typeLabel } from "../display/labels";
import { provenance } from "../estimates/words";
import { carbonRangeDetail, factorText } from "../units/carbon";
import { significant } from "../units/loads";

type Line = CarbonPayload["line_items"][number];
type Part = Line["fossil"];

function lineName(line: Line): string {
  switch (line.kind) {
    case "timber":
      return `${roleLabel(line.role)} ${line.nominal_section} (${line.material_name})`;
    case "assembly":
      return `${line.material_name} (${line.assembly_label}, ${line.layer})`;
    case "wallframing":
      return `${pieceKindLabel(line.piece_kind)} ${line.nominal_section} (${line.material_name})`;
    case "connection":
      return typeLabel(line.connection_type);
  }
}

function PartCell({ part }: { part: Part }) {
  if (part.status === "missing" || part.low_kg === null || part.high_kg === null) return <td className="missing">Missing information</td>;
  const where = provenance(part);
  return (
    <td>
      {carbonRangeDetail(part.low_kg, part.high_kg)}
      {part.low_g !== null && part.high_g !== null && part.unit && (
        <div className="source">
          {factorText(part.low_g, part.high_g, part.unit)}
          {part.unit === "kg" && part.density_kg_m3 !== null && ` at ${part.density_kg_m3} kg/m³`}
        </div>
      )}
      {part.from === "override" && <span className="badge"> your factor</span>}
      {where && <div className="source">{where}</div>}
    </td>
  );
}

const group = (g: { status: string; low_kg: number | null; high_kg: number | null }) =>
  g.status === "complete" && g.low_kg !== null && g.high_kg !== null ? carbonRangeDetail(g.low_kg, g.high_kg) : "Missing information";

export function CarbonDetails({ payload }: { payload: CarbonPayload }) {
  return (
    <>
      <p className="scope">
        <strong>{payload.scope.label}.</strong> Not included: {payload.scope.not_included.join(", ")}.
      </p>
      <p>
        Boundary: {payload.boundary.label}. Stages not included: {payload.boundary.not_included.join(", ")}.
      </p>
      <div className="carbon-figures">
        <p data-testid="carbon-total">
          {payload.totals ? <>Embodied carbon: {carbonRangeDetail(payload.totals.low_kg, payload.totals.high_kg)} (materials' manufacture)</> : <>Partial: no total until every material has a carbon factor.</>}
        </p>
        <p data-testid="carbon-stored">
          {payload.stored.total && payload.stored.coverage === "complete" ? (
            <>Carbon stored in straw and timber: {carbonRangeDetail(payload.stored.total.low_kg, payload.stored.total.high_kg)} (not subtracted)</>
          ) : (
            <>Stored carbon: partial</>
          )}
        </p>
      </div>
      <section aria-labelledby="carbon-lines-heading">
        <h2 id="carbon-lines-heading">Lines</h2>
        <table data-testid="carbon-lines">
          <thead>
            <tr>
              <th scope="col">Item</th>
              <th scope="col">Quantity</th>
              <th scope="col">Mass</th>
              <th scope="col">Fossil</th>
              <th scope="col">Stored</th>
            </tr>
          </thead>
          <tbody>
            {payload.line_items.map((line) => {
              const mass = line.fossil.mass_kg ?? line.stored.mass_kg;
              return (
                <tr key={line.key} data-key={line.key}>
                  <td>{lineName(line)}</td>
                  <td>{line.quantity_unit === "each" ? `${line.quantity_value} each` : `${significant(line.quantity_value, 4)} m³`}</td>
                  <td>{mass !== null ? `${Math.round(mass).toLocaleString("en-US")} kg` : "—"}</td>
                  <PartCell part={line.fossil} />
                  <PartCell part={line.stored} />
                </tr>
              );
            })}
          </tbody>
        </table>
      </section>
      <section aria-labelledby="carbon-materials-heading">
        <h2 id="carbon-materials-heading">Materials</h2>
        <table data-testid="carbon-materials">
          <thead>
            <tr>
              <th scope="col">Material</th>
              <th scope="col">Volume</th>
              <th scope="col">Fossil</th>
              <th scope="col">Stored</th>
            </tr>
          </thead>
          <tbody>
            {payload.materials.map((m) => (
              <tr key={m.material_name} data-material={m.material_name}>
                <td>{m.material_name}</td>
                <td>{significant(m.volume_m3, 4)} m³</td>
                <PartCell part={m.fossil} />
                <PartCell part={m.stored} />
              </tr>
            ))}
          </tbody>
        </table>
        <h3>Connections</h3>
        <table data-testid="carbon-connections">
          <thead>
            <tr>
              <th scope="col">Type</th>
              <th scope="col">Count</th>
              <th scope="col">Fossil</th>
              <th scope="col">Stored</th>
            </tr>
          </thead>
          <tbody>
            {payload.connections.map((c) => (
              <tr key={c.connection_type}>
                <td>{typeLabel(c.connection_type)}</td>
                <td>{c.count}</td>
                <PartCell part={c.fossil} />
                <PartCell part={c.stored} />
              </tr>
            ))}
          </tbody>
        </table>
        <h3>Subtotals</h3>
        <table data-testid="carbon-subtotals">
          <thead>
            <tr>
              <th scope="col">Group</th>
              <th scope="col">Fossil</th>
              <th scope="col">Stored</th>
            </tr>
          </thead>
          <tbody>
            {payload.subtotals.map((s) => (
              <tr key={s.group}>
                <td>{s.group}</td>
                <td>{group(s.fossil)}</td>
                <td>{group(s.stored)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
      <section aria-labelledby="carbon-other-heading">
        <h2 id="carbon-other-heading">Not computed, missing, and assumptions</h2>
        {payload.not_computed.length > 0 && (
          <ul>
            {payload.not_computed.map((n) => (
              <li key={n}>Not computed: {n}</li>
            ))}
          </ul>
        )}
        {payload.missing.length > 0 && (
          <ul className="missing-list">
            {payload.missing.map((m) => (
              <li key={`${m.key}:${m.part}`}>{m.text}</li>
            ))}
          </ul>
        )}
        <ul>
          <li data-testid="carbon-table">
            Carbon table {payload.carbon_table.table} version {payload.carbon_table.version}: {payload.carbon_table.source}, {payload.carbon_table.region}, as of {payload.carbon_table.as_of}
            {payload.carbon_table.test_values && " (test values, not real data)"}.
          </li>
          {payload.carbon_book && (
            <li data-testid="carbon-book">
              Your carbon factors: {payload.carbon_book.source}, as of {payload.carbon_book.as_of} (book <code>{payload.carbon_book.carbon_book_id.slice(0, 8)}</code> version{" "}
              {payload.carbon_book.carbon_book_version}).
            </li>
          )}
        </ul>
        <h3>Assumptions</h3>
        <ul>
          {payload.assumptions.map((a, i) => (
            <li key={`${a.code}:${i}`}>{a.message}</li>
          ))}
        </ul>
      </section>
    </>
  );
}
