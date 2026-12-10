/** Read-only workspace panels: revision bar, preliminary banner, views, schedule, estimate, history (UI-001 §4). */

import { useEffect, useRef } from "react";

import type { EstimateEnvelope, EstimatePayload, Envelope, MeshEnvelope, PlanEnvelope, RevisionSummary, ScheduleEnvelope } from "../api/types";
import { ARTIFACT_TYPES } from "../api/types";
import { ARTIFACT_LABEL, junctionLabel, roleLabel, typeLabel } from "../display/labels";
import { css, ROLE_COLOR } from "../display/palette";
import { formatLength, type UnitSystem } from "../units/length";
import { approxPerFoot, approxPerSquareFoot, formatCents } from "../units/money";
import { href } from "../app/routing";
import { NO_HIGHLIGHT, type Highlight, type Pick } from "../views/highlight";
import { Mesh3dView } from "../views/Mesh3dView";
import { pairViews, type ViewState } from "../views/pairing";
import { Plan2dView } from "../views/Plan2dView";
import type { WallDetails } from "../views/walls";
import { lineLabel, lineQuantity, type ConnectionCatalog } from "./lineItems";
import { statusOf, type RevisionData } from "./useRevisionData";

/** A pick from a view or the schedule. `toggle` clears the selection when it is picked again (UI-003 §6). */
export type OnSelect = (pick: Pick | null, toggle?: boolean) => void;

export const shortId = (id: string) => id.slice(0, 8);

export function RevisionBar({ data }: { data: RevisionData }) {
  const summary = data.revisions.find((r) => r.revision_id === data.revisionId);
  return (
    <section className="revision-bar" aria-label="Revision">
      <span data-testid="revision-label">
        Revision {summary?.sequence ?? "…"} · <code>{data.revisionId ? shortId(data.revisionId) : "…"}</code>
      </span>
      <span className={data.isHead ? "badge head" : "badge historical"} data-testid="revision-kind">
        {data.isHead ? "Head" : "Historical (not the current head)"}
      </span>
      <ul className="chips" aria-label="Artifact status">
        {ARTIFACT_TYPES.map((type) => {
          const status = statusOf(data, type);
          return (
            <li key={type} className={`chip status-${status.toLowerCase()}`} data-testid={`status-${type}`}>
              {ARTIFACT_LABEL[type]}: {status}
            </li>
          );
        })}
      </ul>
    </section>
  );
}

/** The envelope's PRELIMINARY_UNVERIFIED warning, never hard-coded text (AC-08). */
export function PreliminaryBanner({ envelopes }: { envelopes: (Envelope | { warnings: Envelope["warnings"] } | null)[] }) {
  const warning = envelopes.flatMap((e) => e?.warnings ?? []).find((w) => w.code === "PRELIMINARY_UNVERIFIED");
  return (
    <div className="preliminary" role="note" data-testid="preliminary-banner">
      <strong>Preliminary</strong> {warning ? warning.message : "Loading suitability…"}
    </div>
  );
}

function stateText(state: ViewState): string {
  switch (state) {
    case "LOADING":
      return "Updating…";
    case "FAILED":
      return "Could not be generated.";
    case "MISSING":
      return "Not available.";
    default:
      return `Not current (${state}).`;
  }
}

/** The display switches for both views (D062, D066): display only, remembered per browser. */
export interface ViewSwitches {
  connections: boolean;
  wallLayers: boolean;
  wallFraming: boolean;
}

function Switches({ show, onChange }: { show: ViewSwitches; onChange: (patch: Partial<ViewSwitches>) => void }) {
  return (
    <div className="view-options">
      <label>
        <input type="checkbox" role="switch" checked={show.connections} onChange={(e) => onChange({ connections: e.target.checked })} /> Connections
      </label>
      <label>
        <input type="checkbox" role="switch" checked={show.wallLayers} onChange={(e) => onChange({ wallLayers: e.target.checked })} /> Wall layers
      </label>
      <label>
        <input type="checkbox" role="switch" checked={show.wallFraming} onChange={(e) => onChange({ wallFraming: e.target.checked })} /> Wall framing
      </label>
      <span className="hint">
        Markers are symbols of fixed size; they show no joint size or capacity. Wall layers are drawn opaque. Turn them off to see the framing; turn both off to see the timber
        frame.
      </span>
    </div>
  );
}

