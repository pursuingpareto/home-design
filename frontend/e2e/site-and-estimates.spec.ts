/**
 * UI-006 §18 test 14 (AC4-14) in a real browser against a real API, with the site lookup's stand-ins and the
 * test tables: set the site through the map (tiles and search intercepted), see the checks change, open the
 * checks' Details page, enter a labor price range and exclude subcontractors, enter a straw carbon factor,
 * remove the site, and see no new revision throughout. The three timings of §15 are reported, not gated.
 */

import { expect, test, type Page } from "@playwright/test";

import { MAP_TILES_HOST, SEARCH_HOST, TOKENS } from "../playwright.config";
import { aboutPrices, openDetails, openPrices } from "./estimates";

// A 1×1 transparent PNG for every tile.
const BLANK_TILE = Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=", "base64");
// A reply recorded in Nominatim's shape (jsonv2), with a test value.
const SEARCH_REPLY = [{ place_id: 1, display_name: "Montpelier, Washington County, Vermont, United States", lat: "44.2601", lon: "-72.5754" }];

/** Intercepts the configured tile and search hosts, and records any request leaving the test servers. */
async function interceptMap(page: Page) {
  const external: string[] = [];
  const searches: string[] = [];
  await page.context().route(/^https?:\/\/(?!127\.0\.0\.1|localhost)/, async (route) => {
    const url = route.request().url();
    if (url.startsWith(MAP_TILES_HOST)) return route.fulfill({ status: 200, contentType: "image/png", body: BLANK_TILE });
    if (url.startsWith(SEARCH_HOST)) {
      searches.push(url);
      return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(SEARCH_REPLY) });
    }
    external.push(url);
    return route.abort();
  });
  return { external, searches };
}

function report(what: string, ms: number) {
  console.log(`[UI-006 timing] ${what}: ${ms} ms`);
}

