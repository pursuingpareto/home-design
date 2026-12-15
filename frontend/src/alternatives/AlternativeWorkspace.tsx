/**
 * The workspace on an alternative (UI-007 §6; D178), at `#/projects/<id>/alternatives/<aid>`: its latest version, with
 * everything on the page following it. The editors read its candidate snapshot and add steps to it (routine ones at
 * once, consequential ones after the impact dialog's Add to alternative); the views show its candidate with Before /
 * After (Before is the base revision's stored views); the summaries, schedules, and members table read the candidate's
 * artifacts. Not here: the AI panel, the history, Your prices and Your carbon factors, and the revision bar. The current
 * design never changes until the alternative is chosen.
 */

import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { ApiError, withKeyRetry, type Api } from "../api/client";
import type {
  Alternative,
  AlternativeViews,
  AssemblyScheduleEnvelope,
  CarbonEnvelope,
  ChecksEnvelope,
  Command,
  EstimateEnvelope,
  MeshEnvelope,
  PlanEnvelope,
  ProjectResponse,
  RevisionSummary,
  ScheduleEnvelope,
  Snapshot,
} from "../api/types";
import { useApp } from "../app/context";
import { ErrorNotice } from "../app/ErrorNotice";
import { readShowConnections, readShowWallFraming, readShowWallLayers, writeShowConnections, writeShowWallFraming, writeShowWallLayers } from "../app/preferences";
import { href, navigate } from "../app/routing";
import { CarbonSummary } from "../estimates/CarbonSummary";
import { ChecksTable } from "../estimates/ChecksTable";
import { CostSummary } from "../estimates/CostSummary";
import { StructureSummary } from "../estimates/StructureSummary";
import { describeStep, stepLabels } from "../proposals/steps";
import { SitePanel } from "../site/SitePanel";
import { AssemblySchedulePanel } from "../workspace/AssemblySchedulePanel";
import { Editors, tabForCommand } from "../workspace/editors/Editors";
import type { TabId } from "../workspace/editors/model";
import { isBusy } from "../workspace/editors/shared";
import { ImpactDialog } from "../workspace/ImpactDialog";
import { PreliminaryBanner, SchedulePanel, ViewsPanel, type CandidateViews, type ViewSwitches } from "../workspace/panels";
import { highlightOf, sameSelection, type Selection } from "../workspace/selection";
import type { RevisionData } from "../workspace/useRevisionData";
import { wallDetails } from "../workspace/wallLabels";
import { recreateRefusal } from "./AlternativesPanel";
import { useAlternativeFlow, VERSION_CONFLICT_TEXT } from "./useAlternativeFlow";
import { ChooseDialog, useChoose } from "./useChoose";
import { editingText, OUT_OF_DATE_TEXT, statusWords } from "./words";

interface AltData {
  project: ProjectResponse | null;
  revisions: RevisionSummary[];
  record: Alternative | null;
  snapshot: Snapshot | null;
  views: AlternativeViews | null;
  before: { plan: PlanEnvelope | null; mesh: MeshEnvelope | null };
  schedule: ScheduleEnvelope | null;
  assemblies: AssemblyScheduleEnvelope | null;
  estimate: EstimateEnvelope | null;
  checks: ChecksEnvelope | null;
  carbon: CarbonEnvelope | null;
  error: unknown;
}

const EMPTY: Omit<AltData, "project" | "revisions" | "record"> = {
  snapshot: null,
  views: null,
  before: { plan: null, mesh: null },
  schedule: null,
  assemblies: null,
  estimate: null,
  checks: null,
  carbon: null,
  error: null,
};