/**
 * A proposal's result in the views (UI-005 §8; D117): "After" is the candidate's views, "Before" the
 * proposal's base revision's stored views. The rest of the page stays on the head.
 */
export interface CandidateViews {
  /** "review": an open proposal under review; "result": a closed proposal's Show result. */
  kind: "review" | "result";
  showing: "after" | "before";
  onShowing: (showing: "after" | "before") => void;
  after: { plan: PlanEnvelope; mesh: MeshEnvelope } | null;
  before: { plan: PlanEnvelope | null; mesh: MeshEnvelope | null };
  error: unknown;
  onRetry: () => void;
}

function CandidateBanner({ candidate }: { candidate: CandidateViews }) {
  const text =
    candidate.kind === "review"
      ? "Showing the proposal's result. Nothing is saved until you approve."
      : "Showing this proposal's result, made on its base revision. Nothing is saved.";
  return (
    <div className="candidate-banner" role="note" data-testid="candidate-banner">
      <p>
        {text} Only these views show it; the schedules, the estimate, the history, and the editors show the head.
      </p>
      <div role="group" aria-label="Before or after the proposal">
        {(["before", "after"] as const).map((s) => (
          <button key={s} type="button" aria-pressed={candidate.showing === s} onClick={() => candidate.onShowing(s)}>
            {s === "before" ? "Before" : "After"}
          </button>
        ))}
      </div>
    </div>
  );
}

export function ViewsPanel({
  data,
  units,
  highlight,
  show,
  onShow,
  details,
  onSelect,
  candidate,
}: {
  data: RevisionData;
  units: UnitSystem;
  highlight: Highlight;
  show: ViewSwitches;
  onShow: (patch: Partial<ViewSwitches>) => void;
  /** Joins from the same revision's assembly schedule (D086). */
  details: WallDetails;
  onSelect: OnSelect;
  /** A proposal's result instead of the head's views; picking is off while it is shown (§8.3). */
  candidate?: CandidateViews | null;
}) {
  const shown = !candidate ? { plan: data.plan, mesh: data.mesh } : candidate.showing === "after" ? candidate.after : candidate.before;
  const pairing = pairViews(shown?.plan, shown?.mesh);
  const toggle = (pick: Pick | null) => (candidate ? undefined : onSelect(pick));
  const marks = candidate ? NO_HIGHLIGHT : highlight;
  const banner = candidate ? <CandidateBanner candidate={candidate} /> : null;
  if (candidate && candidate.error && (candidate.showing === "after" || !candidate.before.plan)) {
    return (
      <section className="views" aria-label="Plan and 3D views" data-testid="views-unpaired" data-candidate={candidate.showing}>
        {banner}
        <div className="view-placeholder" data-testid="candidate-error">
          <p>
            The proposal's views could not be loaded.{" "}
            <button type="button" onClick={candidate.onRetry}>
              Retry
            </button>
          </p>
        </div>
      </section>
    );
  }
  if (pairing.kind === "unpaired") {
    return (
      <section className="views" aria-label="Plan and 3D views" data-testid="views-unpaired" data-candidate={candidate?.showing}>
        {banner}
        <Switches show={show} onChange={onShow} />
        <div className="view-placeholder" data-testid="plan-state">
          2D plan: {pairing.mismatch ? "Waiting for matching revisions…" : stateText(pairing.plan)}
        </div>
        <div className="view-placeholder" data-testid="mesh-state">
          3D model: {pairing.mismatch ? "Waiting for matching revisions…" : stateText(pairing.mesh)}
        </div>
      </section>
    );
  }
  return (
    <section className="views" aria-label="Plan and 3D views" data-testid="views-paired" data-source-revision-id={pairing.revisionId} data-candidate={candidate?.showing}>
      {banner}
      <Switches show={show} onChange={onShow} />
      <Plan2dView
        plan={pairing.plan}
        units={units}
        highlight={marks}
        showConnections={show.connections}
        showWallLayers={show.wallLayers}
        showWallFraming={show.wallFraming}
        details={details}
        onSelect={toggle}
      />
      <Mesh3dView
        mesh={pairing.mesh}
        units={units}
        highlight={marks}
        showConnections={show.connections}
        showWallLayers={show.wallLayers}
        showWallFraming={show.wallFraming}
        details={details}
        onSelect={toggle}
      />
      <p className="source">
        Both views: revision <code>{shortId(pairing.revisionId)}</code>
        {candidate?.showing === "after" ? " (the proposal's result; not saved)" : pairing.head ? " (head)" : " (historical)"}
      </p>
    </section>
  );
}

