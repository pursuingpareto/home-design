/**
 * UI-006 §18, Vitest tests 1–13 and 15, against the captured fixture (stand-in site lookup, test tables) through
 * the fake API and the real client, with the map stub in place of Leaflet (§5.2). One `describe` per test number
 * (§15, for TEST-005's traceability).
 */

import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { Api } from "../src/api/client";
import type { SiteLookupStatus, StoredPriceBook } from "../src/api/types";
import { AppContext } from "../src/app/context";
import { href, parseRoute, useRoute } from "../src/app/routing";
import { DetailsPage } from "../src/details/DetailsPage";
import { buildCarbonBook, CarbonEditor, initialCarbonForm } from "../src/estimates/CarbonEditor";
import { CarbonSummary } from "../src/estimates/CarbonSummary";
import { CostSummary } from "../src/estimates/CostSummary";
import { buildPriceBook, initialForm, parsePercent, PriceEditor, type PriceForm } from "../src/estimates/PriceEditor";
import { rangeResult } from "../src/estimates/range";
import { readMapConfig } from "../src/site/mapConfig";
import { createPlaceSearch } from "../src/site/placeSearch";
import { Disclosure } from "../src/site/SiteDialog";
import { SitePanel } from "../src/site/SitePanel";
import { carbonRangeDetail, carbonRangeSummary, factorText, parseKgToGrams } from "../src/units/carbon";
import type { UnitSystem } from "../src/units/length";
import { convert, formatQuantity, KN_M_PER_LB_FT, KNM_PER_LB_FT, KPA_PER_PSF, MPA_PER_PSI, NEWTONS_PER_POUND } from "../src/units/loads";
import { Workspace } from "../src/workspace/Workspace";
import { fakeApi, type Call } from "./fakeApi";
import { fixture } from "./fixtures";
import { stub } from "./mapStub";

vi.mock("../src/site/LeafletMap", async () => {
  const { MapStub } = await import("./mapStub");
  return { default: MapStub, LeafletMap: MapStub };
});
// The map and search on, pointing at hosts that exist nowhere (§5.2): Vitest makes no external request.
const MAP_ON = readMapConfig({
  VITE_MAP_TILES_URL: "https://tiles.invalid/{z}/{x}/{y}.png",
  VITE_MAP_ATTRIBUTION: "© Test tiles",
  VITE_PLACE_SEARCH: "nominatim",
  VITE_PLACE_SEARCH_URL: "https://search.invalid/search",
});
const MAP_OFF = readMapConfig({});
vi.mock("../src/site/mapConfig", async (importOriginal) => {
  const original = await importOriginal<typeof import("../src/site/mapConfig")>();
  return {
    ...original,
    MAP_CONFIG: original.readMapConfig({
      VITE_MAP_TILES_URL: "https://tiles.invalid/{z}/{x}/{y}.png",
      VITE_MAP_ATTRIBUTION: "© Test tiles",
      VITE_PLACE_SEARCH: "nominatim",
      VITE_PLACE_SEARCH_URL: "https://search.invalid/search",
    }),
  };
});

const projectId = fixture.project.project_id;
const base = `/api/v1/projects/${projectId}`;
type Reply = { status: number; body: unknown; headers?: Record<string, string> };
type Override = (call: Call) => Reply | undefined | Promise<Reply | undefined>;
const ok = (body: unknown, status = 200): Reply => ({ status, body });
const isGet = (call: Call, path: string) => call.method === "GET" && call.path.split("?")[0] === path;
const site = fixture.site_found.site;

beforeEach(() => {
  localStorage.clear();
  sessionStorage.clear();
  window.location.hash = "";
  stub.mounted = 0;
  stub.next = { latitude: 44.2622, longitude: -72.5809 };
});
afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.restoreAllMocks();
  window.location.hash = "";
});

function Harness() {
  const route = useRoute();
  if (route.name === "details") return <DetailsPage projectId={route.projectId} revisionId={route.revisionId} artifact={route.artifact} />;
  if (route.name !== "workspace") return null;
  return <Workspace key={`${route.projectId}/${route.revisionId ?? "head"}`} projectId={route.projectId} revisionId={route.revisionId} proposalId={route.proposalId ?? null} />;
}

function renderApp({ override, units = "imperial", hash }: { override?: Override; units?: UnitSystem; hash?: string } = {}) {
  window.location.hash = hash ?? href({ name: "workspace", projectId, revisionId: null });
  const { api, calls } = fakeApi(override);
  const view = render(
    <AppContext.Provider value={{ api, units, setUnits: () => {}, signOut: () => {} }}>
      <Harness />
    </AppContext.Provider>,
  );
  return { calls, api, view };
}

function renderPanel({ override, config = MAP_ON, editable = true, historical = false, search }: { override?: Override; config?: typeof MAP_ON; editable?: boolean; historical?: boolean; search?: Parameters<typeof SitePanel>[0]["search"] } = {}) {
  const { api, calls } = fakeApi(override);
  const onChanged = vi.fn();
  render(<SitePanel api={api} projectId={projectId} editable={editable} historical={historical} onChanged={onChanged} onError={() => {}} config={config} search={search} />);
  return { calls, onChanged, api };
}

/** A GET of the site answering with this site. */
const withSite =
  (value: unknown): Override =>
  (call) =>
    isGet(call, `${base}/site`) ? ok({ site: value }) : undefined;

