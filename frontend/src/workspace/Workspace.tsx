/**
 * The project workspace (UI-001 §4): one revision's views, schedule, estimate, edits, and history; on the
 * head, the "Ask the AI" panel above the editors (UI-005; D115).
 */

import { useCallback, useEffect, useMemo, useState } from "react";

import { ApiError } from "../api/client";
import type { CarbonPayload, CommitResponse, EstimatePayload } from "../api/types";
import { useApp } from "../app/context";
import { ErrorNotice } from "../app/ErrorNotice";
import { readShowConnections, readShowWallFraming, readShowWallLayers, writeShowConnections, writeShowWallFraming, writeShowWallLayers } from "../app/preferences";
import { href, navigate } from "../app/routing";
import { ProposalPanel } from "../proposals/ProposalPanel";
import { useProposalReview } from "../proposals/useProposalReview";
import { useProposals } from "../proposals/useProposals";
import { undoCommand } from "./commands";
import { Editors, tabForCommand } from "./editors/Editors";
import type { TabId } from "./editors/model";
import { ImpactDialog } from "./ImpactDialog";
import { AssemblySchedulePanel } from "./AssemblySchedulePanel";
import { HistoryPanel, PreliminaryBanner, RevisionBar, SchedulePanel, ViewsPanel, type CandidateViews, type ViewSwitches } from "./panels";
import { SitePanel } from "../site/SitePanel";
import { CarbonEditor } from "../estimates/CarbonEditor";
import { CarbonSummary } from "../estimates/CarbonSummary";
import { ChecksTable } from "../estimates/ChecksTable";
import { CostSummary } from "../estimates/CostSummary";
import { PriceEditor } from "../estimates/PriceEditor";
import { StructureSummary } from "../estimates/StructureSummary";
import { isBusy } from "./editors/shared";
import { useCommandFlow } from "./useCommandFlow";
import { useRevisionData } from "./useRevisionData";
import { highlightOf, sameSelection, type Selection } from "./selection";
import { wallDetails } from "./wallLabels";

