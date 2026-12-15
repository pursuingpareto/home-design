/**
 * The site dialog (UI-006 §5.2–§5.4; D173, D174): the disclosure first, then the map (on Show the map), the
 * place search, and typed coordinates. Nothing is sent to the site route until Use this spot; no tile is
 * requested until the map is shown. The pin's coordinates live in this component's state only (§5.6).
 */

import { lazy, Suspense, useEffect, useMemo, useState, type FormEvent } from "react";

import { ApiError, type Api } from "../api/client";
import type { ErrorDetail, Site, SiteLookupStatus } from "../api/types";
import { ErrorNotice } from "../app/ErrorNotice";
import { describeDetail } from "../workspace/commands";
import type { MapConfig } from "./mapConfig";
import type { LatLng, MapViewProps } from "./mapView";
import { createPlaceSearch, type PlaceResult, type PlaceSearch } from "./placeSearch";
import { disclosure, waitText } from "./siteText";

const LeafletMap = lazy(() => import("./LeafletMap"));

const SHOWN_KEY = (projectId: string) => `homedesign.siteMapShown.${projectId}`;

function mapShownBefore(projectId: string): boolean {
  try {
    return sessionStorage.getItem(SHOWN_KEY(projectId)) === "1";
  } catch {
    return false;
  }
}

function rememberMapShown(projectId: string): void {
  try {
    sessionStorage.setItem(SHOWN_KEY(projectId), "1"); // a flag only: never a coordinate (§5.6)
  } catch {
    // ignore: the step shows again
  }
}

let sharedSearch: { config: MapConfig; search: PlaceSearch | null } | null = null;
/** One search per configuration for the page's life, so its cache and its rate limit span dialog openings. */
function searchFor(config: MapConfig): PlaceSearch | null {
  if (!sharedSearch || sharedSearch.config !== config) sharedSearch = { config, search: createPlaceSearch(config) };
  return sharedSearch.search;
}

export function Disclosure({ status, config }: { status: SiteLookupStatus | null; config: MapConfig }) {
  const text = disclosure(status, config);
  return (
    <div className="disclosure" data-testid="site-disclosure">
      <p>
        <strong>Your site stays private.</strong> {text.site}
      </p>
      {text.map && (
        <p>
          <strong>{config.tilesUrl ? "The map" : "The search"}</strong> {text.map.replace(/^The (map|search) /, "")}
        </p>
      )}
    </div>
  );
}

function parseCoordinate(text: string): number | null {
  if (text.trim() === "") return null;
  const value = Number(text.trim());
  return Number.isFinite(value) ? value : null;
}

export type SiteSetOutcome = { kind: "saved"; site: Site } | { kind: "check" };