function RoleCell({ role }: { role: string }) {
  const color = (ROLE_COLOR as Record<string, number>)[role];
  return (
    <span className="role" title={role} data-role={role}>
      {color !== undefined && <span className="swatch" style={{ background: css(color) }} aria-hidden="true" />}
      {roleLabel(role)}
    </span>
  );
}

export function SchedulePanel({ schedule, units, highlight, onSelect }: { schedule: ScheduleEnvelope | null; units: UnitSystem; highlight: Highlight; onSelect: OnSelect }) {
  const payload = schedule?.status === "CURRENT" ? schedule.payload : null;
  const keyOf = new Map(payload?.members.map((m) => [m.member_id, m.generation_key]) ?? []);
  const list = useRef<HTMLDivElement>(null);
  const firstSelected = payload?.connections.find((c) => highlight.connections.has(c.connection_id))?.connection_id ?? null;
  // Scroll the connection list (not the page) to the first selected row (UI-003 §6).
  useEffect(() => {
    const container = list.current;
    const row = firstSelected ? container?.querySelector<HTMLElement>(`tr[data-connection-id="${firstSelected}"]`) : null;
    if (!container || !row) return;
    const header = container.querySelector("thead")?.getBoundingClientRect().height ?? 0;
    container.scrollTop += row.getBoundingClientRect().top - container.getBoundingClientRect().top - header;
  }, [firstSelected]);
  const memberLink = (id: string | undefined) =>
    id ? (
      <button type="button" className="link" data-member-id={id} onClick={(e) => (e.stopPropagation(), onSelect({ kind: "member", id }, false))}>
        {keyOf.get(id) ?? id}
      </button>
    ) : (
      "—"
    );
  return (
    <section className="schedule" aria-labelledby="schedule-heading">
      <h2 id="schedule-heading">Timber schedule</h2>
      {!payload ? (
        <p>{schedule ? `Not available (${schedule.status}).` : "Updating…"}</p>
      ) : (
        <>
          <p className="source">
            Revision <code>{shortId(schedule!.source_revision_id)}</code>. Lengths in {units === "imperial" ? "feet-inches" : "meters"} (stored in {payload.units.length}).
          </p>
          <table data-testid="schedule-aggregates">
            <caption>Totals by role and section</caption>
            <thead>
              <tr>
                <th scope="col">Role</th>
                <th scope="col">Section</th>
                <th scope="col">Count</th>
                <th scope="col">Total length</th>
              </tr>
            </thead>
            <tbody>
              {payload.aggregates.map((a) => (
                <tr key={`${a.role}/${a.nominal_section}`}>
                  <td>
                    <RoleCell role={a.role} />
                  </td>
                  <td>{a.nominal_section}</td>
                  <td>{a.count}</td>
                  <td>{formatLength(a.total_length_m, units)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <ul className="assumptions">
            {payload.assumptions.map((a) => (
              <li key={a.code}>{a.message}</li>
            ))}
          </ul>
          <div className="scroll">
            <table data-testid="schedule-members">
              <caption>Members ({payload.members.length})</caption>
              <thead>
                <tr>
                  <th scope="col">Generation key</th>
                  <th scope="col">Role</th>
                  <th scope="col">Section</th>
                  <th scope="col">Species</th>
                  <th scope="col">Length</th>
                  <th scope="col">Qty</th>
                </tr>
              </thead>
              <tbody>
                {payload.members.map((m) => {
                  const selected = m.member_id === highlight.member;
                  const related = highlight.related.has(m.member_id);
                  return (
                    <tr
                      key={m.member_id}
                      data-member-id={m.member_id}
                      aria-selected={selected}
                      className={selected ? "selected" : related ? "related" : undefined}
                      onClick={() => onSelect({ kind: "member", id: m.member_id })}
                    >
                      <td>
                        <button type="button" className="link" onClick={(e) => (e.stopPropagation(), onSelect({ kind: "member", id: m.member_id }, false))}>
                          {m.generation_key}
                        </button>
                      </td>
                      <td>
                        <RoleCell role={m.role} />
                      </td>
                      <td>{m.nominal_section}</td>
                      <td>{m.species ?? "—"}</td>
                      <td>{formatLength(m.length_m, units)}</td>
                      <td>{m.quantity}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <table data-testid="schedule-connection-aggregates">
            <caption>Connections by junction and type</caption>
            <thead>
              <tr>
                <th scope="col">Junction</th>
                <th scope="col">Type</th>
                <th scope="col">Count</th>
              </tr>
            </thead>
            <tbody>
              {payload.connection_aggregates.map((a) => (
                <tr key={`${a.junction_class}/${a.connection_type}`} data-junction-class={a.junction_class} data-connection-type={a.connection_type}>
                  <td>{junctionLabel(a.junction_class)}</td>
                  <td>{typeLabel(a.connection_type)}</td>
                  <td>{a.count}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <table data-testid="schedule-connection-types">
            <caption>Connection types in use</caption>
            <thead>
              <tr>
                <th scope="col">Type</th>
                <th scope="col">Family</th>
                <th scope="col">Description</th>
              </tr>
            </thead>
            <tbody>
              {payload.connection_catalog.types.map((t) => (
                <tr key={t.connection_type} data-connection-type={t.connection_type}>
                  <td>{typeLabel(t.connection_type)}</td>
                  <td>{t.family}</td>
                  <td>{t.description}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <div className="scroll" ref={list}>
            <table data-testid="schedule-connections">
              <caption>Connections ({payload.connections.length})</caption>
              <thead>
                <tr>
                  <th scope="col">Junction</th>
                  <th scope="col">Type</th>
                  <th scope="col">Receiving member</th>
                  <th scope="col">Entering member</th>
                </tr>
              </thead>
              <tbody>
                {payload.connections.map((c) => {
                  const selected = highlight.connections.has(c.connection_id);
                  return (
                    <tr
                      key={c.connection_id}
                      data-connection-id={c.connection_id}
                      aria-selected={selected}
                      className={selected ? "selected" : undefined}
                      title={c.generation_key}
                      onClick={() => onSelect({ kind: "connections", ids: [c.connection_id] })}
                    >
                      <td>{junctionLabel(c.junction_class)}</td>
                      <td>{typeLabel(c.connection_type)}</td>
                      <td>{memberLink(c.member_ids[0])}</td>
                      <td>{memberLink(c.member_ids[1])}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </>
      )}
    </section>
  );
}

type EstimatePart = EstimatePayload["line_items"][number]["material"];
type EstimateCategory = EstimatePayload["categories"][number];

const CATEGORY_LABEL: Record<EstimateCategory["category"], string> = {
  materials: "Materials",
  labor: "Labor",
  subcontractors: "Subcontractors",
  site_work: "Site work",
  permits: "Permits and fees",
  contingency: "Contingency",
};

/** "$1.00–$2.00", or "$1.00" for a range of zero width (D136). */
export function formatRange(low: number, high: number): string {
  return low === high ? formatCents(low) : `${formatCents(low)}–${formatCents(high)}`;
}

function percent(bp: number): string {
  return `${(bp / 100).toLocaleString("en-US", { maximumFractionDigits: 2 })}%`;
}

/** A line's unit price range, per piece, per m², or per m, with the imperial equivalent (ART-002 §9, ART-003 §10). */
function UnitRange({ part, kind, units }: { part: EstimatePart; kind: string; units: UnitSystem }) {
  const low = part.unit_low_minor!;
  const high = part.unit_high_minor!;
  const per = kind === "connection" ? " each" : kind === "assembly" ? "/m²" : "/m";
  const approx = (v: number) => (kind === "assembly" ? approxPerSquareFoot(v) : approxPerFoot(v));
  return (
    <span className="unit-price">
      {low === high ? `${formatCents(low)}${per}` : `${formatCents(low)}–${formatCents(high)}${per}`}
      {units === "imperial" && kind !== "connection" && <span className="approx"> {low === high ? approx(low) : `${approx(low)}–${approx(high).replace(/^≈ /, "")}`}</span>}
    </span>
  );
}

/** A material or labor cell (EST-002 §7, §14): its range, "included", "excluded", or "Missing information"; "your price" where overridden. */
function PartCell({ part, kind, units }: { part: EstimatePart; kind: string; units: UnitSystem }) {
  if (part.status === "missing") return <td className="missing">Missing information</td>;
  if (part.status === "included") return <td>included</td>;
  if (part.status === "excluded") return <td title={part.reason ?? undefined}>excluded</td>;
  return (
    <td title={[part.source, part.as_of, part.region].filter(Boolean).join(" · ")}>
      {formatRange(part.low_minor!, part.high_minor!)} <UnitRange part={part} kind={kind} units={units} />
      {part.from === "override" && <span className="badge"> your price</span>}
    </td>
  );
}

function CategoryValue({ category }: { category: EstimateCategory }) {
  const rate = category.low_bp !== null && category.high_bp !== null ? ` (${category.low_bp === category.high_bp ? percent(category.low_bp) : `${percent(category.low_bp)}–${percent(category.high_bp!)}`})` : "";
  if (category.status === "priced") return <>{formatRange(category.low_minor!, category.high_minor!)}{rate}</>;
  if (category.status === "excluded") return <>Excluded: {category.reason}</>;
  return <>Missing information{rate}</>;
}

export function EstimatePanel({
  estimate,
  catalog,
  units,
  onEditPrices,
}: {
  estimate: EstimateEnvelope | null;
  /** The same revision's schedule catalog, for connection descriptions (ART-002 §6.3, §9). */
  catalog: ConnectionCatalog | null;
  units: UnitSystem;
  onEditPrices: (() => void) | null;
}) {
  const payload = estimate?.payload ?? null;
  const notices = estimate?.warnings.filter((w) => w.code !== "PRELIMINARY_UNVERIFIED") ?? [];
  return (
    <section className="estimate" aria-labelledby="estimate-heading" data-testid="estimate">
      <h2 id="estimate-heading">Preliminary estimate</h2>
      {payload && (
        <p className="scope" data-testid="estimate-scope">
          <strong>{payload.scope.label}.</strong> Not included: {payload.scope.not_included.join(", ")}.
        </p>
      )}
      {!estimate ? (
        <p>Updating…</p>
      ) : estimate.status === "UNAVAILABLE" ? (
        <p data-testid="estimate-unavailable">
          <strong>Costs not configured.</strong> Missing information: no line has a price from the price table or a price of your own, so no total is shown.
        </p>
      ) : estimate.status !== "CURRENT" || !payload ? (
        <p>Not available ({estimate.status}).</p>
      ) : (
        <>
          <p data-testid="estimate-coverage">
            Coverage: <strong>{payload.coverage}</strong> · Prices: {payload.price_table.source}, {payload.price_table.region}, as of {payload.price_table.as_of} (
            {payload.price_table.table} version {payload.price_table.version})
            {payload.price_book && (
              <>
                {" "}
                · Your prices: {payload.price_book.source}, {payload.price_book.geography}, as of {payload.price_book.as_of} (version {payload.price_book.price_book_version})
              </>
            )}
          </p>
          <table>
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
          <table data-testid="estimate-categories">
            <thead>
              <tr>
                <th scope="col">Category</th>
                <th scope="col">Range</th>
              </tr>
            </thead>
            <tbody>
              {payload.categories.map((c) => (
                <tr key={c.category} data-category={c.category} title={c.description ?? undefined}>
                  <td>{CATEGORY_LABEL[c.category]}</td>
                  <td>
                    <CategoryValue category={c} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <div data-testid="estimate-total">
            {payload.totals !== null ? (
              <p>
                Total: {formatRange(payload.totals.low_minor, payload.totals.high_minor)} {payload.currency}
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
          </div>
        </>
      )}
      {notices.length > 0 && (
        <ul className="warnings">
          {notices.map((w) => (
            <li key={w.code}>{w.message}</li>
          ))}
        </ul>
      )}
      {onEditPrices && (
        <button type="button" onClick={onEditPrices}>
          Set unit prices
        </button>
      )}
    </section>
  );
}

/** "2. AI proposal: “Make it 40 feet wide” · 1a2b3c4d" (vs-03.md item 11; UI-005 §10), on one line. */
function ProposalMark({ revision, text, isHead }: { revision: RevisionSummary; text: string | undefined; isHead: boolean }) {
  return (
    <span className="proposal-mark" title={text}>
      {revision.sequence}. AI proposal{text !== undefined && <>: “{text}”</>} · <code>{shortId(revision.revision_id)}</code> {isHead && <em>(head)</em>}
    </span>
  );
}

export function HistoryPanel({
  revisions,
  shownRevisionId,
  headRevisionId,
  onOpen,
  onUndo,
  busy,
  projectId,
  proposalText,
}: {
  revisions: RevisionSummary[];
  shownRevisionId: string | null;
  headRevisionId: string | null;
  onOpen: (revisionId: string | null) => void;
  onUndo: (revisionId: string) => void;
  busy: boolean;
  /** For the Proposal links of revisions made from proposals (UI-005 §10). */
  projectId?: string;
  proposalText?: (proposalId: string) => string | undefined;
}) {
  return (
    <section className="history" aria-labelledby="history-heading">
      <h2 id="history-heading">History</h2>
      <ol data-testid="history">
        {revisions.map((r) => {
          const isHead = r.revision_id === headRevisionId;
          return (
            <li key={r.revision_id} aria-current={r.revision_id === shownRevisionId ? "true" : undefined} data-proposal-id={r.proposal_id ?? undefined}>
              {r.proposal_id ? (
                <ProposalMark revision={r} text={proposalText?.(r.proposal_id)} isHead={isHead} />
              ) : (
                <span>
                  {r.sequence}. {r.command_type ?? "Created"} · <code>{shortId(r.revision_id)}</code> {isHead && <em>(head)</em>}
                </span>
              )}
              {r.proposal_id && projectId && <a href={href({ name: "workspace", projectId, revisionId: null, proposalId: r.proposal_id })}>Proposal</a>}
              <button type="button" onClick={() => onOpen(isHead ? null : r.revision_id)} disabled={r.revision_id === shownRevisionId}>
                View
              </button>
              {!isHead && (
                <button type="button" onClick={() => onUndo(r.revision_id)} disabled={busy}>
                  Undo to this revision
                </button>
              )}
            </li>
          );
        })}
      </ol>
    </section>
  );
}
