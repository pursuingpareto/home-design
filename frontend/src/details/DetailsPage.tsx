/**
 * The detailed pages (UI-006 §6.3, §7.2, §8.2, §12; D134, D174): `#/projects/<id>[/revisions/<rev>]/details/
 * {checks|cost|carbon}`, opened in a new tab. Each reads the project, the revision, and its one artifact (and,
 * for cost, the same revision's schedule for connection names). No editors, views, or side column; a Print
 * button and a print style sheet. Nothing is generated on the server.
 */

import { useEffect, useState } from "react";

import { ApiError } from "../api/client";
import type { CarbonEnvelope, ChecksEnvelope, EstimateEnvelope, ProjectResponse, RevisionSummary, ScheduleEnvelope } from "../api/types";
import { useApp } from "../app/context";
import { ErrorNotice } from "../app/ErrorNotice";
import { href, type DetailsArtifact } from "../app/routing";
import { CarbonDetails } from "./CarbonDetails";
import { ChecksDetails } from "./ChecksDetails";
import { CostDetails } from "./CostDetails";

const TITLE: Record<DetailsArtifact, string> = {
  checks: "Structural checks: details",
  cost: "Cost: details",
  carbon: "Embodied carbon: details",
};
const TYPE = { checks: "structural_checks", cost: "preliminary_estimate", carbon: "embodied_carbon" } as const;

type Loaded = {
  project: ProjectResponse;
  revision: RevisionSummary | null;
  revisionId: string;
  envelope: ChecksEnvelope | EstimateEnvelope | CarbonEnvelope;
  schedule: ScheduleEnvelope | null;
};

export function DetailsPage({ projectId, revisionId, artifact }: { projectId: string; revisionId: string | null; artifact: DetailsArtifact }) {
  const { api, units, signOut } = useApp();
  const [loaded, setLoaded] = useState<Loaded | null>(null);
  const [error, setError] = useState<unknown>(null);

  useEffect(() => {
    let live = true;
    (async () => {
      try {
        const [project, revisions] = await Promise.all([api.getProject(projectId), api.listRevisions(projectId)]);
        const rev = revisionId ?? project.head_revision_id;
        const [envelope, schedule] = await Promise.all([
          api.artifact(projectId, TYPE[artifact], rev) as Promise<Loaded["envelope"]>,
          artifact === "cost" ? api.artifact(projectId, "timber_schedule", rev) : Promise.resolve(null),
        ]);
        if (live) setLoaded({ project, revision: revisions.find((r) => r.revision_id === rev) ?? null, revisionId: rev, envelope, schedule });
      } catch (e) {
        if (!live) return;
        setError(e);
        if (e instanceof ApiError && e.status === 401) signOut();
      }
    })();
    return () => {
      live = false;
    };
  }, [api, projectId, revisionId, artifact, signOut]);

  useEffect(() => {
    document.title = `${TITLE[artifact]} · Home Design`;
  }, [artifact]);

  if (error instanceof ApiError && error.status === 404) {
    return (
      <main className="details-page">
        <p role="alert">Project not found. It may not exist, or it may belong to someone else.</p>
      </main>
    );
  }
  const envelope = loaded?.envelope ?? null;
  const notice = envelope?.warnings.find((w) => w.code === "ANALYSIS_NOT_VERIFIED");
  const isChecks = artifact === "checks";
  return (
    <main className="details-page" data-testid="details-page" data-artifact={artifact} data-revision-id={loaded?.revisionId ?? ""}>
      <nav className="no-print">
        <a href={href({ name: "workspace", projectId, revisionId })}>Back to the workspace</a>{" "}
        <button type="button" onClick={() => window.print()}>
          Print
        </button>
      </nav>
      <header className="details-header">
        <h1>{TITLE[artifact]}</h1>
        {loaded && (
          <p data-testid="details-revision">
            Project <code>{loaded.project.project_id}</code> · Revision {loaded.revision?.sequence ?? "?"} (<code>{loaded.revisionId}</code>
            {loaded.revision && `, ${loaded.revision.created_at.slice(0, 10)}`}){loaded.revisionId === loaded.project.head_revision_id ? " · the head" : " · a historical revision"}
          </p>
        )}
        {isChecks && <p>Automated estimate (automated-preliminary)</p>}
        {notice && (
          <p className="standing-notice" role="note" data-testid="details-notice-top">
            {notice.message}
          </p>
        )}
        {envelope && envelope.warnings.filter((w) => w.code !== "ANALYSIS_NOT_VERIFIED").length > 0 && (
          <ul className="warnings" data-testid="details-warnings">
            {envelope.warnings
              .filter((w) => w.code !== "ANALYSIS_NOT_VERIFIED")
              .map((w) => (
                <li key={w.code}>{w.message}</li>
              ))}
          </ul>
        )}
        <p>Printed {new Date().toISOString().slice(0, 10)}</p>
      </header>
      <ErrorNotice error={error} />
      {!loaded && !error && <p>Loading…</p>}
      {envelope && !envelope.payload && (
        <p>
          {envelope.status === "UNAVAILABLE"
            ? artifact === "cost"
              ? "Costs not configured: no line has a price from the price table or a price of your own."
              : "Carbon factors not available: no line has a factor from the carbon table or your own."
            : envelope.status === "FAILED"
              ? "This could not be generated."
              : `Not available (${envelope.status}).`}
        </p>
      )}
      {envelope?.payload && artifact === "checks" && <ChecksDetails payload={(envelope as ChecksEnvelope).payload!} units={units} />}
      {envelope?.payload && artifact === "cost" && (
        <CostDetails
          payload={(envelope as EstimateEnvelope).payload!}
          catalog={loaded?.schedule?.status === "CURRENT" ? (loaded.schedule.payload?.connection_catalog ?? null) : null}
          units={units}
        />
      )}
      {envelope?.payload && artifact === "carbon" && <CarbonDetails payload={(envelope as CarbonEnvelope).payload!} />}
      {notice && envelope?.payload && (
        <footer>
          <p className="standing-notice" role="note" data-testid="details-notice-bottom">
            {notice.message}
          </p>
        </footer>
      )}
    </main>
  );
}
