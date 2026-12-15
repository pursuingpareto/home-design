/**
 * Hash routes: #/sign-in, #/projects, #/projects/<id>, #/projects/<id>/revisions/<rev>, and
 * #/projects/<id>/proposals/<pid> (the head with that proposal's card open; UI-005 §10), and the
 * printable detailed pages #/projects/<id>[/revisions/<rev>]/details/{checks|cost|carbon} (UI-006 §12).
 */

import { useEffect, useState } from "react";

export type Route =
  | { name: "sign-in" }
  | { name: "projects" }
  | { name: "workspace"; projectId: string; revisionId: string | null; proposalId?: string | null }
  | { name: "details"; projectId: string; revisionId: string | null; artifact: DetailsArtifact };

/** The detailed pages (UI-006 §12; D174). */
export type DetailsArtifact = "checks" | "cost" | "carbon";
const DETAILS: readonly string[] = ["checks", "cost", "carbon"];

export function parseRoute(hash: string): Route {
  const parts = hash.replace(/^#\/?/, "").split("/").filter(Boolean).map(decodeURIComponent);
  if (parts[0] === "projects" && parts[1]) {
    if (parts[2] === "proposals" && parts[3]) return { name: "workspace", projectId: parts[1], revisionId: null, proposalId: parts[3] };
    if (parts[2] === "details" && DETAILS.includes(parts[3] ?? "")) return { name: "details", projectId: parts[1], revisionId: null, artifact: parts[3] as DetailsArtifact };
    if (parts[2] === "revisions" && parts[3] && parts[4] === "details" && DETAILS.includes(parts[5] ?? ""))
      return { name: "details", projectId: parts[1], revisionId: parts[3], artifact: parts[5] as DetailsArtifact };
    return { name: "workspace", projectId: parts[1], revisionId: parts[2] === "revisions" && parts[3] ? parts[3] : null };
  }
  if (parts[0] === "sign-in") return { name: "sign-in" };
  return { name: "projects" };
}

export function href(route: Route): string {
  switch (route.name) {
    case "sign-in":
      return "#/sign-in";
    case "projects":
      return "#/projects";
    case "workspace": {
      const base = `#/projects/${encodeURIComponent(route.projectId)}`;
      // A proposal's card opens on the head only (D115), so a revision and a proposal are never both in a route.
      if (route.proposalId) return `${base}/proposals/${encodeURIComponent(route.proposalId)}`;
      return `${base}${route.revisionId ? `/revisions/${encodeURIComponent(route.revisionId)}` : ""}`;
    }
    case "details": {
      const base = `#/projects/${encodeURIComponent(route.projectId)}`;
      return `${base}${route.revisionId ? `/revisions/${encodeURIComponent(route.revisionId)}` : ""}/details/${route.artifact}`;
    }
  }
}

export function navigate(route: Route): void {
  window.location.hash = href(route);
}

export function useRoute(): Route {
  const [route, setRoute] = useState(() => parseRoute(window.location.hash));
  useEffect(() => {
    const onChange = () => setRoute(parseRoute(window.location.hash));
    window.addEventListener("hashchange", onChange);
    return () => window.removeEventListener("hashchange", onChange);
  }, []);
  return route;
}
