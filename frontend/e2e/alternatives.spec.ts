/**
 * UI-007 §19 test 15 (AC4-14) in a real browser against a real API, with the stand-ins and the test tables, on a new
 * Reference House 001: set targets, make the two ready-made alternatives and compare them (ALT-001 §14's figures and
 * "ranges overlap"), make a new alternative with a routine and a consequential change and undo the last, show B in the
 * views and go back to the comparison, open A's cost Details page, choose B, recreate A, and undo. The site and the
 * price book of ALT-001 §14 (the test site; no rows, subcontractors excluded) are set through the API: their browser
 * steps are UI-006's (e2e/site-and-estimates.spec.ts). The three timings of §15 are reported, not gated (D063).
 */

import { expect, test, type Page } from "@playwright/test";

import { TOKENS } from "../playwright.config";

const BOOK = { format: 2, currency: "USD", as_of: "2026-12-01", source: "Owner's book", geography: "Test", rows: [], allowances: { subcontractors: { excluded: "owner-builder" } } };
const TEST_SITE = { latitude: 44.2622, longitude: -72.5809 }; // D142's test site (stand-in values)

function report(what: string, ms: number) {
  console.log(`[UI-007 timing] ${what}: ${ms} ms`);
}

/** No request may leave the test servers. */
async function guard(page: Page) {
  const external: string[] = [];
  await page.context().route(/^https?:\/\/(?!127\.0\.0\.1|localhost)/, (route) => {
    external.push(route.request().url());
    return route.abort();
  });
  return external;
}

const panel = (page: Page) => page.getByTestId("alternatives-panel");
const table = (page: Page) => page.getByTestId("comparison");
const cell = (page: Page, row: string, column: number) => table(page).locator(`td[data-row="${row}"][data-column="${column}"]`);
const header = (page: Page, column: number) => table(page).locator(`th[data-column="${column}"]`);
const banner = (page: Page) => page.getByTestId("alternative-banner");
const walls = (page: Page) => page.locator("#panel-walls");
const field = (page: Page, name: string) => walls(page).getByRole("textbox", { name, exact: true });

async function compare(page: Page, columns: number) {
  await expect(table(page)).toHaveAttribute("data-state", "current", { timeout: 60_000 });
  await expect(table(page)).toHaveAttribute("data-columns", String(columns));
}

