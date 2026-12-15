/**
 * The cost detailed page body (UI-006 §7.2; D136): the per-line table moved from `EstimatePanel` (quantity,
 * material and labor ranges, "your price", included, excluded, or Missing information, each part's source, date,
 * and region), then the categories with their sources, the contingency, the missing list, the table's and the
 * book's identities, and the assumptions.
 */

import type { EstimatePayload } from "../api/types";
import { CategoryValue, PartCell } from "../estimates/costParts";
import { CATEGORY_LABEL, provenance } from "../estimates/words";
import type { UnitSystem } from "../units/length";
import { lineLabel, lineQuantity, type ConnectionCatalog } from "../workspace/lineItems";

export function CostDetails({ payload, catalog, units }: { payload: EstimatePayload; catalog: ConnectionCatalog | null; units: UnitSystem }) {
  return (
    <>
      <p className="scope">
        <strong>{payload.scope.label}.</strong> Not included: {payload.scope.not_included.join(", ")}.
      </p>
      <p data-testid="estimate-coverage">
        Coverage: <strong>{payload.coverage}</strong>
      </p>
      <section aria-labelledby="lines-heading">
        <h2 id="lines-heading">Lines</h2>
        <table data-testid="estimate-lines">
          <thead>
            <tr>
              <th scope="col">Item</th>
              <th scope="col">Quantity</th>
              <th scope="col">Material</th>
              <th scope="col">Labor</th>
            </tr>
          </thead>
          <tbody>
            {payload.line_items.map((li) => (
              <tr key={li.key} data-key={li.key}>
                <td>{lineLabel(li, catalog)}</td>
                <td>{lineQuantity(li, units)}</td>
                <PartCell part={li.material} kind={li.kind} units={units} />
                <PartCell part={li.labor} kind={li.kind} units={units} />
              </tr>
            ))}
          </tbody>
        </table>
      </section>
      <section aria-labelledby="categories-heading">
        <h2 id="categories-heading">Categories</h2>
        <table data-testid="estimate-categories">
          <thead>
            <tr>
              <th scope="col">Category</th>
              <th scope="col">Range</th>
              <th scope="col">Source</th>
            </tr>
          </thead>
          <tbody>
            {payload.categories.map((c) => (
              <tr key={c.category} data-category={c.category}>
                <td>{CATEGORY_LABEL[c.category]}</td>
                <td>
                  <CategoryValue category={c} detail />
                  {c.from === "override" && <span className="badge"> your price</span>}
                </td>
                <td>
                  {c.description && <div>{c.description}</div>}
                  {provenance(c) && <div className="source">{provenance(c)}</div>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
      <section aria-labelledby="total-heading" data-testid="estimate-total">
        <h2 id="total-heading">Total</h2>
        {payload.totals !== null ? (
          <p>
            Frame and walls: {`$${(payload.totals.low_minor / 100).toLocaleString("en-US", { minimumFractionDigits: 2 })}`}–
            {`$${(payload.totals.high_minor / 100).toLocaleString("en-US", { minimumFractionDigits: 2 })}`} {payload.currency}
          </p>
        ) : (
          <>
            <p>Partial: no total until every line and category is priced or excluded. Missing:</p>
            <ul className="missing-list">
              {payload.missing.map((m) => (
                <li key={`${m.category}:${m.key ?? ""}:${m.part ?? ""}`}>{m.text}</li>
              ))}
            </ul>
          </>
        )}
      </section>
      <section aria-labelledby="sources-heading">
        <h2 id="sources-heading">Prices used</h2>
        <ul>
          <li data-testid="price-table">
            Price table {payload.price_table.table} version {payload.price_table.version}: {payload.price_table.source}, {payload.price_table.region}, as of {payload.price_table.as_of}
            {payload.price_table.test_values && " (test values, not real data)"}.
          </li>
          {payload.price_book && (
            <li data-testid="price-book">
              Your prices: {payload.price_book.source}, {payload.price_book.geography}, as of {payload.price_book.as_of} (book <code>{payload.price_book.price_book_id.slice(0, 8)}</code> version{" "}
              {payload.price_book.price_book_version}, format {payload.price_book.format}).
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
