import { useCallback, useMemo, useState } from "react";

import { createApi } from "../api/client";
import { readToken, writeToken } from "../auth/token";
import { SignIn } from "../auth/SignIn";
import { ProjectsPage } from "../projects/ProjectsPage";
import type { UnitSystem } from "../units/length";
import { AlternativeWorkspace } from "../alternatives/AlternativeWorkspace";
import { ComparisonPage } from "../alternatives/ComparisonPage";
import { DetailsPage } from "../details/DetailsPage";
import { ReadinessPage } from "../details/ReadinessPage";
import { Workspace } from "../workspace/Workspace";
import { AppContext, type Handoff } from "./context";
import { readUnits, writeUnits } from "./preferences";
import { navigate, useRoute } from "./routing";

export function App() {
  const route = useRoute();
  const [token, setToken] = useState<string | null>(() => readToken());
  const [units, setUnitsState] = useState<UnitSystem>(() => readUnits());
  const [handoff, setHandoff] = useState<Handoff | null>(null);
  const tokenRef = useMemo(() => ({ current: token }), []); // eslint-disable-line react-hooks/exhaustive-deps
  tokenRef.current = token;
  const api = useMemo(() => createApi({ token: () => tokenRef.current }), [tokenRef]);

  const signOut = useCallback(() => {
    writeToken(null);
    setToken(null);
  }, []);
  const setUnits = useCallback((next: UnitSystem) => {
    writeUnits(next);
    setUnitsState(next);
  }, []);
  const context = useMemo(() => ({ api, units, setUnits, signOut, handoff, setHandoff }), [api, units, setUnits, signOut, handoff]);

  if (!token) {
    return (
      <SignIn
        onSignedIn={(t) => {
          writeToken(t);
          setToken(t);
          if (route.name === "sign-in") navigate({ name: "projects" });
        }}
      />
    );
  }

  return (
    <AppContext.Provider value={context}>
      <header className="app-header no-print">
        <span className="brand">Home Design</span>
        <div role="group" aria-label="Units">
          {(["imperial", "metric"] as const).map((u) => (
            <button key={u} type="button" aria-pressed={units === u} onClick={() => setUnits(u)}>
              {u === "imperial" ? "ft-in" : "m"}
            </button>
          ))}
        </div>
        <button type="button" onClick={signOut}>
          Sign out
        </button>
      </header>
      {route.name === "compare" ? (
        <ComparisonPage key={route.projectId} projectId={route.projectId} />
      ) : route.name === "alternative" ? (
        <AlternativeWorkspace key={`${route.projectId}/${route.alternativeId}`} projectId={route.projectId} alternativeId={route.alternativeId} />
      ) : route.name === "alternative-details" ? (
        <DetailsPage
          key={`${route.projectId}/${route.alternativeId}/${route.version}/${route.artifact}`}
          projectId={route.projectId}
          revisionId={null}
          artifact={route.artifact}
          alternativeId={route.alternativeId}
          version={route.version}
        />
      ) : route.name === "readiness" ? (
        <ReadinessPage key={`${route.projectId}/${route.revisionId ?? "head"}`} projectId={route.projectId} revisionId={route.revisionId} />
      ) : route.name === "details" ? (
        <DetailsPage key={`${route.projectId}/${route.revisionId ?? "head"}/${route.artifact}`} projectId={route.projectId} revisionId={route.revisionId} artifact={route.artifact} />
      ) : route.name === "workspace" ? (
        // The proposal route is the head with a card open (UI-005 §10): opening or closing a card keeps the workspace.
        <Workspace key={`${route.projectId}/${route.revisionId ?? "head"}`} projectId={route.projectId} revisionId={route.revisionId} proposalId={route.proposalId ?? null} />
      ) : (
        <ProjectsPage />
      )}
    </AppContext.Provider>
  );
}
