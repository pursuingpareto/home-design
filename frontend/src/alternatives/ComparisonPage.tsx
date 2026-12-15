/**
 * The comparison (UI-007 §4, §7; D139, D177, D179) at `#/projects/<id>/compare`: the current design and up to three
 * open alternatives side by side, rows down and columns across in D139's order. Read each time the page opens and after
 * a change made on it, never in the workspace and never stored. Every figure is the server's, formatted with UI-006's
 * functions: no difference, no score, no "lowest" of the browser's own, and unknown is never shown as 0 (D075).
 */

import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";

import { ApiError } from "../api/client";
import type { Comparison, ComparisonColumn, ProjectResponse, RevisionSummary, Snapshot } from "../api/types";
import { useApp } from "../app/context";
import { ErrorNotice } from "../app/ErrorNotice";
import { href, navigate } from "../app/routing";
import { typeLabel } from "../display/labels";
import { formatDollarRange, formatDollars, RESULT_LABEL, RESULT_ORDER } from "../estimates/words";
import { carbonRangeSummary } from "../units/carbon";
import { formatArea, formatVolume, type UnitSystem } from "../units/length";
import { formatThermal, uValue } from "../units/thermal";
import { TargetsEditor } from "./TargetsEditor";
import { ChooseDialog, useChoose } from "./useChoose";
import { changesText, lowestText, originText, STANDING_TEXT, TARGETS_SAVED_TEXT } from "./words";

export type ComparisonState = "loading" | "current" | "updating" | "error";

/** "14:32": when the figures were read (§4, §7.6). */
export const readTime = (date: Date) => date.toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" });

const ROWS: readonly { row: string; name: string }[] = [
  { row: "cost", name: "Cost, frame and walls" },
  { row: "carbon", name: "Embodied carbon (materials' manufacture)" },
  { row: "stored", name: "Carbon stored in straw and timber" },
  { row: "structure", name: "Structure" },
  { row: "heat_loss", name: "Wall heat loss" },
  { row: "volume", name: "Frame timber volume" },
  { row: "area", name: "Net wall area" },
  { row: "connections", name: "Connections by type" },
  { row: "changes", name: "What changes" },
  { row: "targets", name: "Targets" },
  { row: "details", name: "Details" },
];

const notComplete = (status: "complete" | "partial" | "none" | "not_available", missing: readonly string[]) => (
  <>
    {status === "partial" ? "Partial: missing information" : "Not available"}
    {missing.length > 0 && <span className="hint"> ({missing.length === 1 ? "1 item missing" : `${missing.length} items missing`})</span>}
  </>
);