export function Workspace({ projectId, revisionId, proposalId = null }: { projectId: string; revisionId: string | null; proposalId?: string | null }) {
  const { api, units, signOut } = useApp();
  // One member or a set of connections (UI-003 §6).
  const [selection, setSelection] = useState<Selection>(null);
  const select = useCallback((next: Selection, toggle = true) => setSelection((current) => (toggle && sameSelection(current, next) ? null : next)), []);
  // The "Connections", "Wall layers", and "Wall framing" switches for both views, remembered per
  // browser (D062, D066). Turning one off clears a selection of what it hides (UI-004 §6).
  const [show, setShowState] = useState<ViewSwitches>(() => ({ connections: readShowConnections(), wallLayers: readShowWallLayers(), wallFraming: readShowWallFraming() }));
  const setShow = useCallback((patch: Partial<ViewSwitches>) => {
    if (patch.connections !== undefined) writeShowConnections(patch.connections);
    if (patch.wallLayers !== undefined) writeShowWallLayers(patch.wallLayers);
    if (patch.wallFraming !== undefined) writeShowWallFraming(patch.wallFraming);
    setShowState((s) => ({ ...s, ...patch }));
    setSelection((current) => {
      if (patch.wallLayers === false && (current?.kind === "wall" || current?.kind === "opening")) return null;
      if (patch.wallFraming === false && current?.kind === "pieces") return null;
      return current;
    });
  }, []);
  // The owner's overrides (UI-006 §9): one editor at a time, opened with the payload it edits.
  const [priceItems, setPriceItems] = useState<EstimatePayload | null>(null);
  const [carbonItems, setCarbonItems] = useState<CarbonPayload | null>(null);
  const [savedNotice, setSavedNotice] = useState<string | null>(null);
  const [notFound, setNotFound] = useState(false);
  // After a tab's command commits, that tab is rebuilt from the new stored values (UI-002 §4).
  const [versions, setVersions] = useState<Partial<Record<TabId, number>>>({});
  // The notice for a routine command applied without a preview (UI-002 §5).
  const [applied, setApplied] = useState<{ result: CommitResponse; summary: string; base: string } | null>(null);

  const onError = useCallback(
    (error: unknown) => {
      if (error instanceof ApiError && error.status === 401) signOut();
      if (error instanceof ApiError && error.status === 404 && error.code === "NOT_FOUND") setNotFound(true);
    },
    [signOut],
  );
  const { data, reload, reloadEstimate, reloadCarbon, reloadChecks } = useRevisionData(api, projectId, revisionId, onError);
  // Connection descriptions come from the same revision's schedule (ART-002 §6.3, §9).
  const catalog = data.schedule?.status === "CURRENT" ? (data.schedule.payload?.connection_catalog ?? null) : null;
  const head = data.project?.head_revision_id ?? null;

  // UI-005: the project's proposals (also for the history's marks on any revision), and the review.
  const proposals = useProposals({ api, projectId, proposalId: revisionId === null ? proposalId : null, revisions: data.revisions, headSnapshot: data.isHead ? data.snapshot : null, onError });
  const afterCommit = useCallback(() => {
    void reload();
    void proposals.refresh();
  }, [reload, proposals.refresh]); // eslint-disable-line react-hooks/exhaustive-deps
  const review = useProposalReview({
    api,
    projectId,
    record: proposals.open,
    headRevisionId: head,
    onCommitted: () => {
      setSelection(null);
      setApplied(null);
      afterCommit();
    },
    onConflict: afterCommit,
    onUnauthorized: signOut,
    refreshRecord: proposals.refreshRecord,
    setRecord: proposals.setRecord,
    refreshList: proposals.refreshList,
  });
  const candidate = review.candidate;
  const candidateViews: CandidateViews | null = candidate
    ? {
        kind: candidate.kind,
        showing: review.showing,
        onShowing: review.setShowing,
        after: candidate.views ? { plan: candidate.views.plan2d, mesh: candidate.views.mesh3d } : null,
        before: candidate.before ?? { plan: data.plan, mesh: data.mesh },
        error: candidate.error,
        onRetry: review.retryViews,
      }
    : null;
  // Entering a proposal's views clears the selection: picks are off there (§8.3).
  const inCandidate = candidate !== null;
  useEffect(() => {
    if (inCandidate) setSelection(null);
  }, [inCandidate]);

  // The views' joins follow the revision they show (D086): none for a candidate, which has no assembly schedule.
  const shownPlan = candidateViews ? (candidateViews.showing === "after" ? candidateViews.after?.plan : candidateViews.before.plan) : data.plan;
  const viewsRevision = shownPlan?.source_revision_id ?? null;
  const highlight = useMemo(() => highlightOf(selection, data.schedule, viewsRevision, data.assemblies), [selection, data.schedule, viewsRevision, data.assemblies]);
  const details = useMemo(() => wallDetails(data.assemblies, viewsRevision, units), [data.assemblies, viewsRevision, units]);

  const flow = useCommandFlow({
    api,
    projectId,
    onCommitted: (_result, command) => {
      setSelection(null);
      setApplied(null);
      const tab = tabForCommand(command);
      if (tab) setVersions((v) => ({ ...v, [tab]: (v[tab] ?? 0) + 1 }));
      if (revisionId) navigate({ name: "workspace", projectId, revisionId: null });
      else afterCommit();
    },
    onConflict: afterCommit,
    onUnauthorized: signOut,
  });
  // One command at a time (UI-002 §4): the editors wait while an approval is in flight.
  const editorFlow = useMemo(
    () => (review.approving && review.reviewState?.step === "committing" ? { ...flow, state: review.reviewState } : flow),
    [flow, review.approving, review.reviewState],
  );

  if (notFound) {
    return (
      <main className="workspace">
        <p role="alert">Project not found. It may not exist, or it may belong to someone else.</p>
        <a href={href({ name: "projects" })}>Back to projects</a>
      </main>
    );
  }

  const undoTo = (target: string) => {
    setApplied(null);
    if (head) void flow.preview(undoCommand(projectId, head, target));
  };
  const editorBusy = isBusy(flow.state);
  const busy = editorBusy || review.approving;
  const sequenceOf = (id: string) => data.revisions.find((r) => r.revision_id === id)?.sequence;
  const detailsHref = (artifact: "checks" | "cost" | "carbon") => href({ name: "details", projectId, revisionId, artifact });
  const openPrices =
    data.isHead && data.estimate?.payload && !priceItems
      ? () => {
          setCarbonItems(null);
          setSavedNotice(null);
          setPriceItems(data.estimate?.payload ?? null);
        }
      : null;
  const openCarbon =
    data.isHead && data.carbon?.payload && !carbonItems
      ? () => {
          setPriceItems(null);
          setSavedNotice(null);
          setCarbonItems(data.carbon?.payload ?? null);
        }
      : null;
  const membersSelected = selection?.kind === "members" ? selection.ids.length : 0;

  return (
    <main className="workspace">
      <nav>
        <a href={href({ name: "projects" })}>Projects</a> / Reference House 001 · <code>{projectId.slice(0, 8)}</code>
      </nav>
      <PreliminaryBanner envelopes={[data.plan, data.mesh, data.schedule, data.assemblies, data.estimate, data.checks, data.carbon]} />
      <RevisionBar data={data} />
      {!data.isHead && data.revisionId && (
        <p className="notice" data-testid="historical-notice">
          You are viewing a historical revision. It is read-only. <a href={href({ name: "workspace", projectId, revisionId: null })}>Go to the head</a>
        </p>
      )}
      <ErrorNotice error={data.error instanceof ApiError && data.error.status === 404 ? null : data.error} />
      <div className="workspace-grid">
        <div className="views-column">
          {membersSelected > 0 && (
            <div className="selection-banner" role="status" data-testid="members-banner">
              {membersSelected} members over capacity selected{" "}
              <button type="button" onClick={() => setSelection(null)}>
                Clear
              </button>
            </div>
          )}
        <ViewsPanel data={data} units={units} highlight={highlight} show={show} onShow={setShow} details={details} onSelect={select} candidate={candidateViews} />
        </div>
        <aside className="side">
          {revisionId === null && (
            <ProposalPanel
              api={api}
              projectId={projectId}
              proposalId={proposalId}
              proposals={proposals}
              review={review}
              units={units}
              sequenceOf={sequenceOf}
              headRevisionId={head}
              editorBusy={editorBusy}
              onUndo={undoTo}
              onError={onError}
            />
          )}
          {/* Shown for the head route even while reloading, so typed input survives a conflict reload. */}
          {applied && (
            <div className="notice" role="status" data-testid="applied-notice">
              {applied.result.is_noop ? (
                <p>No changes: the values match the current revision.</p>
              ) : (
                <p>
                  Saved as revision {applied.result.sequence}. {applied.summary}
                </p>
              )}
              <div className="actions">
                {!applied.result.is_noop && (
                  <button type="button" disabled={busy} onClick={() => undoTo(applied.base)}>
                    Undo
                  </button>
                )}
                <button type="button" onClick={() => setApplied(null)}>
                  Dismiss
                </button>
              </div>
            </div>
          )}
          {revisionId === null && (
            <Editors
              projectId={projectId}
              snapshot={data.snapshot}
              units={units}
              flow={editorFlow}
              versions={versions}
              selection={selection}
              onApplied={(result, summary, base) => setApplied({ result, summary, base })}
              onOpenPrices={openPrices}
            />
          )}
          {/* UI-006 §4 (D174): the site, structure, cost, and carbon summaries, after the editors and before the history. */}
          <SitePanel api={api} projectId={projectId} editable={revisionId === null} historical={!data.isHead && data.revisionId !== null} onChanged={() => void reloadChecks()} onError={onError} />
          <StructureSummary checks={data.checks} detailsHref={detailsHref("checks")} onShowThem={(ids) => select({ kind: "members", ids }, false)} />
          {savedNotice && (
            <p className="notice" role="status" data-testid="saved-notice">
              {savedNotice}
            </p>
          )}
          <CostSummary estimate={data.estimate} detailsHref={detailsHref("cost")} onEditPrices={openPrices} />
          {priceItems && data.isHead && (
            <PriceEditor
              api={api}
              projectId={projectId}
              estimate={priceItems}
              catalog={catalog}
              units={units}
              onSaved={() => {
                setPriceItems(null);
                setSavedNotice("Saved. The estimate was updated.");
                void reloadEstimate();
              }}
              onClose={() => setPriceItems(null)}
            />
          )}
          <CarbonSummary carbon={data.carbon} detailsHref={detailsHref("carbon")} onEditFactors={openCarbon} />
          {carbonItems && data.isHead && (
            <CarbonEditor
              api={api}
              projectId={projectId}
              carbon={carbonItems}
              onSaved={() => {
                setCarbonItems(null);
                setSavedNotice("Saved. The carbon was updated.");
                void reloadCarbon();
              }}
              onClose={() => setCarbonItems(null)}
            />
          )}
          <HistoryPanel
            revisions={data.revisions}
            shownRevisionId={data.revisionId}
            headRevisionId={head}
            busy={busy}
            onOpen={(rev) => navigate({ name: "workspace", projectId, revisionId: rev })}
            onUndo={(rev) => undoTo(rev)}
            projectId={projectId}
            proposalText={(id) => proposals.byId[id]?.request_text}
          />
        </aside>
      </div>
      <ChecksTable checks={data.checks} schedule={data.schedule} highlight={highlight} onSelect={select} />
      <SchedulePanel schedule={data.schedule} units={units} highlight={highlight} onSelect={select} />
      <AssemblySchedulePanel assemblies={data.assemblies} units={units} highlight={highlight} onSelect={select} />
      <ImpactDialog state={flow.state} units={units} snapshot={data.snapshot} onConfirm={() => void flow.confirm()} onCancel={flow.cancel} />
    </main>
  );
}