/** The alternative, its candidate's snapshot, views, and five artifacts, and the base revision's views (§6). */
function useAlternativeData(api: Api, projectId: string, alternativeId: string, onError: (e: unknown) => void) {
  const [data, setData] = useState<AltData>({ project: null, revisions: [], record: null, ...EMPTY });
  const generation = useRef(0);

  const load = useCallback(async () => {
    const mine = ++generation.current;
    const current = () => mine === generation.current;
    const update = (patch: Partial<AltData>) => current() && setData((d) => ({ ...d, ...patch }));
    try {
      const [project, revisions, record] = await Promise.all([api.getProject(projectId), api.listRevisions(projectId), api.getAlternative(projectId, alternativeId)]);
      if (!current()) return;
      // A new version: nothing of the previous one is shown under it.
      setData((d) => (d.record?.latest_version === record.latest_version && d.record.status === record.status ? { ...d, project, revisions, record } : { project, revisions, record, ...EMPTY }));
      const v = record.latest_version;
      const base = record.base_revision_id;
      await Promise.all([
        api.alternativeSnapshot(projectId, alternativeId, v).then((snapshot) => update({ snapshot })),
        api.alternativeViews(projectId, alternativeId, v).then((views) => update({ views })),
        Promise.all([api.artifact(projectId, "plan2d", base), api.artifact(projectId, "mesh3d", base)]).then(([plan, mesh]) => update({ before: { plan, mesh } })),
        Promise.all([
          api.alternativeArtifact(projectId, alternativeId, "timber_schedule", v).then((schedule) => update({ schedule })),
          api.alternativeArtifact(projectId, alternativeId, "assembly_schedule", v).then((assemblies) => update({ assemblies })),
          api.alternativeArtifact(projectId, alternativeId, "preliminary_estimate", v).then((estimate) => update({ estimate })),
          api.alternativeArtifact(projectId, alternativeId, "structural_checks", v).then((checks) => update({ checks })),
          api.alternativeArtifact(projectId, alternativeId, "embodied_carbon", v).then((carbon) => update({ carbon })),
        ]),
      ]);
    } catch (error) {
      if (current()) {
        setData((d) => ({ ...d, error }));
        onError(error);
      }
    }
  }, [api, projectId, alternativeId, onError]);

  useEffect(() => {
    void load();
  }, [load]);

  return { data, reload: load, setRecord: (record: Alternative) => setData((d) => ({ ...d, record })) };
}

