/**
 * Server data for one revision of a project (UI-001 §10). When the revision changes, everything is
 * reset first, so nothing from the previous revision can be shown under the new one (AC-07).
 */

import { useCallback, useEffect, useRef, useState } from "react";

import type { Api } from "../api/client";
import type {
  ArtifactStatus,
  AssemblyScheduleEnvelope,
  ArtifactType,
  CarbonEnvelope,
  ChecksEnvelope,
  EstimateEnvelope,
  Manifest,
  MeshEnvelope,
  PlanEnvelope,
  ProjectResponse,
  RevisionSummary,
  ScheduleEnvelope,
  Snapshot,
} from "../api/types";

export interface RevisionData {
  project: ProjectResponse | null;
  revisions: RevisionSummary[];
  revisionId: string | null; // the revision being shown (head when the route names none)
  isHead: boolean;
  manifest: Manifest | null;
  plan: PlanEnvelope | null;
  mesh: MeshEnvelope | null;
  schedule: ScheduleEnvelope | null;
  assemblies: AssemblyScheduleEnvelope | null; // the assembly schedule panel, and the views' joins (UI-004 §7, §10; D086)
  estimate: EstimateEnvelope | null;
  checks: ChecksEnvelope | null; // UI-006 §11: read after the estimate
  carbon: CarbonEnvelope | null;
  snapshot: Snapshot | null; // head only: current parameter values for editing
  error: unknown;
}

const EMPTY: Omit<RevisionData, "project" | "revisions"> = {
  revisionId: null,
  isHead: false,
  manifest: null,
  plan: null,
  mesh: null,
  schedule: null,
  assemblies: null,
  estimate: null,
  checks: null,
  carbon: null,
  snapshot: null,
  error: null,
};

export function statusOf(data: RevisionData, type: ArtifactType): ArtifactStatus | "LOADING" {
  const envelope = {
    plan2d: data.plan,
    mesh3d: data.mesh,
    timber_schedule: data.schedule,
    assembly_schedule: data.assemblies,
    preliminary_estimate: data.estimate,
    structural_checks: data.checks,
    embodied_carbon: data.carbon,
  }[type];
  if (envelope) return envelope.status;
  const entry = data.manifest?.artifacts.find((a) => a.artifact_type === type);
  return entry ? (entry.status as ArtifactStatus) : "LOADING";
}

export function useRevisionData(api: Api, projectId: string, routeRevisionId: string | null, onError: (e: unknown) => void) {
  const [data, setData] = useState<RevisionData>({ project: null, revisions: [], ...EMPTY });
  const generation = useRef(0);

  const load = useCallback(async () => {
    const mine = ++generation.current;
    const current = () => mine === generation.current;
    setData((d) => ({ ...d, ...EMPTY }));
    try {
      const [project, revisions] = await Promise.all([api.getProject(projectId), api.listRevisions(projectId)]);
      if (!current()) return;
      const revisionId = routeRevisionId ?? project.head_revision_id;
      const isHead = revisionId === project.head_revision_id;
      setData((d) => ({ ...d, project, revisions, revisionId, isHead }));
      const update = (patch: Partial<RevisionData>) => current() && setData((d) => ({ ...d, ...patch }));
      const manifest = api.manifest(projectId, revisionId).then((manifest) => update({ manifest }));
      const artifacts = Promise.all([
        api.artifact(projectId, "plan2d", revisionId).then((plan) => update({ plan })),
        api.artifact(projectId, "mesh3d", revisionId).then((mesh) => update({ mesh })),
        api.artifact(projectId, "timber_schedule", revisionId).then((schedule) => update({ schedule })),
        api.artifact(projectId, "assembly_schedule", revisionId).then((assemblies) => update({ assemblies })),
      ])
        .then(() => api.artifact(projectId, "preliminary_estimate", revisionId).then((estimate) => update({ estimate })))
        // UI-006 §11: the checks and carbon after the estimate, as the estimate after the schedules.
        .then(() =>
          Promise.all([
            api.artifact(projectId, "structural_checks", revisionId).then((checks) => update({ checks })),
            api.artifact(projectId, "embodied_carbon", revisionId).then((carbon) => update({ carbon })),
          ]),
        );
      const snapshot = isHead ? api.getRevision(projectId, revisionId).then((snapshot) => update({ snapshot })) : Promise.resolve();
      await Promise.all([manifest, artifacts, snapshot]);
    } catch (error) {
      if (current()) {
        setData((d) => ({ ...d, error }));
        onError(error);
      }
    }
  }, [api, projectId, routeRevisionId, onError]);

  /**
   * Re-read the manifest and one artifact only (UI-006 §11): the estimate after a price-book change, the
   * carbon after a carbon-book change, the checks after the site changes. No revision is created.
   */
  const reloadOne = useCallback(
    async (type: "preliminary_estimate" | "embodied_carbon" | "structural_checks") => {
      const revisionId = data.revisionId;
      if (!revisionId) return;
      const key = ({ preliminary_estimate: "estimate", embodied_carbon: "carbon", structural_checks: "checks" } as const)[type];
      setData((d) => ({ ...d, [key]: null }));
      try {
        const manifest = await api.manifest(projectId, revisionId);
        setData((d) => ({ ...d, manifest }));
        const envelope = await api.artifact(projectId, type, revisionId);
        setData((d) => (d.revisionId === revisionId ? { ...d, [key]: envelope } : d));
      } catch (error) {
        onError(error);
      }
    },
    [api, projectId, data.revisionId, onError],
  );
  const reloadEstimate = useCallback(() => reloadOne("preliminary_estimate"), [reloadOne]);
  const reloadCarbon = useCallback(() => reloadOne("embodied_carbon"), [reloadOne]);
  const reloadChecks = useCallback(() => reloadOne("structural_checks"), [reloadOne]);

  useEffect(() => {
    void load();
  }, [load]);

  return { data, reload: load, reloadEstimate, reloadCarbon, reloadChecks };
}