test("AC4-14: targets, ready-made alternatives, the comparison, editing, Show in views, choosing, recreating, and undo", async ({ page }) => {
  test.setTimeout(240_000);
  const external = await guard(page);
  await page.goto("/#/projects");
  await page.getByLabel("Development token").fill(TOKENS.a);
  await page.getByRole("button", { name: "Sign in" }).click();
  await page.getByRole("button", { name: "Create Reference House 001" }).click();
  await expect(page.getByTestId("views-paired")).toBeVisible();
  const projectId = /#\/projects\/([0-9a-f-]{36})/.exec(page.url())![1]!;
  const api = `/api/v1/projects/${projectId}`;
  const auth = { Authorization: `Bearer ${TOKENS.a}` };
  expect((await page.request.put(`${api}/site`, { headers: auth, data: TEST_SITE })).status()).toBe(200);
  expect((await page.request.put(`${api}/price-book`, { headers: auth, data: BOOK })).status()).toBe(201);
  await page.reload();
  await expect(page.getByTestId("views-paired")).toBeVisible();
  const history = page.getByTestId("history").locator("li");
  await expect(history).toHaveCount(1);

  // Targets (ALT-001 §14.5): $160,000, 10.4 t, and 0.2 W/(m²·K), typed in metric.
  await page.getByRole("group", { name: "Units" }).getByRole("button", { name: "m", exact: true }).click();
  await panel(page).getByRole("button", { name: "Your targets" }).click();
  const targets = page.getByTestId("targets-editor");
  await targets.locator('input[name="budget.amount_minor"]').fill("160,000");
  await targets.locator('input[name="carbon_kg"]').fill("10.4");
  await targets.locator('input[name="wall_u_value_w_m2_k"]').fill("0.2");
  await targets.getByRole("button", { name: "Save targets" }).click();
  await expect(page.getByTestId("targets-saved")).toHaveText("Saved. Targets are compared, never enforced.");
  await page.getByRole("group", { name: "Units" }).getByRole("button", { name: "ft-in" }).click();
  await expect(history).toHaveCount(1); // no revision

  // The two ready-made alternatives, one click each.
  const ready = panel(page).getByTestId("ready-made");
  await expect(ready).toHaveCount(2);
  await ready.filter({ hasText: "Stud infill walls" }).click();
  await expect(panel(page).getByTestId("alternatives-open").locator("li")).toHaveCount(1);
  await ready.filter({ hasText: "All engineered connections" }).click();
  await expect(panel(page).getByTestId("alternatives-open").locator("li")).toHaveCount(2);
  await expect(history).toHaveCount(1);

  // Compare (timing 1): the figures of ALT-001 §14 and "ranges overlap".
  let started = Date.now();
  await panel(page).getByRole("link", { name: "Compare" }).click();
  await compare(page, 3);
  report("Compare with the two ready-made alternatives until the table renders", Date.now() - started);
  await expect(header(page, 1)).toContainText("Stud infill walls");
  await expect(header(page, 2)).toContainText("All engineered connections");
  await expect(cell(page, "cost", 0)).toHaveText("$179,558–$352,818");
  await expect(cell(page, "cost", 1)).toHaveText("$180,859–$355,563");
  await expect(cell(page, "cost", 2)).toHaveText("$159,978–$310,578");
  await expect(cell(page, "carbon", 0)).toHaveText("5.4–10.4 t CO2e");
  await expect(cell(page, "carbon", 1)).toHaveText("4.2–7.8 t CO2e");
  await expect(cell(page, "carbon", 2)).toHaveText("10.5–20.4 t CO2e");
  await expect(cell(page, "stored", 1)).toHaveText("21.1–24.1 t (not subtracted)");
  await expect(cell(page, "connections", 2)).toContainText("Joist hanger: 60");
  await expect(cell(page, "connections", 2)).toContainText("Steel knife plate: 252");
  await expect(cell(page, "targets", 2)).toContainText("Budget: Range straddles target");
  await expect(cell(page, "targets", 0)).toContainText("Carbon: Within target");
  await expect(page.getByTestId("lowest-cost")).toHaveText("Lowest cost: cannot say; the ranges overlap.");
  await expect(page.getByTestId("lowest-carbon")).toHaveText("Lowest embodied carbon: cannot say; the ranges overlap.");
  await expect(page.getByTestId("over-capacity-flag")).toHaveCount(3);

  // A new alternative: a window (routine, appended at once; timing 2), a joint type (consequential, through Add to
  // alternative), then Undo last change.
  await page.getByRole("link", { name: "Back to the design" }).click();
  await panel(page).getByRole("button", { name: "New alternative" }).click();
  await expect(page.getByLabel("Name")).toHaveValue("Alternative 3");
  await page.getByRole("button", { name: "Make it" }).click();
  await expect(banner(page)).toHaveAttribute("data-step-count", "0");
  await expect(page.getByTestId("views-paired")).toBeVisible();
  await expect(page.getByTestId("estimate-total")).toContainText("$179,558–$352,818");
  const candidateBefore = await page.getByTestId("views-paired").getAttribute("data-source-revision-id");
  await page.getByRole("tab", { name: "Walls" }).click();
  await walls(page).getByLabel("Wall", { exact: true }).selectOption({ label: "North wall, Level 1, x2–x3" });
  await field(page, "Width").fill(`2'`);
  await field(page, "Height").fill(`2'`);
  await field(page, "Sill height").fill(`3'`);
  await field(page, "Offset").fill(`9'`);
  started = Date.now();
  await walls(page).getByRole("button", { name: "Add opening" }).click();
  await expect(banner(page)).toHaveAttribute("data-step-count", "1");
  await expect(page.getByTestId("views-paired")).not.toHaveAttribute("data-source-revision-id", candidateBefore!);
  await expect(page.getByTestId("estimate-total")).toBeVisible();
  report("Append a routine step until the views and the cost summary update", Date.now() - started);
  await expect(page.getByTestId("alternative-notice")).toHaveText(/^Added to 'Alternative 3' \(change 1\)\./);
  await page.getByRole("tab", { name: "Connections" }).click();
  await page.getByRole("combobox", { name: "Joist–beam" }).selectOption("JOIST_HANGER");
  await page.getByRole("button", { name: "Preview Joist–beam change" }).click();
  const dialog = page.getByTestId("impact-dialog");
  await expect(dialog.getByTestId("impact-note")).toHaveText("This changes the alternative only.");
  await expect(dialog.getByTestId("impact-connections")).toHaveText("Connections: 0 added, 0 removed, 60 updated.");
  await dialog.getByRole("button", { name: "Add to alternative" }).click();
  await expect(banner(page)).toHaveAttribute("data-step-count", "2");
  await banner(page).getByRole("button", { name: "Undo last change" }).first().click();
  await expect(banner(page)).toHaveAttribute("data-step-count", "1");
  await expect(banner(page)).toHaveAttribute("data-version", "4");
  await banner(page).getByRole("link", { name: "Back to the current design" }).click();
  await expect(history).toHaveCount(1); // building changed nothing on the current design

  // Show B in the views, back to the comparison, and A's cost Details page.
  await panel(page).getByRole("link", { name: "Compare" }).click();
  await compare(page, 4);
  await header(page, 2).getByRole("button", { name: "Show in views" }).click();
  const look = page.getByTestId("candidate-banner");
  await expect(look).toContainText("Showing alternative 'All engineered connections'. Nothing is saved until you choose it.");
  await expect(page.getByTestId("views-paired")).toHaveAttribute("data-candidate", "after");
  await look.getByRole("button", { name: "Before" }).click();
  await expect(page.getByTestId("views-paired")).toHaveAttribute("data-candidate", "before");
  await look.getByRole("button", { name: "Back to comparison" }).click();
  await compare(page, 4);
  const [details] = await Promise.all([page.waitForEvent("popup"), cell(page, "details", 1).getByRole("link", { name: "Cost" }).click()]);
  await expect(details.getByTestId("details-page")).toHaveAttribute("data-artifact", "cost");
  await expect(details.getByTestId("details-alternative")).toContainText("Alternative 'Stud infill walls', version 1, on revision 1.");
  await expect(details.getByTestId("estimate-lines")).toBeVisible(); // the sign-in came with the tab (D182)
  await details.close();

  // Choose B (timing 3): one revision, marked; A out of date.
  await header(page, 2).getByRole("button", { name: "Choose" }).click();
  const choose = page.getByTestId("impact-dialog");
  await expect(choose.getByTestId("choose-changes").locator("li")).toHaveCount(7);
  await expect(choose.getByTestId("impact-connections")).toHaveText("Connections: 0 added, 0 removed, 312 updated.");
  started = Date.now();
  await choose.getByRole("button", { name: "Choose" }).click();
  await expect(page.getByTestId("chosen-notice")).toContainText("Saved as revision 2: chose 'All engineered connections'.");
  await expect(page.getByTestId("views-paired")).toBeVisible();
  await expect(page.getByTestId("revision-label")).toContainText("Revision 2 ");
  report("Choose until the head's views reload", Date.now() - started);
  await expect(history).toHaveCount(2);
  await expect(page.getByTestId("history").locator("li").last()).toContainText("2. Chosen alternative: 'All engineered connections'");
  await expect(page.getByTestId("estimate-total")).toContainText("$159,978–$310,578");
  const earlier = panel(page).getByTestId("alternatives-earlier");
  await earlier.locator("summary").click();
  const staleA = earlier.locator('li[data-origin="ready_made"][data-status="out_of_date"]');
  await expect(staleA).toHaveCount(1);
  await expect(staleA).toContainText("Out of date: the design changed after this alternative was made.");
  await expect(earlier.locator('li[data-status="chosen"]')).toContainText("Chosen as revision 2");

  // Recreate A on the current design: stud infill with engineered connections (ALT-001 §14.6).
  await staleA.getByRole("button", { name: "Recreate on the current design" }).click();
  const recreated = panel(page).getByTestId("alternatives-open").locator('li[data-origin="recreated"]');
  await expect(recreated).toContainText("Recreated from 'Stud infill walls'");
  await panel(page).getByRole("link", { name: "Compare" }).click();
  await compare(page, 2);
  await expect(cell(page, "cost", 1)).toHaveText("$161,279–$313,323");
  await expect(cell(page, "carbon", 1)).toHaveText("9.4–17.8 t CO2e");
  await page.getByRole("link", { name: "Back to the design" }).click();

  // Undo: the revision before is restored.
  await page.getByTestId("history").locator("li").first().getByRole("button", { name: "Undo to this revision" }).click();
  await page.getByTestId("impact-dialog").getByRole("button", { name: "Confirm" }).click();
  await expect(history).toHaveCount(3);
  await expect(page.getByTestId("estimate-total")).toContainText("$179,558–$352,818");
  expect(external).toEqual([]);
});