describe("UI-006 test 1: site panel states (AC4-01)", () => {
  it("says no site, with Set the site", async () => {
    renderPanel();
    const panel = await screen.findByTestId("site-panel");
    await waitFor(() => expect(panel).toHaveAttribute("data-site", "none"));
    expect(panel).toHaveTextContent("No site set. The snow load depends on where the house is, so some members say Missing information.");
    expect(within(panel).getByRole("button", { name: "Set the site" })).toBeInTheDocument();
  });

  it("shows a found snow load as reported with kPa, the elevation, test values, and the location only under Show location", async () => {
    renderPanel({ override: withSite(site) });
    const panel = await screen.findByTestId("site-panel");
    await waitFor(() => expect(panel).toHaveAttribute("data-site", "set"));
    expect(panel).toHaveAttribute("data-snow-status", "found");
    expect(screen.getByTestId("site-snow")).toHaveTextContent("Ground snow load: 50 psf (2.39 kPa) (ASCE 7-22, Risk Category II), looked up 2026-11-19. Test values, not real data");
    expect(screen.getByTestId("site-elevation")).toHaveTextContent("Elevation: 150 m (492 ft). Test values, not real data");
    const location = panel.querySelector("details.location")!;
    expect(location).not.toHaveAttribute("open");
    expect(location).toHaveTextContent("Location: 44.26220, -72.58090");
    expect(within(panel).queryByRole("button", { name: "Try again" })).toBeNull();
    expect(within(panel).getByRole("button", { name: "Change" })).toBeInTheDocument();
  });

  it("words a case study and Alaska, with no Try again", async () => {
    renderPanel({ override: withSite(fixture.site_case_study.site) });
    expect(await screen.findByTestId("site-snow")).toHaveTextContent("This site needs a site-specific snow study, so members that carry the roof are not checked.");
    expect(screen.queryByRole("button", { name: "Try again" })).toBeNull();
    cleanup();
    renderPanel({ override: withSite(fixture.site_alaska.site) });
    expect(await screen.findByTestId("site-snow")).toHaveTextContent("Alaska's local snow values are not supported, so members that carry the roof are not checked.");
    expect(screen.getByTestId("site-panel")).toHaveAttribute("data-snow-reason", "alaska_local_values");
  });

  it("says not configured with no Try again", async () => {
    renderPanel({ override: withSite(fixture.site_not_configured.site) });
    expect(await screen.findByTestId("site-snow")).toHaveTextContent("Snow load not available: the snow-load lookup is not set up on this server.");
    expect(screen.getByTestId("site-elevation")).toHaveTextContent("Elevation not available (the elevation lookup is not set up on this server).");
    expect(screen.queryByRole("button", { name: "Try again" })).toBeNull();
  });

  it("offers Try again for a failed lookup, which sends the same set (D143)", async () => {
    const failed = fixture.site_service_failed.site;
    const { calls, onChanged } = renderPanel({
      override: (call) => (call.method === "PUT" && call.path === `${base}/site` ? ok(fixture.site_found) : withSite(failed)(call)),
    });
    expect(await screen.findByTestId("site-snow")).toHaveTextContent("Snow load not available: the lookup failed.");
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    await waitFor(() => expect(onChanged).toHaveBeenCalledTimes(1));
    const puts = calls.filter((c) => c.method === "PUT");
    expect(puts).toHaveLength(1);
    expect(puts[0]!.body).toEqual({ latitude: failed.latitude, longitude: failed.longitude });
  });

  it("is read-only on a historical revision, with the note", async () => {
    renderPanel({ override: withSite(site), editable: false, historical: true });
    expect(await screen.findByTestId("site-snow")).toBeInTheDocument();
    expect(screen.getByTestId("site-panel")).toHaveTextContent("The checks below used the site values recorded with them.");
    expect(screen.queryByRole("button", { name: /Change|Remove|Set the site/ })).toBeNull();
  });
});

describe("UI-006 test 2: the disclosure", () => {
  const status = (snow: Partial<SiteLookupStatus["snow"]>, elevation: Partial<SiteLookupStatus["elevation"]>): SiteLookupStatus => ({
    ...fixture.site_lookup_standin,
    snow: { ...fixture.site_lookup_standin.snow, ...snow },
    elevation: { ...fixture.site_lookup_standin.elevation, ...elevation },
  });

  it("says Test values with the stand-ins, and names the map and search providers from the configuration", () => {
    render(<Disclosure status={fixture.site_lookup_standin} config={MAP_ON} />);
    const text = screen.getByTestId("site-disclosure");
    expect(text).toHaveTextContent("Your site stays private. It is stored only with this project, never in the design, its history, or anything you share, and you can remove it. Test values, not real data: the location is not sent anywhere.");
    expect(text).toHaveTextContent("The map is shown by Test tiles, which sees the areas you view. The search sends what you type to search.invalid. Neither receives the pin's position from this product.");
  });

  it("names the services from the status route, and leaves out a none service's clause", () => {
    const live = status({ provider: "asce-hazard-tool", provider_name: "ASCE Hazard Tool", test_values: false }, { provider: "usgs-epqs", provider_name: "USGS Elevation Point Query Service", test_values: false });
    render(<Disclosure status={live} config={MAP_OFF} />);
    expect(screen.getByTestId("site-disclosure")).toHaveTextContent(
      "When you set it, its coordinates are sent once to ASCE Hazard Tool, for the snow load, and to USGS Elevation Point Query Service, for the elevation.",
    );
    expect(screen.getByTestId("site-disclosure")).not.toHaveTextContent("The map");
    cleanup();
    const noSnow = status({ available: false, provider: null, provider_name: null, test_values: false }, { provider: "usgs-epqs", provider_name: "USGS Elevation Point Query Service", test_values: false });
    render(<Disclosure status={noSnow} config={MAP_OFF} />);
    expect(screen.getByTestId("site-disclosure")).toHaveTextContent("its coordinates are sent once to USGS Elevation Point Query Service, for the elevation.");
    expect(screen.getByTestId("site-disclosure")).not.toHaveTextContent("snow load");
  });

  it("is shown before any tile is requested: the map loads only on Show the map, once per session per project", async () => {
    renderPanel();
    await userEvent.click(await screen.findByRole("button", { name: "Set the site" }));
    const dialog = screen.getByTestId("site-dialog");
    expect(dialog).toHaveAttribute("data-map", "on");
    expect(dialog).toHaveAttribute("data-search", "on");
    expect(within(dialog).getByTestId("site-disclosure")).toBeVisible();
    expect(screen.queryByTestId("map-stub")).toBeNull();
    expect(stub.mounted).toBe(0);
    await userEvent.click(within(dialog).getByRole("button", { name: "Show the map" }));
    expect(await screen.findByTestId("map-stub")).toBeInTheDocument();
    await userEvent.click(within(dialog).getByRole("button", { name: "Cancel" }));
    await userEvent.click(screen.getByRole("button", { name: "Set the site" }));
    // Next time the dialog opens on the map, with the disclosure under What is sent where?
    expect(await screen.findByTestId("map-stub")).toBeInTheDocument();
    expect(screen.getByText("What is sent where?")).toBeInTheDocument();
  });

  it("with the map off, offers typed coordinates only", async () => {
    renderPanel({ config: MAP_OFF });
    await userEvent.click(await screen.findByRole("button", { name: "Set the site" }));
    const dialog = screen.getByTestId("site-dialog");
    expect(dialog).toHaveAttribute("data-map", "off");
    expect(dialog).toHaveAttribute("data-search", "off");
    expect(within(dialog).queryByRole("button", { name: "Show the map" })).toBeNull();
    expect(within(dialog).getByLabelText("Latitude (−90 to 90)")).toBeInTheDocument();
    expect(within(dialog).getByTestId("site-disclosure")).not.toHaveTextContent("The map");
  });
});

/** Opens the dialog on the map and drops the pin at `point`. */
async function dropPin(point: { latitude: number; longitude: number }) {
  await userEvent.click(await screen.findByRole("button", { name: "Set the site" }));
  await userEvent.click(screen.getByRole("button", { name: "Show the map" }));
  const use = screen.getByRole("button", { name: "Use this spot" });
  expect(use).toBeDisabled(); // until the pin is placed
  stub.next = point;
  await userEvent.click(await screen.findByRole("button", { name: "Drop the pin" }));
  return use;
}