export function SiteDialog({
  api,
  projectId,
  site,
  status,
  config,
  search: searchOverride,
  onSaved,
  onClose,
  onUnhandled,
}: {
  api: Api;
  projectId: string;
  site: Site | null;
  status: SiteLookupStatus | null;
  config: MapConfig;
  /** Tests inject a search; otherwise one is built from the configuration. */
  search?: PlaceSearch | null;
  onSaved: (site: Site) => void;
  onClose: () => void;
  /** 401 and 404 (`Workspace.onError`). */
  onUnhandled: (error: unknown) => void;
}) {
  const mapOn = config.tilesUrl !== null;
  const search = searchOverride !== undefined ? searchOverride : searchFor(config);
  const [mapShown, setMapShown] = useState(() => mapOn && mapShownBefore(projectId));
  const [pin, setPin] = useState<LatLng | null>(() => (site ? { latitude: site.latitude, longitude: site.longitude } : null));
  const [focus, setFocus] = useState<MapViewProps["focus"]>(null);
  const [typed, setTyped] = useState({ latitude: "", longitude: "" });
  const [showTyped, setShowTyped] = useState(!mapOn);
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<PlaceResult[] | null>(null);
  const [searchError, setSearchError] = useState<string | null>(null);
  const [searching, setSearching] = useState(false);
  const [saving, setSaving] = useState(false);
  const [elapsed, setElapsed] = useState(0);
  const [error, setError] = useState<unknown>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [lockedUntil, setLockedUntil] = useState<number | null>(null);
  const [now, setNow] = useState(() => Date.now());

  useEffect(() => {
    if (!saving) return;
    setElapsed(0);
    const started = Date.now();
    const timer = setInterval(() => setElapsed(Math.floor((Date.now() - started) / 1000)), 1000);
    return () => clearInterval(timer);
  }, [saving]);
  useEffect(() => {
    if (lockedUntil === null) return;
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [lockedUntil]);
  const locked = lockedUntil !== null && now < lockedUntil;

  const showMap = () => {
    rememberMapShown(projectId);
    setMapShown(true);
  };

  // Typed coordinates set the pin exactly as typed (§5.2), so they are sent as typed.
  const setTypedField = (field: "latitude" | "longitude", value: string) => {
    const next = { ...typed, [field]: value };
    setTyped(next);
    const latitude = parseCoordinate(next.latitude);
    const longitude = parseCoordinate(next.longitude);
    if (latitude !== null && longitude !== null) setPin({ latitude, longitude });
  };

  async function runSearch(event: FormEvent) {
    event.preventDefault();
    if (!search || query.trim() === "") return;
    setSearching(true);
    setSearchError(null);
    try {
      setResults(await search.search(query));
    } catch {
      setSearchError("The search failed. Try again, or move the map yourself.");
    } finally {
      setSearching(false);
    }
  }

  async function useSpot() {
    if (!pin) return;
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      const result = await api.setSite(projectId, { latitude: pin.latitude, longitude: pin.longitude });
      onSaved(result.site);
    } catch (e) {
      setError(e);
      if (e instanceof ApiError && e.status === 429) setLockedUntil(Date.now() + (e.retryAfterSeconds ?? 60) * 1000);
      if (e instanceof ApiError && (e.status === 401 || e.status === 404)) onUnhandled(e);
    } finally {
      setSaving(false);
    }
  }

  async function checkAgain() {
    setError(null);
    try {
      const stored = await api.getSite(projectId);
      if (stored) onSaved(stored);
      else setNotice("No site is stored. You can use this spot again.");
    } catch (e) {
      setError(e);
    }
  }

  const apiError = error instanceof ApiError ? error : null;
  const fieldDetails = useMemo(() => {
    const byField: Record<"latitude" | "longitude", ErrorDetail[]> = { latitude: [], longitude: [] };
    if (apiError?.code === "VALIDATION_FAILED") for (const d of apiError.details) if (d.path === "latitude" || d.path === "longitude") byField[d.path].push(d);
    return byField;
  }, [apiError]);

  let errorBlock = null;
  if (apiError?.isNetwork) {
    errorBlock = (
      <div className="error" role="alert">
        <p>Could not reach the server. The site may or may not have been saved.</p>
        <button type="button" onClick={() => void checkAgain()}>
          Check again
        </button>
      </div>
    );
  } else if (apiError?.status === 429) {
    errorBlock = (
      <p className="error" role="alert" data-testid="site-limited">
        You have reached the limit of {status?.lookups_per_hour ?? "the"} site lookups per hour. The previous site is kept. Try again in {waitText(apiError.retryAfterSeconds)}.
      </p>
    );
  } else if (apiError && apiError.code !== "VALIDATION_FAILED" && apiError.status !== 401 && apiError.status !== 404) {
    errorBlock = <ErrorNotice error={error} />;
  } else if (error && !apiError) {
    errorBlock = <ErrorNotice error={error} />;
  }

  return (
    <div className="dialog site-dialog" role="dialog" aria-modal="true" aria-labelledby="site-dialog-heading" data-testid="site-dialog" data-map={mapOn ? "on" : "off"} data-search={search ? "on" : "off"}>
      <h2 id="site-dialog-heading">{site ? "Change the site" : "Set the site"}</h2>
      {mapShown ? (
        <details className="disclosure-collapsed">
          <summary>What is sent where?</summary>
          <Disclosure status={status} config={config} />
        </details>
      ) : (
        <Disclosure status={status} config={config} />
      )}
      {mapOn && !mapShown && (
        <div className="actions">
          <button type="button" onClick={showMap}>
            Show the map
          </button>
        </div>
      )}
      {mapShown && (
        <>
          {search && (
            <form className="place-search" onSubmit={(e) => void runSearch(e)} role="search">
              <label htmlFor="site-search">Search for a town or road near the house; you do not need your street address.</label>
              <div className="row">
                <input id="site-search" type="search" value={query} onChange={(e) => setQuery(e.target.value)} autoComplete="off" />
                <button type="submit" disabled={searching || query.trim() === ""}>
                  {searching ? "Searching…" : "Search"}
                </button>
              </div>
              {searchError && <p className="field-error">{searchError}</p>}
              {results && results.length === 0 && <p className="hint">No places found.</p>}
              {results && results.length > 0 && (
                <ul className="place-results" data-testid="place-results">
                  {results.map((r, i) => (
                    <li key={`${i}:${r.name}`}>
                      <button type="button" className="link" onClick={() => setFocus({ latitude: r.latitude, longitude: r.longitude, zoom: 15, key: Date.now() })}>
                        {r.name}
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </form>
          )}
          <p className="hint">Click the map or drag the pin to the house's spot.</p>
          <Suspense fallback={<p>Loading the map…</p>}>
            <LeafletMap config={config} pin={pin} focus={focus} onPick={setPin} />
          </Suspense>
        </>
      )}
      {mapOn && (
        <button type="button" className="link" aria-expanded={showTyped} onClick={() => setShowTyped((v) => !v)}>
          Enter coordinates instead
        </button>
      )}
      {showTyped && (
        <fieldset className="typed-coordinates">
          <legend>Coordinates (decimal degrees)</legend>
          {(["latitude", "longitude"] as const).map((field) => (
            <div className="field" key={field}>
              <label htmlFor={`site-${field}`}>{field === "latitude" ? "Latitude (−90 to 90)" : "Longitude (−180 to 180)"}</label>
              <input id={`site-${field}`} name={field} inputMode="decimal" value={typed[field]} onChange={(e) => setTypedField(field, e.target.value)} autoComplete="off" />
              {fieldDetails[field].map((d, i) => (
                <p className="field-error" key={i}>
                  {apiError?.message && fieldDetails[field].length === 1 ? `${apiError.message} ` : ""}
                  {describeDetail(d)}
                </p>
              ))}
            </div>
          ))}
        </fieldset>
      )}
      {saving && (
        <p role="status" data-testid="site-waiting">
          Looking up the snow load and elevation… {elapsed} s
        </p>
      )}
      {errorBlock}
      {notice && <p className="notice">{notice}</p>}
      <div className="actions">
        <button type="button" onClick={() => void useSpot()} disabled={!pin || saving || locked}>
          Use this spot
        </button>
        <button type="button" onClick={onClose} disabled={saving}>
          Cancel
        </button>
      </div>
    </div>
  );
}