export function AlternativeWorkspace({ projectId, alternativeId }: { projectId: string; alternativeId: string }) {
  const { api, units, signOut, setHandoff } = useApp();
  const [selection, setSelection] = useState<Selection>(null);
  const select = useCallback((next: Selection, toggle = true) => setSelection((current) => (toggle && sameSelection(current, next) ? null : next)), []);
  const [show, setShowState] = useState<ViewSwitches>(() => ({ connections: readShowConnections(), wallLayers: readShowWallLayers(), wallFraming: readShowWallFraming() }));
  const setShow = useCallback((patch: Partial<ViewSwitches>) => {
    if (patch.connections !== undefined) writeShowConnections(patch.connections);
    if (patch.wallLayers !== undefined) writeShowWallLayers(patch.wallLayers);
    if (patch.wallFraming !== undefined) writeShowWallFraming(patch.wallFraming);
    setShowState((s) => ({ ...s, ...patch }));
  }, []);
  const [showing, setShowing] = useState<"after" | "before">("after");
  const [versions, setVersions] = useState<Partial<Record<TabId, number>>>({});
  const [notice, setNotice] = useState<{ text: string; undo: boolean } | null>(null);
  const [removing, setRemoving] = useState(false);
  const [actionError, setActionError] = useState<unknown>(null);
  const [notFound, setNotFound] = useState(false);
  const [confirmDiscard, setConfirmDiscard] = useState(false);

  const onError = useCallback(
    (error: unknown) => {
      if (error instanceof ApiError && error.status === 401) signOut();
      if (error instanceof ApiError && error.status === 404) setNotFound(true);
    },
    [signOut],
  );
  const { data, reload } = useAlternativeData(api, projectId, alternativeId, onError);
  const record = data.record;
  const label = record?.label ?? "";
  const open = record?.status === "open";

  const flow = useAlternativeFlow({
    api,
    projectId,
    record,
    onAppended: (next: Alternative, command: Command) => {
      setSelection(null);
      setNotice({ text: `Added to '${next.label}' (change ${next.step_count}).`, undo: true });
      const tab = tabForCommand(command);
      if (tab) setVersions((v) => ({ ...v, [tab]: (v[tab] ?? 0) + 1 }));
      void reload();
    },
    onReread: () => void reload(),
    onUnauthorized: signOut,
  });

  const choice = useChoose({
    api,
    projectId,
    onChosen: (result, chosen) => {
      setHandoff?.({ kind: "chosen", projectId, sequence: result.sequence, label: chosen.label, baseRevisionId: chosen.base_revision_id });
      navigate({ name: "workspace", projectId, revisionId: null });
    },
    onReread: () => void reload(),
    onUnauthorized: signOut,
  });

  const busy = isBusy(flow.state) || removing || choice.busy;

  /** Undo last change (D170): remove-last with the version shown and a fresh request key, then re-read (§6). */
  async function undoLast() {
    if (!record) return;
    setRemoving(true);
    setActionError(null);
    setNotice(null);
    try {
      const body = { request_key: crypto.randomUUID(), version: record.latest_version };
      await withKeyRetry(() => api.removeLastAlternativeStep(projectId, record.alternative_id, body));
      setSelection(null);
      // The tab whose command the removed change was is rebuilt from the new values, as after an append.
      const last = record.steps[record.steps.length - 1];
      const tab = last ? tabForCommand(last as unknown as Command) : undefined;
      if (tab) setVersions((v) => ({ ...v, [tab]: (v[tab] ?? 0) + 1 }));
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) signOut();
      setActionError(error);
      if (error instanceof ApiError && error.code === "ALTERNATIVE_VERSION_CONFLICT") setNotice({ text: VERSION_CONFLICT_TEXT, undo: false });
    } finally {
      setRemoving(false);
      void reload();
    }
  }

  async function recreate() {
    if (!record) return;
    setActionError(null);
    setNotice(null);
    try {
      const { body } = await withKeyRetry(() => api.recreateAlternative(projectId, record.alternative_id, { request_key: crypto.randomUUID(), label: null }));
      navigate({ name: "alternative", projectId, alternativeId: body.alternative_id });
    } catch (error) {
      const text = recreateRefusal(error, record, stepLabels(data.snapshot, units), units);
      if (text) setNotice({ text, undo: false });
      else setActionError(error);
    }
  }

  async function discard() {
    if (!record) return;
    setConfirmDiscard(false);
    try {
      await api.discardAlternative(projectId, record.alternative_id);
      void reload();
    } catch (error) {
      setActionError(error);
    }
  }

  // RevisionData for the shared panels: the candidate's artifacts, read-only, never the head.
  const revisionData: RevisionData = {
    project: data.project,
    revisions: data.revisions,
    revisionId: data.views?.revision_id ?? null,
    isHead: false,
    manifest: null,
    plan: (data.views?.plan2d as PlanEnvelope | undefined) ?? null,
    mesh: (data.views?.mesh3d as MeshEnvelope | undefined) ?? null,
    schedule: data.schedule,
    assemblies: data.assemblies,
    estimate: data.estimate,
    checks: data.checks,
    carbon: data.carbon,
    snapshot: data.snapshot,
    error: data.error,
  };
  const candidate: CandidateViews = {
    kind: "edit",
    showing,
    onShowing: (s) => {
      setShowing(s);
      setSelection(null);
    },
    after: data.views ? { plan: data.views.plan2d, mesh: data.views.mesh3d } : null,
    before: data.before,
    error: null,
    onRetry: () => void reload(),
  };
  // Joins come from the candidate's own schedules, the same revision as its views (D086).
  const shownPlan = showing === "after" ? data.views?.plan2d : data.before.plan;
  const viewsRevision = shownPlan?.source_revision_id ?? null;
  const highlight = useMemo(() => highlightOf(selection, data.schedule, viewsRevision, data.assemblies), [selection, data.schedule, viewsRevision, data.assemblies]);
  const details = useMemo(() => wallDetails(data.assemblies, viewsRevision, units), [data.assemblies, viewsRevision, units]);
  const labels = useMemo(() => stepLabels(data.snapshot, units), [data.snapshot, units]);
  const version = record?.latest_version ?? 1;
  const detailsHref = (artifact: "checks" | "cost" | "carbon") => href({ name: "alternative-details", projectId, alternativeId, version, artifact });
  const sequenceOf = (id: string) => data.revisions.find((r) => r.revision_id === id)?.sequence;
  const heading = <p className="alternative-heading">Alternative '{label}'</p>;

  if (notFound) {
    return (
      <main className="workspace">
        <p role="alert">Alternative not found.</p>
        <a href={href({ name: "workspace", projectId, revisionId: null })}>Back to the current design</a>
      </main>
    );
  }

  return (
    <main className="workspace alternative-workspace">
      <nav>
        <a href={href({ name: "projects" })}>Projects</a> / Reference House 001 · <code>{projectId.slice(0, 8)}</code>
      </nav>
      <PreliminaryBanner envelopes={[...(record ? [{ warnings: record.warnings }] : []), data.estimate, data.checks, data.carbon]} />
      <section
        className="alternative-banner"
        aria-label="Alternative"
        data-testid="alternative-banner"
        data-alternative-id={alternativeId}
        data-version={record?.latest_version ?? ""}
        data-step-count={record?.step_count ?? ""}
        data-status={record?.status ?? ""}
      >
        {record ? <p>{editingText(label, record.step_count)}</p> : <p>Loading the alternative…</p>}
        {record && !open && (
          <p className="notice" data-testid="alternative-closed">
            {record.status === "out_of_date" ? (
              OUT_OF_DATE_TEXT
            ) : record.status === "chosen" && record.revision_id ? (
              <a href={href({ name: "workspace", projectId, revisionId: record.revision_id })}>{statusWords("chosen", sequenceOf(record.revision_id))}</a>
            ) : (
              statusWords(record.status)
            )}
          </p>
        )}
        <div className="actions">
          <a href={href({ name: "workspace", projectId, revisionId: null })}>Back to the current design</a>
          {open && (
            <>
              <button type="button" disabled={busy || (record?.step_count ?? 0) === 0} onClick={() => void undoLast()}>
                Undo last change
              </button>
              <button type="button" disabled={busy} onClick={() => void choice.choose(alternativeId)}>
                Choose this alternative
              </button>
            </>
          )}
          {record?.status === "out_of_date" && (
            <>
              <button type="button" disabled={busy} onClick={() => void recreate()}>
                Recreate on the current design
              </button>
              <button type="button" disabled={busy} onClick={() => setConfirmDiscard(true)}>
                Discard
              </button>
            </>
          )}
        </div>
        {confirmDiscard && record && (
          <div className="notice" role="alertdialog" aria-labelledby="discard-question" data-testid="discard-confirm">
            <p id="discard-question">Discard '{record.label}'? It will be kept in Earlier alternatives but cannot be edited, compared, or chosen.</p>
            <div className="actions">
              <button type="button" onClick={() => void discard()}>
                Discard
              </button>
              <button type="button" onClick={() => setConfirmDiscard(false)}>
                Cancel
              </button>
            </div>
          </div>
        )}
        {record && record.steps.length > 0 && (
          <details className="alternative-changes">
            <summary>Changes</summary>
            <ol data-testid="alternative-steps">
              {record.steps.map((step, i) => (
                <li key={i}>{describeStep(step, labels, units, record.steps)}</li>
              ))}
            </ol>
          </details>
        )}
        {notice && (
          <div className="notice" role="status" data-testid="alternative-notice">
            <p>{notice.text}</p>
            {notice.undo && open && (
              <button type="button" disabled={busy || (record?.step_count ?? 0) === 0} onClick={() => void undoLast()}>
                Undo last change
              </button>
            )}
          </div>
        )}
        <ErrorNotice error={actionError ?? choice.loadError} />
      </section>
      <ErrorNotice error={data.error instanceof ApiError && data.error.status === 404 ? null : data.error} />
      <div className="workspace-grid">
        <div className="views-column">
          <ViewsPanel data={revisionData} units={units} highlight={highlight} show={show} onShow={setShow} details={details} onSelect={select} candidate={candidate} />
        </div>
        <aside className="side">
          {/* Disabled as a whole when the alternative is not open (§6, errors); the editors themselves are unchanged. */}
          <fieldset className="plain" disabled={!open} data-testid="alternative-editors">
            <Editors
              projectId={projectId}
              snapshot={data.snapshot}
              units={units}
              flow={flow}
              versions={versions}
              selection={selection}
              onApplied={() => undefined}
              onOpenPrices={null}
            />
          </fieldset>
          <SitePanel api={api} projectId={projectId} editable={false} historical={false} onChanged={() => undefined} onError={onError} />
          {heading}
          <StructureSummary checks={data.checks} detailsHref={detailsHref("checks")} onShowThem={(ids) => select({ kind: "members", ids }, false)} />
          {heading}
          <CostSummary estimate={data.estimate} detailsHref={detailsHref("cost")} onEditPrices={null} />
          {heading}
          <CarbonSummary carbon={data.carbon} detailsHref={detailsHref("carbon")} onEditFactors={null} />
        </aside>
      </div>
      {heading}
      <ChecksTable checks={data.checks} schedule={data.schedule} highlight={highlight} onSelect={select} />
      <SchedulePanel schedule={data.schedule} units={units} highlight={highlight} onSelect={select} />
      <AssemblySchedulePanel assemblies={data.assemblies} units={units} highlight={highlight} onSelect={select} />
      <ImpactDialog
        state={flow.state}
        units={units}
        snapshot={data.snapshot}
        onConfirm={() => void flow.confirm()}
        onCancel={flow.cancel}
        confirmLabel="Add to alternative"
        note="This changes the alternative only."
      />
      <ChooseDialog choice={choice} units={units} snapshot={data.snapshot} />
    </main>
  );
}