function Cell({ column, row, units }: { column: ComparisonColumn; row: string; units: UnitSystem }): ReactNode {
  switch (row) {
    case "cost":
      return column.cost.status === "complete" && column.cost.totals ? formatDollarRange(column.cost.totals.low_minor, column.cost.totals.high_minor) : notComplete(column.cost.status, column.cost.missing);
    case "carbon":
      return column.carbon.status === "complete" && column.carbon.totals
        ? `${carbonRangeSummary(column.carbon.totals.low_kg, column.carbon.totals.high_kg)} CO2e`
        : notComplete(column.carbon.status, column.carbon.missing);
    case "stored": {
      const stored = column.carbon.stored;
      if (stored?.total && stored.coverage === "complete") return `${carbonRangeSummary(stored.total.low_kg, stored.total.high_kg)} (not subtracted)`;
      return stored?.coverage === "partial" ? "Partial: missing information" : "Not available";
    }
    case "structure": {
      const s = column.structure;
      if (s.status !== "available") return "Not available";
      const counts: Record<string, number | null> = s as unknown as Record<string, number | null>;
      return (
        <>
          <p>{s.text}</p>
          <ul className="counts">
            {RESULT_ORDER.map((r) => (
              <li key={r}>
                {RESULT_LABEL[r]}: {counts[r] ?? "—"}
              </li>
            ))}
          </ul>
        </>
      );
    }
    case "heat_loss": {
      const h = column.heat_loss;
      if (h.status === "known" && h.u_value_w_m2_k !== null) return formatThermal(uValue(h.u_value_w_m2_k, units));
      if (h.status === "missing_information") return `Missing information (${h.missing_values ?? 0} layer values)`;
      return "Not available";
    }
    case "volume":
      return column.quantities.frame_timber_volume_m3 !== null ? formatVolume(column.quantities.frame_timber_volume_m3, units) : "Not available";
    case "area":
      return column.quantities.net_wall_area_m2 !== null ? formatArea(column.quantities.net_wall_area_m2, units) : "Not available";
    case "connections":
      return column.quantities.connections_by_type ? (
        <ul>
          {column.quantities.connections_by_type.map((c) => (
            <li key={c.connection_type}>
              {typeLabel(c.connection_type)}: {c.count}
            </li>
          ))}
        </ul>
      ) : (
        "Not available"
      );
    case "changes": {
      const c = column.changes;
      if (!c) return null;
      if (c.is_noop) return "No change";
      const line = (name: string, counts: { added: number; removed: number; updated: number }) => `${name}: ${counts.added} added, ${counts.removed} removed, ${counts.updated} updated.`;
      return (
        <>
          <p>{changesText(c.step_count)}</p>
          <ul>
            <li>{line("Timber members", c.members)}</li>
            <li>{line("Connections", c.connections)}</li>
            <li>{line("Walls", c.walls)}</li>
            <li>{line("Wall framing", c.wall_framing)}</li>
          </ul>
        </>
      );
    }
    case "targets": {
      const t = column.targets;
      const lines = [
        t.budget ? `Budget: ${STANDING_TEXT[t.budget.status]}` : null,
        t.carbon ? `Carbon: ${STANDING_TEXT[t.carbon.status]}` : null,
        t.wall_heat_loss ? `Wall heat loss: ${STANDING_TEXT[t.wall_heat_loss.status]}` : null,
      ].filter((l): l is string => l !== null);
      return lines.length > 0 ? (
        <ul>
          {lines.map((l) => (
            <li key={l}>{l}</li>
          ))}
        </ul>
      ) : null;
    }
    default:
      return null;
  }
}