describe("UI-006 test 3: setting the site", () => {
  it("sends the pin unrounded, shows the waiting line, and on 200 closes and re-reads only the manifest and the checks", async () => {
    let release: (r: Reply) => void = () => {};
    const { calls } = renderApp({
      override: (call) => (call.method === "PUT" && call.path === `${base}/site` ? new Promise<Reply>((resolve) => (release = resolve)) : undefined),
    });
    await screen.findByTestId("views-paired");
    await waitFor(() => expect(screen.getByTestId("structure-summary")).toHaveAttribute("data-status", "CURRENT"));
    const point = { latitude: 44.262212345678, longitude: -72.580912345678 };
    const use = await dropPin(point);
    const before = calls.length;
    await userEvent.click(use);
    expect(await screen.findByTestId("site-waiting")).toHaveTextContent(/^Looking up the snow load and elevation… \d+ s$/);
    release(ok(fixture.site_found));
    await waitFor(() => expect(screen.queryByTestId("site-dialog")).toBeNull());
    expect(calls.find((c) => c.method === "PUT")!.body).toEqual(point); // JavaScript numbers, unrounded (§5.4)
    await waitFor(() => expect(calls.slice(before).some((c) => isGet(c, `${base}/artifacts/structural_checks`))).toBe(true));
    const after = calls.slice(before).filter((c) => c.method === "GET").map((c) => c.path.split("?")[0]);
    expect(after.sort()).toEqual([`${base}/artifacts`, `${base}/artifacts/structural_checks`]);
    expect(screen.getByTestId("site-panel")).toHaveAttribute("data-site", "set");
  });

  it("on 429 shows the limit and the minutes, keeps the old site, and disables Use this spot", async () => {
    const limited = fixture.site_429;
    renderPanel({ override: (call) => (call.method === "PUT" ? { status: 429, body: limited.body, headers: { "retry-after": limited.retry_after! } } : withSite(site)(call)) });
    await userEvent.click(await screen.findByRole("button", { name: "Change" }));
    await userEvent.click(screen.getByRole("button", { name: "Show the map" }));
    const use = screen.getByRole("button", { name: "Use this spot" });
    await userEvent.click(use);
    expect(await screen.findByTestId("site-limited")).toHaveTextContent("You have reached the limit of 1000 site lookups per hour. The previous site is kept. Try again in 60 minutes.");
    expect(use).toBeDisabled();
    expect(screen.getByTestId("site-panel")).toHaveAttribute("data-site", "set");
  });

  it("on 422 shows the detail under the typed coordinate", async () => {
    renderPanel({ override: (call) => (call.method === "PUT" ? { status: 422, body: fixture.site_422.body } : undefined) });
    await userEvent.click(await screen.findByRole("button", { name: "Set the site" }));
    await userEvent.click(screen.getByRole("button", { name: "Enter coordinates instead" }));
    await userEvent.type(screen.getByLabelText("Latitude (−90 to 90)"), "44.5");
    await userEvent.type(screen.getByLabelText("Longitude (−180 to 180)"), "-72.25");
    await userEvent.click(screen.getByRole("button", { name: "Use this spot" }));
    const field = screen.getByLabelText("Longitude (−180 to 180)").closest(".field")!;
    expect(await within(field as HTMLElement).findByText(/WRONG_TYPE/)).toBeInTheDocument();
  });

  it("on a network failure offers Check again, which reads the site, and sends no second PUT", async () => {
    let stored: unknown = null;
    const { calls } = renderPanel({
      override: (call) => {
        if (call.method === "PUT") {
          stored = fixture.site_found.site; // it reached the server, but the reply was lost
          return { status: 0, body: null };
        }
        if (isGet(call, `${base}/site`)) return ok({ site: stored });
        return undefined;
      },
    });
    await dropPin({ latitude: 44.2622, longitude: -72.5809 });
    await userEvent.click(screen.getByRole("button", { name: "Use this spot" }));
    expect(await screen.findByText("Could not reach the server. The site may or may not have been saved.")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Check again" }));
    await waitFor(() => expect(screen.queryByTestId("site-dialog")).toBeNull());
    expect(screen.getByTestId("site-panel")).toHaveAttribute("data-site", "set");
    expect(calls.filter((c) => c.method === "PUT")).toHaveLength(1);
  });
});

describe("UI-006 test 4: the place search", () => {
  function searchWith() {
    const requests: string[] = [];
    const sleeps: number[] = [];
    let now = 10_000;
    const search = createPlaceSearch(MAP_ON, {
      fetch: (async (url: string) => {
        requests.push(url);
        return new Response(JSON.stringify([{ display_name: `Montpelier, ${requests.length}`, lat: "44.26", lon: "-72.57" }]), { status: 200 });
      }) as unknown as typeof fetch,
      now: () => now,
      sleep: async (ms) => {
        sleeps.push(ms);
        now += ms;
      },
    })!;
    return { search, requests, sleeps, advance: (ms: number) => (now += ms) };
  }

  it("sends nothing while typing, one request per submit, and only the text", async () => {
    const { search, requests } = searchWith();
    renderPanel({ search });
    await userEvent.click(await screen.findByRole("button", { name: "Set the site" }));
    await userEvent.click(screen.getByRole("button", { name: "Show the map" }));
    const box = screen.getByLabelText("Search for a town or road near the house; you do not need your street address.");
    await userEvent.type(box, "Montpelier");
    expect(requests).toHaveLength(0);
    await userEvent.type(box, "{Enter}");
    expect(await screen.findByRole("button", { name: "Montpelier, 1" })).toBeInTheDocument();
    expect(requests).toHaveLength(1);
    const url = new URL(requests[0]!);
    expect(url.host).toBe("search.invalid");
    expect([...url.searchParams.keys()].sort()).toEqual(["format", "limit", "q"]);
    expect(url.searchParams.get("q")).toBe("Montpelier");
    // Choosing a result moves the view; the pin stays unplaced.
    await userEvent.click(screen.getByRole("button", { name: "Montpelier, 1" }));
    expect(stub.lastFocus).toMatchObject({ latitude: 44.26, longitude: -72.57 });
    expect(screen.getByTestId("map-stub")).toHaveAttribute("data-pinned", "no");
  });

  it("serves a repeated query from the cache and sends at most one request per second", async () => {
    const { search, requests, sleeps, advance } = searchWith();
    await search.search("Montpelier");
    await search.search("  Montpelier ");
    expect(requests).toHaveLength(1);
    await search.search("Barre");
    expect(requests).toHaveLength(2);
    expect(sleeps).toEqual([1000]); // the second request waited a full second
    advance(5000);
    await search.search("Waterbury");
    expect(sleeps).toEqual([1000]);
    expect(requests).toHaveLength(3);
  });

  it("is off without configuration", () => {
    expect(createPlaceSearch(MAP_OFF)).toBeNull();
    expect(readMapConfig({ VITE_PLACE_SEARCH: "nominatim" }).search).toBeNull(); // no URL, no search
  });
});

describe("UI-006 test 5: removing the site", () => {
  it("asks first, and on 204 shows the no-site state and re-reads the checks", async () => {
    let current: unknown = site;
    const { calls } = renderApp({
      override: (call) => {
        if (call.method === "DELETE" && call.path === `${base}/site`) {
          current = null;
          return { status: 204, body: null };
        }
        if (isGet(call, `${base}/site`)) return ok({ site: current });
        return undefined;
      },
    });
    await userEvent.click(await screen.findByRole("button", { name: "Remove" }));
    const confirm = screen.getByTestId("remove-site-dialog");
    expect(confirm).toHaveTextContent(
      "Remove the site? Its location is deleted from this project. The checks will say Missing information for members that carry the roof until you set it again.",
    );
    expect(calls.some((c) => c.method === "DELETE")).toBe(false);
    const before = calls.length;
    await userEvent.click(within(confirm).getByRole("button", { name: "Remove" }));
    await waitFor(() => expect(screen.getByTestId("site-panel")).toHaveAttribute("data-site", "none"));
    await waitFor(() => expect(calls.slice(before).some((c) => isGet(c, `${base}/artifacts/structural_checks`))).toBe(true));
    expect(calls.slice(before).some((c) => isGet(c, `${base}/artifacts/preliminary_estimate`))).toBe(false);
  });
});

describe("UI-006 test 6: privacy in the browser (§5.6)", () => {
  it("keeps sentinel coordinates out of the URL, storage, the console, and every request URL", async () => {
    const SENTINEL = { latitude: 41.987654321, longitude: -71.123456789 };
    const digits = ["987654", "123456", "41.98", "71.12"];
    const logged: string[] = [];
    for (const level of ["log", "info", "warn", "error", "debug"] as const) {
      vi.spyOn(console, level).mockImplementation((...args: unknown[]) => void logged.push(args.map(String).join(" ")));
    }
    const sentinelSite = { ...site, ...SENTINEL };
    let current: unknown = null;
    const { calls } = renderApp({
      override: (call) => {
        if (isGet(call, `${base}/artifacts/structural_checks`)) return ok(fixture.checks_test_site);
        if (call.method === "PUT" && call.path === `${base}/site`) {
          current = sentinelSite;
          return ok({ site: sentinelSite, looked_up: ["snow", "elevation"] });
        }
        if (isGet(call, `${base}/site`)) return ok({ site: current });
        return undefined;
      },
    });
    await dropPin(SENTINEL);
    await userEvent.click(screen.getByRole("button", { name: "Use this spot" }));
    await waitFor(() => expect(screen.getByTestId("site-panel")).toHaveAttribute("data-site", "set"));
    await userEvent.click(screen.getByText("Show location"));
    expect(screen.getByTestId("site-panel")).toHaveTextContent("Location: 41.98765, -71.12346"); // on screen when asked
    // Every panel and page: the summaries, Show them, the details pages.
    await userEvent.click(within(await screen.findByTestId("structure-summary")).getByRole("button", { name: "Show them" }));
    for (const artifact of ["checks", "cost", "carbon"] as const) {
      cleanup();
      renderApp({ hash: href({ name: "details", projectId, revisionId: null, artifact }), override: (call) => (isGet(call, `${base}/site`) ? ok({ site: current }) : undefined) });
      await screen.findByTestId("details-page");
    }
    const storage = [...Object.keys(localStorage), ...Object.values(localStorage), ...Object.keys(sessionStorage), ...Object.values(sessionStorage)].join(" ");
    const urls = calls.map((c) => c.path).join(" ");
    for (const d of digits) {
      expect(window.location.href).not.toContain(d);
      expect(storage).not.toContain(d);
      expect(logged.join(" ")).not.toContain(d);
      expect(urls).not.toContain(d);
    }
    // Only the site route's body carries them.
    expect(calls.filter((c) => JSON.stringify(c.body ?? "").includes("987654")).map((c) => `${c.method} ${c.path}`)).toEqual([`PUT ${base}/site`]);
  });

  it("shows the checks' recorded site values on the details page, never the coordinates", async () => {
    renderApp({ hash: href({ name: "details", projectId, revisionId: null, artifact: "checks" }), override: (call) => (isGet(call, `${base}/artifacts/structural_checks`) ? ok(fixture.checks_test_site) : undefined) });
    const basis = await screen.findByTestId("basis-site");
    expect(basis).toHaveTextContent("reported 50 psf");
    expect(screen.getByTestId("details-page")).not.toHaveTextContent("44.26");
    expect(screen.getByTestId("details-page")).not.toHaveTextContent("72.58");
  });
});

const FORBIDDEN = ["pass", "OK", "adequate", "safe", "compliant", "verified", "approved", "cheapest", "saving", "low carbon", "net zero"];
/** The words, as whole words, after removing their negations ("not verified", "not been verified"), which earlier tasks' server text uses. */
function forbiddenIn(text: string): string[] {
  const claims = text.replace(/\bnot (been )?(verified|approved)\b/gi, "");
  return FORBIDDEN.filter((word) => new RegExp(`\\b${word}\\b`, word === "OK" ? "" : "i").test(claims));
}

const checksOverride =
  (checks: unknown, more?: Override): Override =>
  async (call) =>
    (await more?.(call)) ?? (isGet(call, `${base}/artifacts/structural_checks`) ? ok(checks) : undefined);

describe("UI-006 test 7: the structure summary (AC4-03)", () => {
  it("shows the server's text, the four counts in D134's words, the notice, and what was not checked", async () => {
    renderApp({ override: checksOverride(fixture.checks_test_site) });
    const summary = await screen.findByTestId("structure-summary");
    const payload = fixture.checks_test_site.payload!;
    await waitFor(() => expect(screen.getByTestId("checks-summary-text")).toHaveTextContent(payload.summary.text));
    expect(payload.summary.text).toBe("108 members checked: 61 within estimated loads, 47 over capacity; 85 members and all 312 connections not checked");
    const counts = [...screen.getByTestId("checks-counts").querySelectorAll("tr")].map((r) => r.textContent);
    expect(counts).toEqual(["Within estimated loads61", "Over capacity47", "Not checked85", "Missing information0", "Connections not checked312"]);
    const notice = fixture.checks_test_site.warnings.find((w) => w.code === "ANALYSIS_NOT_VERIFIED")!.message;
    expect(screen.getByTestId("analysis-notice")).toHaveTextContent(notice);
    expect(screen.getByTestId("not-checked")).toHaveTextContent("Wind and earthquake loads are not checked yet.");
    expect(summary).toHaveTextContent("47 members need a larger member or a professional's design.");
    expect(summary).not.toHaveTextContent("%");
  });

  it("uses none of the forbidden words anywhere in the workspace or the pages", async () => {
    renderApp({
      override: checksOverride(fixture.checks_test_site, (call) => (isGet(call, `${base}/artifacts/embodied_carbon`) ? ok(fixture.carbon_with_book) : isGet(call, `${base}/site`) ? ok({ site }) : undefined)),
    });
    await waitFor(() => expect(screen.getByTestId("carbon-summary")).toHaveAttribute("data-coverage", "complete"));
    await waitFor(() => expect(screen.getByTestId("checks-table")).toBeInTheDocument());
    // The whole rendered workspace, with both editors open.
    await userEvent.click(within(screen.getByTestId("cost-summary")).getByRole("button", { name: "Your prices" }));
    await screen.findByTestId("price-editor");
    expect(forbiddenIn(document.body.textContent!)).toEqual([]);
    await userEvent.click(within(screen.getByTestId("carbon-summary")).getByRole("button", { name: "Your carbon factors" }));
    await screen.findByTestId("carbon-editor");
    expect(forbiddenIn(document.body.textContent!)).toEqual([]);
    for (const artifact of ["checks", "cost", "carbon"] as const) {
      cleanup();
      renderApp({ hash: href({ name: "details", projectId, revisionId: null, artifact }), override: checksOverride(fixture.checks_test_site) });
      const page = await screen.findByTestId("details-page");
      await waitFor(() => expect(page.querySelector("section")).not.toBeNull());
      expect(forbiddenIn(page.textContent!)).toEqual([]);
    }
  });
});

describe("UI-006 test 8: the members table and Show them (D176)", () => {
  it("lists 193 members with the filter's counts", async () => {
    renderApp({ override: checksOverride(fixture.checks_test_site) });
    const table = await screen.findByTestId("checks-table");
    expect(table.querySelectorAll("tbody tr")).toHaveLength(193);
    const filters = screen.getByRole("group", { name: "Show members" });
    expect(filters).toHaveTextContent("All (193)");
    expect(filters).toHaveTextContent("Over capacity (47)");
    expect(filters).toHaveTextContent("Missing information (0)");
    expect(filters).toHaveTextContent("Not checked (85)");
    expect(filters).toHaveTextContent("Within estimated loads (61)");
    await userEvent.click(within(filters).getByRole("button", { name: "Over capacity (47)" }));
    expect(table.querySelectorAll("tbody tr")).toHaveLength(47);
    expect([...table.querySelectorAll("tbody tr")].every((r) => r.getAttribute("data-result") === "over_capacity")).toBe(true);
    expect(table.querySelector("tbody tr")).toHaveTextContent("needs a larger member or a professional's design");
  });

  it("selects a row's member in the views and the schedule", async () => {
    renderApp({ override: checksOverride(fixture.checks_test_site) });
    const table = await screen.findByTestId("checks-table");
    const row = table.querySelector('tbody tr[data-result="not_checked"]')!;
    const id = row.getAttribute("data-member-id")!;
    expect(row).toHaveTextContent("Sills bear on the foundation, which is not modeled");
    await userEvent.click(row);
    expect(row).toHaveAttribute("aria-selected", "true");
    expect(screen.getByTestId("schedule-members").querySelector(`tr[data-member-id="${id}"]`)).toHaveAttribute("aria-selected", "true");
  });

  it("Show them selects every over-capacity member, with a banner, and Clear clears", async () => {
    renderApp({ override: checksOverride(fixture.checks_test_site) });
    await screen.findByTestId("checks-table");
    await userEvent.click(within(screen.getByTestId("structure-summary")).getByRole("button", { name: "Show them" }));
    expect(screen.getByTestId("members-banner")).toHaveTextContent("47 members over capacity selected");
    const over = fixture.checks_test_site.payload!.members.filter((m) => m.result === "over_capacity").map((m) => m.member_id);
    const selected = [...screen.getByTestId("schedule-members").querySelectorAll('tr[aria-selected="true"]')].map((r) => r.getAttribute("data-member-id"));
    expect(selected.sort()).toEqual([...over].sort());
    // Nothing is colored by its result: only the selection.
    expect(document.querySelectorAll('[data-testid="checks-table"] tr[aria-selected="true"]')).toHaveLength(47);
    await userEvent.click(screen.getByRole("button", { name: "Clear" }));
    expect(screen.queryByTestId("members-banner")).toBeNull();
    expect(screen.getByTestId("schedule-members").querySelectorAll('tr[aria-selected="true"]')).toHaveLength(0);
  });
});

describe("UI-006 test 9: the checks' detailed page (AC4-03)", () => {
  it("shows the basis, assumptions, not checked, each calculation's checks with ratios, and the notice at both ends", async () => {
    const print = vi.spyOn(window, "print").mockImplementation(() => {});
    renderApp({ hash: href({ name: "details", projectId, revisionId: null, artifact: "checks" }), override: checksOverride(fixture.checks_test_site) });
    const page = await screen.findByTestId("details-page");
    await waitFor(() => expect(page).toHaveAttribute("data-revision-id", fixture.project.head_revision_id));
    expect(page).toHaveAttribute("data-artifact", "checks");
    const payload = fixture.checks_test_site.payload!;
    expect(page).toHaveTextContent("Automated estimate (automated-preliminary)");
    expect(page).toHaveTextContent("Standards: ASCE/SEI 7-22, NDS 2024. Design method: ASD");
    expect(screen.getByTestId("basis-snow")).toHaveTextContent("pg = 50 psf [2.394 kPa]");
    expect(screen.getByTestId("checks-assumptions").querySelectorAll("li")).toHaveLength(payload.assumptions.length);
    expect(screen.getByTestId("checks-not-checked")).toHaveTextContent(payload.not_checked[0]!.detail);
    expect(page.querySelectorAll("section.calculation[data-calculation]")).toHaveLength(payload.calculations.length);
    const ratio = payload.calculations[0]!.checks[0]!.ratio!;
    expect(page.querySelector('[data-calculation="0"] .ratio')).toHaveTextContent(ratio.toFixed(4));
    expect(screen.getByTestId("members-without").querySelectorAll("tbody tr")).toHaveLength(payload.members.filter((m) => m.calculation == null).length);
    const notice = fixture.checks_test_site.warnings.find((w) => w.code === "ANALYSIS_NOT_VERIFIED")!.message;
    expect(screen.getByTestId("details-notice-top")).toHaveTextContent(notice);
    expect(screen.getByTestId("details-notice-bottom")).toHaveTextContent(notice);
    expect(screen.getByTestId("details-warnings")).toHaveTextContent("Test values, not real data");
    expect(page).toHaveTextContent(/Printed \d{4}-\d{2}-\d{2}/);
    // The controls are in the part the print style sheet hides.
    const button = screen.getByRole("button", { name: "Print" });
    expect(button.closest(".no-print")).not.toBeNull();
    await userEvent.click(button);
    expect(print).toHaveBeenCalledTimes(1);
  });

  it("shows metric values as served on a historical revision's route", async () => {
    const rev = fixture.project.head_revision_id;
    const { calls } = renderApp({ units: "metric", hash: href({ name: "details", projectId, revisionId: rev, artifact: "checks" }), override: checksOverride(fixture.checks_test_site) });
    expect(await screen.findByTestId("basis-snow")).toHaveTextContent("pg = 2.394 kPa");
    expect(calls.some((c) => c.path.includes(`artifacts/structural_checks?revision_id=${rev}`))).toBe(true);
  });

  it("parses and writes the details routes, leaving the others unchanged", () => {
    expect(parseRoute(`#/projects/p1/details/cost`)).toEqual({ name: "details", projectId: "p1", revisionId: null, artifact: "cost" });
    expect(parseRoute(`#/projects/p1/revisions/r1/details/carbon`)).toEqual({ name: "details", projectId: "p1", revisionId: "r1", artifact: "carbon" });
    expect(parseRoute(`#/projects/p1/details/other`)).toEqual({ name: "workspace", projectId: "p1", revisionId: null });
    expect(href({ name: "details", projectId: "p1", revisionId: "r1", artifact: "checks" })).toBe("#/projects/p1/revisions/r1/details/checks");
    expect(parseRoute("#/projects/p1/revisions/r1")).toEqual({ name: "workspace", projectId: "p1", revisionId: "r1" });
  });

  it("opens the Details links in a new tab", async () => {
    renderApp({ override: checksOverride(fixture.checks_test_site) });
    const link = await within(await screen.findByTestId("structure-summary")).findByRole("link", { name: "Details" });
    expect(link).toHaveAttribute("href", `#/projects/${projectId}/details/checks`);
    expect(link).toHaveAttribute("target", "_blank");
  });
});

describe("UI-006 test 10: cost (AC4-04)", () => {
  it("shows a complete estimate, excluded categories with reasons, and your price on the page", async () => {
    render(<CostSummary estimate={fixture.estimate_full_book} detailsHref={null} onEditPrices={null} />);
    const summary = screen.getByTestId("cost-summary");
    expect(summary).toHaveAttribute("data-coverage", "complete");
    expect(within(screen.getByTestId("estimate-categories")).getByText("Subcontractors").closest("tr")).toHaveTextContent("Excluded: owner-builder");
    expect(within(screen.getByTestId("estimate-categories")).getByText("Site work").closest("tr")).toHaveTextContent("$5,000–$8,000");
    expect(summary).toHaveTextContent("Includes your prices.");
    cleanup();
    renderApp({ hash: href({ name: "details", projectId, revisionId: null, artifact: "cost" }), override: (call) => (isGet(call, `${base}/artifacts/preliminary_estimate`) ? ok(fixture.estimate_full_book) : undefined) });
    const lines = await screen.findByTestId("estimate-lines");
    expect(lines.querySelector('tr[data-key="timber.POST.8x8"]')).toHaveTextContent("your price");
    expect(lines.querySelector('tr[data-key="timber.POST.8x8"]')).toHaveTextContent("Framer quote #7 · 2026-11-30 · Addison County, VT");
    expect(within(screen.getByTestId("estimate-categories")).getByText("Contingency").closest("tr")).toHaveTextContent("(10%–15%) your price");
    expect(screen.getByTestId("price-table")).toHaveTextContent("(test values, not real data)");
  });

  it("shows partial with no sum and the missing list, and unavailable as not configured", () => {
    render(<CostSummary estimate={fixture.envelopes.preliminary_estimate} detailsHref={null} onEditPrices={null} />);
    expect(screen.getByTestId("cost-summary")).toHaveAttribute("data-coverage", "partial");
    expect(screen.getByTestId("estimate-total")).toHaveTextContent("Partial: no total until every line and category is priced or excluded.");
    expect(screen.getByTestId("estimate-total")).not.toHaveTextContent("Frame and walls:");
    expect(screen.getByText("What is missing?")).toBeInTheDocument();
  });
});

describe("UI-006 test 11: carbon (AC4-05)", () => {
  it("shows a complete total, and the stored carbon in its own element, never in the total's sentence", () => {
    render(<CarbonSummary carbon={fixture.carbon_complete} detailsHref="#/x" onEditFactors={() => {}} />);
    const summary = screen.getByTestId("carbon-summary");
    expect(summary).toHaveAttribute("data-coverage", "complete");
    expect(summary).toHaveAttribute("data-stored-coverage", "complete");
    expect(screen.getByTestId("carbon-total")).toHaveTextContent("Embodied carbon: 5.4–10.4 t CO2e (materials' manufacture)");
    expect(screen.getByTestId("carbon-total")).not.toHaveTextContent("stored");
    expect(screen.getByTestId("carbon-stored")).toHaveTextContent("Carbon stored in straw and timber: 25.2–29.1 t (not subtracted)");
    expect(screen.getByTestId("carbon-total").contains(screen.getByTestId("carbon-stored"))).toBe(false);
    expect(summary).toHaveTextContent("Frame and walls only: not the carbon of a whole house");
    expect(summary).not.toHaveTextContent(/\bnet\b/i);
  });

  it("shows partial with what is missing, unavailable, and your factor on the page", async () => {
    render(<CarbonSummary carbon={fixture.carbon_partial} detailsHref={null} onEditFactors={null} />);
    expect(screen.getByTestId("carbon-summary")).toHaveAttribute("data-coverage", "partial");
    expect(screen.getByTestId("carbon-total")).toHaveTextContent("Partial: no total until every material has a carbon factor.");
    expect(screen.getByTestId("carbon-total")).toHaveTextContent("Carbon factor for straw");
    expect(screen.getByTestId("carbon-stored")).toHaveTextContent("Stored carbon: partial");
    cleanup();
    render(<CarbonSummary carbon={fixture.carbon_unavailable} detailsHref={null} onEditFactors={null} />);
    expect(screen.getByTestId("carbon-unavailable")).toHaveTextContent("Carbon factors not available: no line has a factor from the carbon table or your own.");
    expect(screen.getByTestId("carbon-summary")).not.toHaveTextContent(/\b0\b/);
    cleanup();
    renderApp({ hash: href({ name: "details", projectId, revisionId: null, artifact: "carbon" }), override: (call) => (isGet(call, `${base}/artifacts/embodied_carbon`) ? ok(fixture.carbon_with_book) : undefined) });
    const lines = await screen.findByTestId("carbon-lines");
    const straw = lines.querySelector('tr[data-key="assembly.straw-bale.bales"]')!;
    expect(straw).toHaveTextContent("your factor");
    expect(straw).toHaveTextContent("0.09–0.12 kg CO2e per kg at 110 kg/m³");
    expect(straw).toHaveTextContent(/[\d,]+ kg/); // the mass, per kg
    expect(screen.getByTestId("carbon-book")).toHaveTextContent("Fixture EPD set");
  });
});

/** Types a range into a form row's part. */
function setRange(form: PriceForm, key: string, part: "material" | "labor", from: string, to = ""): PriceForm {
  return {
    ...form,
    rows: form.rows.map((r) => (r.key === key ? { ...r, ...(part === "labor" ? { laborMode: "price" as const } : {}), [part]: { ...r[part], from, to, dirty: true } } : r)),
  };
}

describe("UI-006 test 12: Your prices (D175)", () => {
  const estimate = fixture.estimate_checked.payload!;
  const empty = { ...initialForm(estimate, null, "metric"), meta: { source: "Our quotes", geography: "VT", as_of: "2026-12-01" } };

  it("stores a single price as a zero-width range, and From and To as a range", () => {
    const single = buildPriceBook(setRange(empty, "timber.POST.8x8", "material", "31.50"), "metric")!.book;
    expect(single.rows).toEqual([{ key: "timber.POST.8x8", unit: "m", material: { low_minor: 3150, high_minor: 3150 }, labor: null, source: null, as_of: null, note: null }]);
    const range = buildPriceBook(setRange(empty, "timber.POST.8x8", "labor", "10", "12.5"), "metric")!.book;
    expect(range.rows[0]!.labor).toEqual({ low_minor: 1000, high_minor: 1250 });
    expect(range.rows[0]!.material).toBeNull();
  });

  it("refuses To below From in the form", () => {
    const form = setRange(empty, "timber.POST.8x8", "material", "30", "20");
    expect(buildPriceBook(form, "metric")).toBeNull();
    expect(rangeResult(form.rows.find((r) => r.key === "timber.POST.8x8")!.material, () => ({ ok: true, value: 1 }))).toMatchObject({ kind: "range" });
    expect(rangeResult({ from: "30", to: "20", dirty: true, stored: null }, (t) => ({ ok: true, value: Number(t) }))).toEqual({ kind: "invalid", error: "To must be at least From" });
  });

  it("needs a reason for an exclusion, and turns the contingency's percent into basis points", () => {
    const excluded = { ...empty, allowances: { ...empty.allowances, subcontractors: { ...empty.allowances.subcontractors, mode: "excluded" as const, reason: "" } } };
    expect(buildPriceBook(excluded, "metric")).toBeNull();
    excluded.allowances.subcontractors.reason = "owner-builder";
    expect(buildPriceBook(excluded, "metric")!.book.allowances!.subcontractors).toEqual({ excluded: "owner-builder" });
    expect(parsePercent("12.5")).toEqual({ ok: true, value: 1250 });
    const contingency = { ...empty, contingency: { mode: "percent" as const, percent: { from: "10", to: "12.5", dirty: true, stored: null }, source: "Our margin" } };
    expect(buildPriceBook(contingency, "metric")!.book.contingency).toEqual({ low_bp: 1000, high_bp: 1250, source: "Our margin" });
    const labor = { ...empty, laborExcluded: { on: true, reason: "" } };
    expect(buildPriceBook(labor, "metric")).toBeNull();
  });

  it("keeps the parts it does not show, and opens every part of a stored book", () => {
    const stored = fixture.price_book_full;
    const form = initialForm(estimate, stored, "metric");
    const built = buildPriceBook(form, "metric")!.book;
    const book = stored.book as typeof built;
    const byKey = (rows: typeof built.rows) => [...rows].sort((a, b) => a.key.localeCompare(b.key));
    expect(byKey(built.rows)).toEqual(byKey(book.rows)); // the unused row and each row's source, date, and note, kept
    expect([built.allowances, built.contingency, built.labor_excluded]).toEqual([book.allowances, book.contingency, book.labor_excluded]);
    expect(form.rows.find((r) => r.key === "timber.BEAM.8x12")!.laborMode).toBe("included");
    expect(form.rows.find((r) => r.key === "timber.RETIRED.2x2")!.unused).toBe(true);
  });

  async function openEditor(override?: Override) {
    const { api, calls } = fakeApi(override);
    const onSaved = vi.fn();
    render(<PriceEditor api={api as Api} projectId={projectId} estimate={estimate} catalog={null} units="metric" onSaved={onSaved} onClose={() => {}} />);
    await screen.findByTestId("price-editor");
    return { calls, onSaved };
  }

  it("names its fields by their book paths and shows the table's range for comparison", async () => {
    await openEditor();
    const editor = screen.getByTestId("price-editor");
    for (const name of ["source", "geography", "as_of", "rows[timber.POST.8x8].material.from", "rows[timber.POST.8x8].material.to", "allowances.site_work.mode", "contingency.mode", "labor_excluded"])
      expect(editor.querySelector(`[name="${name}"]`)).not.toBeNull();
    expect(within(screen.getByTestId("price-row-timber.POST.8x8")).getByText(/^Table:/)).toHaveTextContent("material $");
  });

  it("places each 422 detail on its field and keeps the values", async () => {
    await openEditor((call) => (call.method === "PUT" ? { status: 422, body: fixture.price_book_422.body } : undefined));
    await userEvent.type(screen.getByLabelText("Source of these prices"), "Our quotes");
    await userEvent.type(screen.getByLabelText("Region"), "VT");
    const allowance = screen.getByTestId("price-editor").querySelector('[data-allowance="site_work"]') as HTMLElement;
    await userEvent.click(within(allowance).getByLabelText("Excluded"));
    await userEvent.type(within(allowance).getByLabelText("Reason"), "owner");
    await userEvent.click(screen.getByRole("button", { name: "Save prices" }));
    expect(await within(allowance).findByText(/EMPTY_TEXT/)).toBeInTheDocument();
    expect(screen.getByLabelText("Source of these prices")).toHaveValue("Our quotes");
  });

  it("saves, re-reads only the estimate, and creates no revision", async () => {
    const { calls } = renderApp({ units: "metric", override: (call) => (call.method === "PUT" && call.path === `${base}/price-book` ? ok({ price_book_id: "x", version: 1, set_at: "2026-12-14T00:00:00Z" }, 201) : undefined) });
    await userEvent.click(await within(await screen.findByTestId("cost-summary")).findByRole("button", { name: "Your prices" }));
    const editor = await screen.findByTestId("price-editor");
    await userEvent.type(within(editor).getByLabelText("Source of these prices"), "Our quotes");
    await userEvent.type(within(editor).getByLabelText("Region"), "VT");
    await userEvent.type(within(editor).getByLabelText(/Material, Post 8x8 from/), "10");
    const before = calls.length;
    await userEvent.click(within(editor).getByRole("button", { name: "Save prices" }));
    expect(await screen.findByTestId("saved-notice")).toHaveTextContent("Saved. The estimate was updated.");
    expect(screen.queryByTestId("price-editor")).toBeNull();
    await waitFor(() => expect(calls.slice(before).some((c) => isGet(c, `${base}/artifacts/preliminary_estimate`))).toBe(true));
    const after = calls.slice(before).map((c) => `${c.method} ${c.path.split("?")[0]}`);
    expect(after.sort()).toEqual([`GET ${base}/artifacts`, `GET ${base}/artifacts/preliminary_estimate`, `PUT ${base}/price-book`]);
    expect(calls.find((c) => c.method === "PUT")!.body).toMatchObject({ format: 2, rows: [{ key: "timber.POST.8x8", material: { low_minor: 1000, high_minor: 1000 } }] });
  });
});

describe("UI-006 test 13: Your carbon factors", () => {
  const carbon = fixture.carbon_complete.payload!;

  it("needs a density for a kg row and stores fossil and stored factors as grams", () => {
    const form = { ...initialCarbonForm(carbon, null), meta: { source: "EPDs", as_of: "2026-12-01" } };
    const straw = (patch: object) => ({ ...form, rows: form.rows.map((r) => (r.name === "Straw" ? { ...r, ...patch } : r)) });
    const typed = straw({ unit: "kg", density: "", fossil: { from: "0.09", to: "0.12", dirty: true, stored: null }, stored: { from: "1.3", to: "", dirty: true, stored: null } });
    expect(buildCarbonBook(typed)).toBeNull();
    const built = buildCarbonBook({ ...typed, rows: typed.rows.map((r) => (r.name === "Straw" ? { ...r, density: "110" } : r)) })!;
    expect(built.book.materials).toEqual([
      { material: "Straw", unit: "kg", density_kg_m3: 110, fossil: { low_g: 90, high_g: 120 }, biogenic: { low_g: 1300, high_g: 1300 }, source: null, as_of: null, note: null },
    ]);
    expect(parseKgToGrams("0.1234")).toBeNull();
  });

  it("keeps rows for materials no longer in the design", () => {
    const stored = fixture.carbon_book;
    const form = initialCarbonForm(carbon, stored);
    expect(form.rows.filter((r) => r.unused).map((r) => r.name)).toEqual(["Retired material"]);
    const built = buildCarbonBook(form)!.book;
    expect([...built.materials!].sort((a, b) => a.material.localeCompare(b.material))).toEqual([...stored.book.materials!].sort((a, b) => a.material.localeCompare(b.material)));
    expect(built.connections).toEqual(stored.book.connections);
  });

  it("places a 422 detail on its row", async () => {
    // The captured detail names materials[0]; here it names Straw's index in the book the editor sends.
    const { api } = fakeApi((call) => {
      if (isGet(call, `${base}/carbon-book`)) return ok({ carbon_book: fixture.carbon_book });
      if (call.method !== "PUT") return undefined;
      const k = (call.body as { materials: { material: string }[] }).materials.findIndex((m) => m.material === "Straw");
      const body = structuredClone(fixture.carbon_book_422.body);
      body.error.details = body.error.details.map((d) => ({ ...d, path: d.path.replace("materials[0]", `materials[${k}]`), related_paths: d.related_paths?.map((r) => r.replace("materials[0]", `materials[${k}]`)) }));
      return { status: 422, body };
    });
    render(<CarbonEditor api={api} projectId={projectId} carbon={carbon} onSaved={() => {}} onClose={() => {}} />);
    await screen.findByTestId("carbon-editor");
    await userEvent.click(screen.getByRole("button", { name: "Save carbon factors" }));
    expect(await within(screen.getByTestId("carbon-row-Straw")).findByText(/FACTOR_UNIT_MISMATCH/)).toBeInTheDocument();
  });

  it("saves and re-reads only the carbon", async () => {
    const { calls } = renderApp({ override: (call) => (call.method === "PUT" && call.path === `${base}/carbon-book` ? ok({ carbon_book_id: "x", version: 1, set_at: "2026-12-14T00:00:00Z" }, 201) : undefined) });
    await userEvent.click(await within(await screen.findByTestId("carbon-summary")).findByRole("button", { name: "Your carbon factors" }));
    const editor = await screen.findByTestId("carbon-editor");
    expect(editor).toHaveTextContent("Use a factor from an environmental product declaration (EPD) for the product you will buy. Stored carbon is shown beside the total and never subtracted.");
    await userEvent.type(within(editor).getByLabelText("Source of these factors"), "EPDs");
    await userEvent.type(within(editor).getByLabelText("Fossil, Straw from"), "0.1");
    await userEvent.selectOptions(within(screen.getByTestId("carbon-row-Straw")).getByLabelText("Per"), "kg");
    await userEvent.type(within(screen.getByTestId("carbon-row-Straw")).getByLabelText("Density (kg/m³)"), "100");
    const before = calls.length;
    await userEvent.click(within(editor).getByRole("button", { name: "Save carbon factors" }));
    expect(await screen.findByTestId("saved-notice")).toHaveTextContent("Saved. The carbon was updated.");
    await waitFor(() => expect(calls.slice(before).some((c) => isGet(c, `${base}/artifacts/embodied_carbon`))).toBe(true));
    expect(calls.slice(before).map((c) => `${c.method} ${c.path.split("?")[0]}`).sort()).toEqual([`GET ${base}/artifacts`, `GET ${base}/artifacts/embodied_carbon`, `PUT ${base}/carbon-book`]);
  });
});

describe("UI-006 test 15: units (§10)", () => {
  it("converts with the exact factors", () => {
    expect(KPA_PER_PSF).toBe(0.04788025898033584);
    expect(MPA_PER_PSI).toBe(0.006894757293168362);
    expect(convert("pressure", 2.3940129490167923, "imperial").value).toBeCloseTo(50, 12);
    expect(convert("stress", MPA_PER_PSI * 1000, "imperial").value).toBeCloseTo(1000, 9);
    expect(convert("force", NEWTONS_PER_POUND / 1000, "imperial").value).toBeCloseTo(1, 12);
    expect(convert("lineLoad", KN_M_PER_LB_FT, "imperial").value).toBeCloseTo(1, 12);
    expect(convert("moment", KNM_PER_LB_FT, "imperial").value).toBeCloseTo(1, 12);
    expect(convert("deflection", 0.0254, "imperial").value).toBeCloseTo(1, 12);
    expect(convert("deflection", 0.0254, "metric")).toEqual({ value: 25.4, unit: "mm" });
  });

  it("follows the imperial and metric tables", () => {
    const units = (system: UnitSystem) => (["force", "lineLoad", "pressure", "stress", "moment", "deflection"] as const).map((q) => convert(q, 1, system).unit);
    expect(units("imperial")).toEqual(["lb", "lb/ft", "psf", "psi", "lb·ft", "in"]);
    expect(units("metric")).toEqual(["kN", "kN/m", "kPa", "MPa", "kN·m", "mm"]);
    expect(formatQuantity("pressure", 2.3940129490167923, "imperial")).toBe("50 psf");
    expect(formatQuantity("pressure", 2.3940129490167923, "metric", 4)).toBe("2.394 kPa");
  });

  it("shows carbon in tonnes on summaries, kilograms on pages, and factors per unit", () => {
    expect(carbonRangeSummary(5380, 10358)).toBe("5.4–10.4 t");
    expect(carbonRangeSummary(380, 520)).toBe("380–520 kg");
    expect(carbonRangeDetail(5380, 10358)).toBe("5,380–10,358 kg CO2e");
    expect(factorText(100000, 200000, "m3")).toBe("100–200 kg CO2e per m³");
    expect(factorText(2000, 2000, "each")).toBe("2 kg CO2e each");
  });

  it("never shows unknown as 0 (D075)", async () => {
    const payload = structuredClone(fixture.carbon_complete.payload!);
    payload.subtotals[0]!.fossil = { status: "missing", low_kg: null, high_kg: null };
    render(<CarbonSummary carbon={{ ...fixture.carbon_complete, payload }} detailsHref={null} onEditFactors={null} />);
    expect(within(screen.getByTestId("carbon-subtotals")).getByText("Frame").closest("tr")).toHaveTextContent("Missing information");
  });
});

// Typed reference so the fixture's stored book type is checked.
export const _stored: StoredPriceBook = fixture.price_book_full;
