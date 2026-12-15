/**
 * What's missing (UI-007 §10; D172, D181): the data readiness list as a printable Details page at
 * `#/projects/<id>[/revisions/<rev>]/details/readiness`. In the route's order: the tables, marked when they hold test
 * values; the site, set or not, and each lookup's status in words, never coordinates or values (D131); and the
 * missing items under Cost, Carbon, and Checks, each text as served.
 */

import { useEffect, useState } from "react";

import { ApiError } from "../api/client";
import type { DataReadiness, ProjectResponse, ReadinessItem, RevisionSummary } from "../api/types";
import { useApp } from "../app/context";
import { ErrorNotice } from "../app/ErrorNotice";
import { href } from "../app/routing";
import { ELEVATION_REASON, SNOW_REASON } from "../site/siteText";

const TABLE_LABEL: Record<DataReadiness["tables"][number]["kind"], string> = {
  prices: "Prices",
  carbon: "Carbon factors",
  design_values: "Design values",
  dead_loads: "Dead loads",
  analysis: "Analysis tables",
};
const SOURCE_LABEL: Record<ReadinessItem["source"], string> = { cost: "Cost", carbon: "Carbon", checks: "Checks" };
const TEST_VALUES = "Test values, not real data";

type Result = NonNullable<DataReadiness["site"]["snow"]>;

/** A lookup's status in words (UI-006 §5.1), with no value. */
export function lookupLine(what: "snow" | "elevation", result: Result | null): string {
  const name = what === "snow" ? "Snow load" : "Elevation";
  if (!result) return `${name}: not looked up.`;
  const test = result.test_values ? ` (${TEST_VALUES.toLowerCase()})` : "";
  if (result.status === "found") return `${name}: found${test}.`;
  if (result.status === "unsupported") return `${name}: this site is not supported${result.reason === "alaska_local_values" ? " (Alaska's local snow values)" : ""}${test}.`;
  const reasons = what === "snow" ? SNOW_REASON : ELEVATION_REASON;
  return `${name} not available: ${reasons[result.reason ?? ""] ?? "the lookup failed"}${test}.`;
}

export function ReadinessPage({ projectId, revisionId }: { projectId: string; revisionId: string | null }) {
  const { api, signOut } = useApp();
  const [loaded, setLoaded] = useState<{ project: ProjectResponse; revision: RevisionSummary | null; readiness: DataReadiness } | null>(null);
  const [error, setError] = useState<unknown>(null);

  useEffect(() => {
    let live = true;
    (async () => {
      try {
        const [project, revisions, readiness] = await Promise.all([api.getProject(projectId), api.listRevisions(projectId), api.dataReadiness(projectId, revisionId ?? undefined)]);
        if (live) setLoaded({ project, revision: revisions.find((r) => r.revision_id === readiness.revision_id) ?? null, readiness });
      } catch (e) {
        if (!live) return;
        setError(e);
        if (e instanceof ApiError && e.status === 401) signOut();
      }
    })();
    return () => {
      live = false;
    };
  }, [api, projectId, revisionId, signOut]);

  useEffect(() => {
    document.title = "What's missing · Home Design";
  }, []);

  if (error instanceof ApiError && error.status === 404) {
    return (
      <main className="details-page">
        <p role="alert">Project not found. It may not exist, or it may belong to someone else.</p>
      </main>
    );
  }
  const r = loaded?.readiness ?? null;
  const groups = (["cost", "carbon", "checks"] as const).map((source) => ({ source, items: r?.items.filter((i) => i.source === source) ?? [] }));
  const allTest = !!r && r.tables.length > 0 && r.tables.every((t) => t.test_values);
  return (
    <main className="details-page readiness-page" data-testid="readiness-page" data-revision-id={r?.revision_id ?? ""} data-items={r?.items.length ?? ""}>
      <nav className="no-print">
        <a href={href({ name: "workspace", projectId, revisionId })}>Back to the workspace</a>{" "}
        <button type="button" onClick={() => window.print()}>
          Print
        </button>
      </nav>
      <header className="details-header">
        <h1>What's missing</h1>
        {loaded && (
          <p data-testid="details-revision">
            Project <code>{loaded.project.project_id}</code> · Revision {loaded.revision?.sequence ?? "?"}
            {loaded.readiness.revision_id === loaded.project.head_revision_id ? " · the head" : " · a historical revision"}
          </p>
        )}
        <p>What the figures of this revision still lack: what nobody has supplied yet. A value you entered yourself counts as supplied.</p>
        <p>Printed {new Date().toISOString().slice(0, 10)}</p>
      </header>
      <ErrorNotice error={error} />
      {!loaded && !error && <p>Loading…</p>}
      {r && (
        <>
          <section aria-labelledby="readiness-tables">
            <h2 id="readiness-tables">Tables</h2>
            <ul data-testid="readiness-tables">
              {r.tables.map((t) => (
                <li key={`${t.kind}/${t.table}`} data-kind={t.kind}>
                  {TABLE_LABEL[t.kind]}: {t.table}, version {t.version}
                  {t.test_values && <strong> · {TEST_VALUES}</strong>}
                </li>
              ))}
            </ul>
          </section>
          <section aria-labelledby="readiness-site">
            <h2 id="readiness-site">Site</h2>
            <ul data-testid="readiness-site">
              <li>{r.site.set ? "A site is set." : "No site is set."}</li>
              {r.site.set && <li>{lookupLine("snow", r.site.snow)}</li>}
              {r.site.set && <li>{lookupLine("elevation", r.site.elevation)}</li>}
            </ul>
          </section>
          <section aria-labelledby="readiness-items">
            <h2 id="readiness-items">Missing</h2>
            {r.items.length === 0 ? (
              <p data-testid="readiness-empty">
                Nothing is missing: every figure has a value.{allTest && " The tables hold test values, not real data."}
              </p>
            ) : (
              groups
                .filter((g) => g.items.length > 0)
                .map((g) => (
                  <div key={g.source}>
                    <h3>{SOURCE_LABEL[g.source]}</h3>
                    <ul data-testid={`readiness-${g.source}`}>
                      {g.items.map((item, i) => (
                        <li key={i}>
                          {item.text}
                          {item.source === "checks" && item.members != null && ` (${item.members} members)`}
                        </li>
                      ))}
                    </ul>
                  </div>
                ))
            )}
          </section>
        </>
      )}
    </main>
  );
}