test("AC4-14: set the site on the map, read the checks, cost, and carbon, enter overrides, and remove the site", async ({ page }) => {
  const { external, searches } = await interceptMap(page);
  await page.goto("/#/projects");
  await page.getByLabel("Development token").fill(TOKENS.a);
  await page.getByRole("button", { name: "Sign in" }).click();
  await page.getByRole("button", { name: "Create Reference House 001" }).click();
  await expect(page.getByTestId("views-paired")).toBeVisible();
  const history = page.getByTestId("history").locator("li");
  await expect(history).toHaveCount(1);

  // No site: the test tables leave 50 members missing information (§14).
  const site = page.getByTestId("site-panel");
  await expect(site).toHaveAttribute("data-site", "none");
  const summary = page.getByTestId("checks-summary-text");
  await expect(summary).toHaveText(/^50 members missing information; 58 members checked/);
  await expect(page.getByTestId("checks-table").locator("tbody tr")).toHaveCount(193);

  // The disclosure first; no tile before Show the map.
  let tiles = 0;
  page.on("request", (r) => void (r.url().startsWith(MAP_TILES_HOST) && tiles++));
  await site.getByRole("button", { name: "Set the site" }).click();
  const dialog = page.getByTestId("site-dialog");
  await expect(dialog.getByTestId("site-disclosure")).toContainText("Test values, not real data: the location is not sent anywhere.");
  await expect(dialog.getByTestId("site-disclosure")).toContainText("The map is shown by Test tiles");
  expect(tiles).toBe(0);
  await dialog.getByRole("button", { name: "Show the map" }).click();
  const map = dialog.getByTestId("site-map");
  await expect(map.locator(".leaflet-tile-loaded").first()).toBeVisible();
  expect(tiles).toBeGreaterThan(0);
  await dialog.getByLabel(/Search for a town or road/).fill("Montpelier");
  expect(searches).toHaveLength(0); // nothing while typing
  await dialog.getByLabel(/Search for a town or road/).press("Enter");
  await dialog.getByRole("button", { name: /^Montpelier, Washington County/ }).click();
  expect(searches).toHaveLength(1);
  const use = dialog.getByRole("button", { name: "Use this spot" });
  await expect(use).toBeDisabled();
  await map.click({ position: { x: 200, y: 120 } });
  await expect(map.locator(".site-pin")).toBeVisible();
  await expect(use).toBeEnabled();
  let started = Date.now();
  await use.click();
  await expect(dialog).toHaveCount(0);
  await expect(site).toHaveAttribute("data-site", "set");
  await expect(site.getByTestId("site-snow")).toContainText("Ground snow load: 40 psf"); // the stand-in's default row
  await expect(site).toContainText("Test values, not real data");
  await expect(summary).toHaveText(/^108 members checked: 61 within estimated loads, 47 over capacity/);
  report("Use this spot until the checks show their new summary", Date.now() - started);

  // Show them selects the over-capacity members, with a banner.
  await page.getByTestId("structure-summary").getByRole("button", { name: "Show them" }).click();
  await expect(page.getByTestId("members-banner")).toHaveText(/^47 members over capacity selected/);
  await page.getByTestId("members-banner").getByRole("button", { name: "Clear" }).click();

  // The checks' Details page, in a new tab, signed in.
  started = Date.now();
  const checks = await openDetails(page, "checks");
  await expect(checks.locator("section.calculation[data-calculation]").first()).toBeVisible();
  report("opening the checks Details page until it renders", Date.now() - started);
  await expect(checks.getByTestId("basis-site")).toContainText("reported 40 psf");
  await expect(checks.getByTestId("details-notice-bottom")).toBeVisible();
  await checks.close();

  // Your prices: a labor price range on a line, and subcontractors excluded.
  const categories = page.getByTestId("cost-summary").getByTestId("estimate-categories");
  await expect(categories.locator('tr[data-category="subcontractors"]')).toContainText("Missing information");
  const laborBefore = await categories.locator('tr[data-category="labor"]').textContent();
  const prices = await openPrices(page);
  await aboutPrices(prices, "E2E framer quote", "Addison County, VT");
  const post = prices.locator('[data-key="timber.POST.8x8"]');
  await post.getByLabel("Labor", { exact: true }).selectOption("price");
  await post.getByLabel(/^Labor, Post 8x8 from$/).fill("20");
  await post.getByLabel(/^Labor, Post 8x8 to$/).fill("30");
  const subcontractors = prices.locator('[data-allowance="subcontractors"]');
  await subcontractors.getByLabel("Excluded").check();
  await subcontractors.getByLabel("Reason").fill("owner-builder");
  started = Date.now();
  await prices.getByRole("button", { name: "Save prices" }).click();
  await expect(categories.locator('tr[data-category="subcontractors"]')).toContainText("Excluded: owner-builder");
  report("Save prices until the cost summary updates", Date.now() - started);
  await expect(page.getByTestId("saved-notice")).toHaveText("Saved. The estimate was updated.");
  await expect(categories.locator('tr[data-category="labor"]')).not.toHaveText(laborBefore!);
  await expect(page.getByTestId("estimate-coverage")).toContainText("Includes your prices.");

  // Your carbon factors: straw, per kg with its density, and "your factor" on the carbon page.
  await page.getByTestId("carbon-summary").getByRole("button", { name: "Your carbon factors" }).click();
  const factors = page.getByTestId("carbon-editor");
  await factors.getByLabel("Source of these factors").fill("E2E straw EPD");
  const straw = factors.getByTestId("carbon-row-Straw");
  await straw.getByLabel("Per").selectOption("kg");
  await straw.getByLabel("Density (kg/m³)").fill("110");
  await straw.getByLabel(/^Fossil, Straw from$/).fill("0.09");
  await straw.getByLabel(/^Fossil, Straw to$/).fill("0.12");
  await straw.getByLabel(/^Stored, Straw from$/).fill("1.3");
  await factors.getByRole("button", { name: "Save carbon factors" }).click();
  await expect(page.getByTestId("saved-notice")).toHaveText("Saved. The carbon was updated.");
  await expect(page.getByTestId("carbon-source")).toContainText("Includes your factors.");
  const carbon = await openDetails(page, "carbon");
  await expect(carbon.getByTestId("carbon-lines").locator('tr[data-key="assembly.straw-bale.bales"]')).toContainText("your factor");
  await carbon.close();

  // Remove the site: asked first; the checks return to missing information.
  await site.getByRole("button", { name: "Remove" }).click();
  await page.getByTestId("remove-site-dialog").getByRole("button", { name: "Remove" }).click();
  await expect(site).toHaveAttribute("data-site", "none");
  await expect(summary).toHaveText(/^50 members missing information/);

  // No revision throughout (AC4-06), and no request left the test servers.
  await expect(history).toHaveCount(1);
  await expect(page.getByTestId("revision-label")).toContainText("Revision 1 ");
  expect(external).toEqual([]);
});