export function ComparisonPage({ projectId }: { projectId: string }) {
  const { api, units, signOut, setHandoff } = useApp();
  const [comparison, setComparison] = useState<Comparison | null>(null);
  const [state, setState] = useState<ComparisonState>("loading");
  const [error, setError] = useState<unknown>(null);
  const [readAt, setReadAt] = useState<Date | null>(null);
  const [elapsed, setElapsed] = useState(0);
  const [project, setProject] = useState<ProjectResponse | null>(null);
  const [revisions, setRevisions] = useState<RevisionSummary[]>([]);
  const [headSnapshot, setHeadSnapshot] = useState<Snapshot | null>(null);
  const [targetsOpen, setTargetsOpen] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [notFound, setNotFound] = useState(false);
  const inFlight = useRef(false);
  const live = useRef(true);

  /** Read the comparison: requests are not stacked; the previous table stays, dimmed, until the new one arrives (§7.6). */
  const read = useCallback(async () => {
    if (inFlight.current) return;
    inFlight.current = true;
    setState((s) => (s === "current" || s === "updating" ? "updating" : "loading"));
    setError(null);
    setElapsed(0);
    const started = Date.now();
    const timer = setInterval(() => live.current && setElapsed(Math.floor((Date.now() - started) / 1000)), 1000);
    try {
      const [next, proj, revs] = await Promise.all([api.comparison(projectId), api.getProject(projectId), api.listRevisions(projectId)]);
      if (!live.current) return;
      setComparison(next);
      setProject(proj);
      setRevisions(revs);
      setReadAt(new Date());
      setState("current");
    } catch (e) {
      if (!live.current) return;
      if (e instanceof ApiError && e.status === 401) signOut();
      if (e instanceof ApiError && e.status === 404) setNotFound(true);
      setError(e);
      setState("error"); // the old table is never shown as current
    } finally {
      clearInterval(timer);
      inFlight.current = false;
    }
  }, [api, projectId, signOut]);

  // Read once each time the page opens (D179), not again when the context's callbacks change.
  const readRef = useRef(read);
  readRef.current = read;
  useEffect(() => {
    live.current = true;
    void readRef.current();
    return () => {
      live.current = false;
    };
  }, [projectId]);

  useEffect(() => {
    document.title = "Comparison · Home Design";
  }, []);

  // The head's snapshot names the steps in the choose dialog.
  const head = comparison?.head_revision_id ?? null;
  useEffect(() => {
    if (!head || headSnapshot?.revision_id === head) return;
    api.getRevision(projectId, head).then(setHeadSnapshot, () => undefined);
  }, [api, projectId, head, headSnapshot?.revision_id]);

  const choice = useChoose({
    api,
    projectId,
    onChosen: (result, chosen) => {
      setHandoff?.({ kind: "chosen", projectId, sequence: result.sequence, label: chosen.label, baseRevisionId: chosen.base_revision_id });
      navigate({ name: "workspace", projectId, revisionId: null });
    },
    onReread: () => void read(),
    onUnauthorized: signOut,
  });

  if (notFound) {
    return (
      <main className="comparison-page">
        <p role="alert">Project not found. It may not exist, or it may belong to someone else.</p>
        <a href={href({ name: "projects" })}>Back to projects</a>
      </main>
    );
  }

  const sequenceOf = (id: string | null | undefined) => (id ? revisions.find((r) => r.revision_id === id)?.sequence : undefined);
  const headSequence = sequenceOf(head ?? project?.head_revision_id);
  const columns = comparison?.columns ?? [];
  const columnName = (index: number) => {
    const column = columns.find((c) => c.column === index);
    if (!column) return "?";
    return column.source.kind === "current" ? "Current design" : `'${column.source.label ?? ""}'`;
  };
  const targets = comparison?.targets?.targets ?? null;
  const targetsSet = targets !== null && (targets.budget !== null || targets.carbon_kg !== null || targets.wall_u_value_w_m2_k !== null);
  const targetValues = targets
    ? [
        targets.budget ? `Budget ${formatDollars(targets.budget.amount_minor)}` : null,
        targets.carbon_kg !== null ? `Carbon ${carbonRangeSummary(targets.carbon_kg, targets.carbon_kg)}` : null,
        targets.wall_u_value_w_m2_k !== null ? `Wall heat loss ${formatThermal(uValue(targets.wall_u_value_w_m2_k, units))}` : null,
      ].filter((v): v is string => v !== null)
    : [];
  const lowestCost = comparison?.lowest_cost ?? null;
  const lowestCarbon = comparison?.lowest_carbon ?? null;
  const showTable = comparison !== null && state !== "error" && state !== "loading";
  const openTargets = () => {
    setNotice(null);
    setTargetsOpen(true);
  };

  const showInViews = (column: ComparisonColumn) => {
    if (column.source.kind === "alternative" && column.source.alternative_id && column.source.version) {
      setHandoff?.({ kind: "show", projectId, alternativeId: column.source.alternative_id, version: column.source.version, label: column.source.label ?? "" });
    }
    navigate({ name: "workspace", projectId, revisionId: null });
  };

  const header = (column: ComparisonColumn) => {
    const current = column.source.kind === "current";
    const flagged = column.structure.over_capacity_flag;
    return (
      <th key={column.column} scope="col" data-column={column.column} data-row="header">
        {current ? (
          <span>Current design (revision {headSequence ?? "?"})</span>
        ) : (
          <>
            <span className="alternative-label">{column.source.label}</span>
            <span className="hint"> {originText({ kind: column.source.origin ?? "user", recreated_from: null }, () => undefined)}</span>
          </>
        )}
        {flagged && (
          <p className="over-capacity-flag" data-testid="over-capacity-flag" data-column={column.column}>
            Over capacity: {column.structure.over_capacity ?? "?"} members
          </p>
        )}
        {lowestCost?.result === "lowest" && lowestCost.column === column.column && <p data-testid="header-lowest-cost">Lowest cost</p>}
        {lowestCarbon?.result === "lowest" && lowestCarbon.column === column.column && <p data-testid="header-lowest-carbon">Lowest embodied carbon</p>}
        <div className="actions no-print">
          <button type="button" onClick={() => showInViews(column)}>
            Show in views
          </button>
          {!current && column.source.alternative_id && (
            <>
              <a href={href({ name: "alternative", projectId, alternativeId: column.source.alternative_id })}>Edit</a>
              <button type="button" disabled={choice.busy || state !== "current"} onClick={() => void choice.choose(column.source.alternative_id!)}>
                Choose
              </button>
            </>
          )}
        </div>
      </th>
    );
  };

  const detailsCell = (column: ComparisonColumn) => {
    const link = (artifact: "cost" | "carbon" | "checks", text: string) => {
      const to =
        column.source.kind === "current" || !column.source.alternative_id || !column.source.version
          ? href({ name: "details", projectId, revisionId: null, artifact })
          : href({ name: "alternative-details", projectId, alternativeId: column.source.alternative_id, version: column.source.version, artifact });
      return (
        <a href={to} target="_blank" rel="opener">
          {text}
        </a>
      );
    };
    return (
      <>
        {link("cost", "Cost")} · {link("carbon", "Carbon")} · {link("checks", "Checks")}
      </>
    );
  };

  return (
    <main className="comparison-page" data-testid="comparison-page" data-revision={head ?? ""} data-read-at={readAt?.toISOString() ?? ""}>
      <nav className="no-print">
        <a href={href({ name: "workspace", projectId, revisionId: null })}>Back to the design</a>
      </nav>
      <header className="details-header">
        <h1>Comparison</h1>
        <p>
          Reference House 001 · <code>{projectId.slice(0, 8)}</code> · Comparison on revision {headSequence ?? "…"}
        </p>
        {readAt && (
          <p data-testid="comparison-read-at">
            Figures read at {readTime(readAt)}, revision {headSequence ?? "?"}
          </p>
        )}
        <div className="actions no-print">
          <button type="button" disabled={state === "loading" || state === "updating"} onClick={() => void read()}>
            Compare again
          </button>
        </div>
      </header>
      {comparison && state !== "error" && (
        <ul className="warnings" data-testid="comparison-warnings">
          {comparison.warnings.map((w) => (
            <li key={w.code} data-code={w.code}>
              {w.message}
            </li>
          ))}
        </ul>
      )}
      {state === "loading" && (
        <p role="status" data-testid="comparison-loading">
          Comparing… {elapsed} s
        </p>
      )}
      {state === "updating" && (
        <p role="status" data-testid="comparison-updating">
          Updating… {elapsed} s
        </p>
      )}
      {state === "error" && (
        <div className="error-block">
          <ErrorNotice error={error} />
          <button type="button" onClick={() => void read()}>
            Try again
          </button>
        </div>
      )}
      {notice && (
        <p className="notice" role="status" data-testid="comparison-notice">
          {notice}
        </p>
      )}
      {targetsOpen && (
        <TargetsEditor
          api={api}
          projectId={projectId}
          units={units}
          onSaved={() => {
            setTargetsOpen(false);
            setNotice(TARGETS_SAVED_TEXT);
            void read();
          }}
          onClose={() => setTargetsOpen(false)}
        />
      )}
      <ErrorNotice error={choice.loadError} />
      {comparison && (showTable || state === "updating") && (
        <div className={`comparison-scroll${state === "updating" ? " dimmed" : ""}`}>
          <table className="comparison" data-testid="comparison" data-columns={columns.length} data-state={state} aria-busy={state === "updating"}>
            <thead>
              <tr>
                <th scope="col" className="row-name">
                  <span className="visually-hidden">Row</span>
                </th>
                {columns.map(header)}
              </tr>
            </thead>
            <tbody>
              {ROWS.map(({ row, name }) => (
                <tr key={row} data-row={row}>
                  <th scope="row" className="row-name">
                    {name}
                    {row === "targets" && targetValues.length > 0 && <span className="hint"> ({targetValues.join(" · ")})</span>}
                    {row === "targets" && !targetsSet && <p>No targets set.</p>}
                    {row === "targets" && (
                      <p className="no-print">
                        <button type="button" onClick={openTargets} disabled={targetsOpen}>
                          Your targets
                        </button>
                      </p>
                    )}
                  </th>
                  {columns.map((column) => (
                    <td key={column.column} data-row={row} data-column={column.column}>
                      {row === "details" ? detailsCell(column) : <Cell column={column} row={row} units={units} />}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {comparison && state !== "error" && state !== "loading" && (
        <div className="lowest">
          {(["cost", "carbon"] as const).map((what) => {
            const lowest = what === "cost" ? lowestCost : lowestCarbon;
            const text = lowestText(what, lowest, columnName);
            if (!text || !lowest) return null;
            return (
              <p key={what} data-testid={`lowest-${what}`} data-result={lowest.result} data-column={lowest.column ?? ""}>
                {text}
              </p>
            );
          })}
        </div>
      )}
      <ChooseDialog choice={choice} units={units} snapshot={headSnapshot} />
    </main>
  );
}
