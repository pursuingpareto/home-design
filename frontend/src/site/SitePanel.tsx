/**
 * The site panel (UI-006 §5.1, §5.5): whether the project has a site, its snow load and elevation in words,
 * and Set / Change / Remove / Try again on the head. The coordinates appear only under Show location and in
 * the map dialog, never in a URL, storage, or the console (§5.6).
 */

import { useCallback, useEffect, useState } from "react";

import { ApiError, type Api } from "../api/client";
import type { Site, SiteLookupStatus } from "../api/types";
import { ErrorNotice } from "../app/ErrorNotice";
import { MAP_CONFIG, type MapConfig } from "./mapConfig";
import type { PlaceSearch } from "./placeSearch";
import { SiteDialog } from "./SiteDialog";
import { coordinateText, elevationLine, snowLine, waitText } from "./siteText";

const TEST_VALUES = <span className="badge test-values"> Test values, not real data</span>;

export function SitePanel({
  api,
  projectId,
  editable,
  historical,
  onChanged,
  onError,
  config = MAP_CONFIG,
  search,
}: {
  api: Api;
  projectId: string;
  /** The head route: Set, Change, Remove, and Try again (§5.1). */
  editable: boolean;
  /** A historical revision: the current site read-only, with a note. */
  historical: boolean;
  /** After a set or delete: re-read the manifest and the checks only (§11). */
  onChanged: () => void;
  onError: (error: unknown) => void;
  config?: MapConfig;
  search?: PlaceSearch | null;
}) {
  const [site, setSite] = useState<Site | null | undefined>(undefined);
  const [status, setStatus] = useState<SiteLookupStatus | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [dialog, setDialog] = useState(false);
  const [confirmRemove, setConfirmRemove] = useState(false);
  const [busy, setBusy] = useState<"retry" | "remove" | null>(null);

  const fail = useCallback(
    (e: unknown) => {
      setError(e);
      onError(e);
    },
    [onError],
  );

  useEffect(() => {
    api.getSite(projectId).then(setSite, fail);
    api.siteLookupStatus().then(setStatus, () => setStatus(null));
  }, [api, projectId, fail]);

  const saved = (next: Site) => {
    setSite(next);
    setDialog(false);
    setError(null);
    onChanged();
  };

  // D143: Try again is the same set; never retried automatically (D145).
  async function tryAgain() {
    if (!site) return;
    setBusy("retry");
    setError(null);
    try {
      saved((await api.setSite(projectId, { latitude: site.latitude, longitude: site.longitude })).site);
    } catch (e) {
      fail(e);
    } finally {
      setBusy(null);
    }
  }

  async function remove() {
    setBusy("remove");
    setError(null);
    try {
      await api.deleteSite(projectId);
      setSite(null);
      setConfirmRemove(false);
      onChanged();
    } catch (e) {
      fail(e);
    } finally {
      setBusy(null);
    }
  }

  const snow = site ? snowLine(site.snow) : null;
  const limited = error instanceof ApiError && error.status === 429;
  return (
    <section
      className="site-panel"
      aria-labelledby="site-heading"
      data-testid="site-panel"
      data-site={site === undefined ? "loading" : site ? "set" : "none"}
      data-snow-status={site?.snow.status ?? ""}
      data-snow-reason={site?.snow.reason ?? ""}
    >
      <h2 id="site-heading">Site</h2>
      {site === undefined ? (
        !error && <p>Loading…</p>
      ) : site === null ? (
        <p>No site set. The snow load depends on where the house is, so some members say Missing information.</p>
      ) : (
        <>
          <p data-testid="site-snow">
            {snow?.text}
            {site.snow.source.test_values && TEST_VALUES}
          </p>
          <p data-testid="site-elevation">
            {elevationLine(site.elevation)}
            {site.elevation.status === "found" && site.elevation.source.test_values && TEST_VALUES}
          </p>
          <details className="location">
            <summary>Show location</summary>
            <p>Location: {coordinateText(site)}</p>
          </details>
        </>
      )}
      {historical && site !== undefined && <p className="hint">The checks below used the site values recorded with them.</p>}
      {busy === "retry" && <p role="status">Looking up the snow load and elevation…</p>}
      {limited ? (
        <p className="error" role="alert">
          You have reached the limit of {status?.lookups_per_hour ?? "the"} site lookups per hour. The previous site is kept. Try again in{" "}
          {waitText((error as ApiError).retryAfterSeconds)}.
        </p>
      ) : (
        <ErrorNotice error={error instanceof ApiError && (error.status === 401 || error.status === 404) ? null : error} />
      )}
      {editable && site !== undefined && (
        <div className="actions">
          {site === null ? (
            <button type="button" onClick={() => setDialog(true)}>
              Set the site
            </button>
          ) : (
            <>
              {snow?.retry && (
                <button type="button" onClick={() => void tryAgain()} disabled={busy !== null}>
                  Try again
                </button>
              )}
              <button type="button" onClick={() => setDialog(true)} disabled={busy !== null}>
                Change
              </button>
              <button type="button" onClick={() => setConfirmRemove(true)} disabled={busy !== null}>
                Remove
              </button>
            </>
          )}
        </div>
      )}
      {confirmRemove && (
        <div className="dialog" role="alertdialog" aria-modal="true" aria-labelledby="remove-site-heading" data-testid="remove-site-dialog">
          <h2 id="remove-site-heading">Remove the site?</h2>
          <p>
            Remove the site? Its location is deleted from this project. The checks will say Missing information for members that carry the roof until you set it again.
          </p>
          <div className="actions">
            <button type="button" onClick={() => void remove()} disabled={busy !== null}>
              Remove
            </button>
            <button type="button" onClick={() => setConfirmRemove(false)} disabled={busy !== null}>
              Cancel
            </button>
          </div>
        </div>
      )}
      {dialog && (
        <SiteDialog
          api={api}
          projectId={projectId}
          site={site ?? null}
          status={status}
          config={config}
          search={search}
          onSaved={saved}
          onClose={() => setDialog(false)}
          onUnhandled={onError}
        />
      )}
    </section>
  );
}
