/**
 * The detailed pages (UI-006 §6.3, §7.2, §8.2, §12; D134, D174): `#/projects/<id>[/revisions/<rev>]/details/
 * {checks|cost|carbon}`, opened in a new tab. Each reads the project, the revision, and its one artifact (and,
 * for cost, the same revision's schedule for connection names). No editors, views, or side column; a Print
 * button and a print style sheet. Nothing is generated on the server.
 */

import { useEffect, useState } from "react";

import { ApiError } from "../api/client";
import { statusWords } from "../alternatives/words";
import type { Alternative, CarbonEnvelope, ChecksEnvelope, EstimateEnvelope, ProjectResponse, RevisionSummary, ScheduleEnvelope } from "../api/types";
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
  /** UI-007 §7.5: an alternative's page reads the candidate's artifact at a version. */
  alternative: Alternative | null;
};

export function DetailsPage({
  projectId,
  revisionId,
  artifact,
  alternativeId = null,
  version = null,
}: {
  projectId: string;
  revisionId: string | null;
  artifact: DetailsArtifact;
  /** UI-007 §7.5: `#/projects/<id>/alternatives/<aid>/versions/<v>/details/…`, the same bodies, unchanged. */
  alternativeId?: string | null;
  version?: number | null;
}) {
  const { api, units, signOut } = useApp();
  const [loaded, setLoaded] = useState<Loaded | null>(null);
  const [error, setError] = useState<unknown>(null);

  useEffect(() => {
    let live = true;
    (async () => {
      try {
        if (alternativeId !== null && version !== null) {
          const [project, revisions, alternative] = await Promise.all([api.getProject(projectId), api.listRevisions(projectId), api.getAlternative(projectId, alternativeId, version)]);
          const [envelope, schedule] = await Promise.all([
            api.alternativeArtifact(projectId, alternativeId, TYPE[artifact], version) as Promise<Loaded["envelope"]>,
            artifact === "cost" ? api.alternativeArtifact(projectId, alternativeId, "timber_schedule", version) : Promise.resolve(null),
          ]);
          const base = alternative.base_revision_id;
          if (live) setLoaded({ project, revision: revisions.find((r) => r.revision_id === base) ?? null, revisionId: base, envelope, schedule, alternative });
          return;
        }
        const [project, revisions] = await Promise.all([api.getProject(projectId), api.listRevisions(projectId)]);
        const rev = revisionId ?? project.head_revision_id;
        const [envelope, schedule] = await Promise.all([
          api.artifact(projectId, TYPE[artifact], rev) as Promise<Loaded["envelope"]>,
          artifact === "cost" ? api.artifact(projectId, "timber_schedule", rev) : Promise.resolve(null),
        ]);
        if (live) setLoaded({ project, revision: revisions.find((r) => r.revision_id === rev) ?? null, revisionId: rev, envelope, schedule, alternative: null });
      } catch (e) {
        if (!live) return;
        setError(e);
        if (e instanceof ApiError && e.status === 401) signOut();
      }
    })();
    return () => {
      live = false;
    };
  }, [api, projectId, revisionId, artifact, alternativeId, version, signOut]);

  useEffect(() => {
    document.title = `${TITLE[artifact]} · Home Design`;
  }, [artifact]);

  if (error instanceof ApiError && error.status === 404) {
    return (
      <main className="details-page">
        <p role="alert">{alternativeId !== null ? "Alternative not found." : "Project not found. It may not exist, or it may belong to someone else."}</p>
      </main>
    );
  }
  const envelope = loaded?.envelope ?? null;
  const notice = envelope?.warnings.find((w) => w.code === "ANALYSIS_NOT_VERIFIED");
  const isChecks = artifact === "checks";
  return (
    <main
      className="details-page"
      data-testid="details-page"
      data-artifact={artifact}
      data-revision-id={loaded?.revisionId ?? ""}
      data-alternative-id={alternativeId ?? undefined}
      data-version={version ?? undefined}
    >
      <nav className="no-print">
        <a href={alternativeId !== null ? href({ name: "alternative", projectId, alternativeId }) : href({ name: "workspace", projectId, revisionId })}>Back to the workspace</a>{" "}
        <button type="button" onClick={() => window.print()}>
          Print
        </button>
      </nav>
      <header className="details-header">
        <h1>{TITLE[artifact]}</h1>
        {loaded?.alternative && (
          <div data-testid="details-alternative">
            <p>
              Alternative '{loaded.alternative.label}', version {loaded.alternative.version}, on revision {loaded.revision?.sequence ?? "?"}. Not chosen: these are the figures the
              design would have if it were chosen.
            </p>
            <p>Status when read: {statusWords(loaded.alternative.status)}</p>
            {loaded.alternative.version !== loaded.alternative.latest_version && <p className="notice">This is not the alternative's latest version.</p>}
          </div>
        )}
        {loaded && !loaded.alternative && (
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
