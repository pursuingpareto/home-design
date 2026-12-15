/**
 * Hash routes: #/sign-in, #/projects, #/projects/<id>, #/projects/<id>/revisions/<rev>, and
 * #/projects/<id>/proposals/<pid> (the head with that proposal's card open; UI-005 §10), and the
 * printable detailed pages #/projects/<id>[/revisions/<rev>]/details/{checks|cost|carbon} (UI-006 §12).
 * UI-007 §13 adds the comparison (#/projects/<id>/compare), the workspace on an alternative
 * (#/projects/<id>/alternatives/<aid>), an alternative's detailed pages
 * (#/projects/<id>/alternatives/<aid>/versions/<v>/details/{checks|cost|carbon}), and What's missing
 * (#/projects/<id>[/revisions/<rev>]/details/readiness).
 */

import { useEffect, useState } from "react";

export type Route =
  | { name: "sign-in" }
  | { name: "projects" }
  | { name: "workspace"; projectId: string; revisionId: string | null; proposalId?: string | null }
  | { name: "details"; projectId: string; revisionId: string | null; artifact: DetailsArtifact }
  | { name: "compare"; projectId: string }
  | { name: "alternative"; projectId: string; alternativeId: string }
  | { name: "alternative-details"; projectId: string; alternativeId: string; version: number; artifact: DetailsArtifact }
  | { name: "readiness"; projectId: string; revisionId: string | null };

/** The detailed pages (UI-006 §12; D174). */
export type DetailsArtifact = "checks" | "cost" | "carbon";
const DETAILS: readonly string[] = ["checks", "cost", "carbon"];

export function parseRoute(hash: string): Route {
  const parts = hash.replace(/^#\/?/, "").split("/").filter(Boolean).map(decodeURIComponent);
  if (parts[0] === "projects" && parts[1]) {
    if (parts[2] === "compare" && parts.length === 3) return { name: "compare", projectId: parts[1] };
    if (parts[2] === "alternatives" && parts[3]) {
      const version = Number(parts[5]);
      if (parts[4] === "versions" && Number.isSafeInteger(version) && version >= 1 && parts[6] === "details" && DETAILS.includes(parts[7] ?? ""))
        return { name: "alternative-details", projectId: parts[1], alternativeId: parts[3], version, artifact: parts[7] as DetailsArtifact };
      return { name: "alternative", projectId: parts[1], alternativeId: parts[3] };
    }
    if (parts[2] === "details" && parts[3] === "readiness") return { name: "readiness", projectId: parts[1], revisionId: null };
    if (parts[2] === "revisions" && parts[3] && parts[4] === "details" && parts[5] === "readiness") return { name: "readiness", projectId: parts[1], revisionId: parts[3] };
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
    case "compare":
      return `#/projects/${encodeURIComponent(route.projectId)}/compare`;
    case "alternative":
      return `#/projects/${encodeURIComponent(route.projectId)}/alternatives/${encodeURIComponent(route.alternativeId)}`;
    case "alternative-details":
      return `#/projects/${encodeURIComponent(route.projectId)}/alternatives/${encodeURIComponent(route.alternativeId)}/versions/${route.version}/details/${route.artifact}`;
    case "readiness": {
      const base = `#/projects/${encodeURIComponent(route.projectId)}`;
      return `${base}${route.revisionId ? `/revisions/${encodeURIComponent(route.revisionId)}` : ""}/details/readiness`;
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
