/**
 * UI-005 §16 test 10 (AC3-10, and the browser parts of AC3-01, AC3-03, AC3-04, AC3-05, AC3-07) in a real
 * browser against a real API with the scripted engine (`HOMEDESIGN_AI_ENGINE=scripted`, playwright.config.ts):
 * request, review, approve, undo; an all-routine proposal still needs Approve, and reject; invalid then a
 * follow-up; out of date; partial and no change; and the list after a reload. The counts are UI-005 §12's.
 * The timings of §13: Approve until the head's views show the result is gated at D063's 10 s (median of 5, no
 * retries; D123, TEST-004 §8.5); the three Send timings are printed, not gated. If a CI median passes half its
 * ceiling, report it to the product owner rather than raising the ceiling (D063).
 */

import { expect, test, type Page } from "@playwright/test";

import { TOKENS } from "../playwright.config";

async function newProject(page: Page) {
  await page.goto("/#/projects");
  await page.getByLabel("Development token").fill(TOKENS.a);
  await page.getByRole("button", { name: "Sign in" }).click();
  await page.getByRole("button", { name: "Create Reference House 001" }).click();
  await expect(page.getByTestId("views-paired")).toBeVisible();
  await expect(page.getByTestId("proposal-panel")).toHaveAttribute("data-ai-engine", "scripted");
}

const panel = (page: Page) => page.getByTestId("proposal-panel");
const card = (page: Page) => page.getByTestId("proposal-card");
const review = (page: Page) => page.getByTestId("proposal-review");
const views = (page: Page) => page.locator("section.views");
const mesh = (page: Page) => page.locator("figure.mesh3d");
const history = (page: Page) => page.getByTestId("history").locator("li");
const dialog = (page: Page) => page.getByTestId("impact-dialog");
const revision = (page: Page, n: number) => expect(page.getByTestId("revision-label")).toContainText(`Revision ${n} `);
const steps = (page: Page) => card(page).getByTestId("proposal-steps").locator("li");

/** Type a request and send it; resolves when its card shows. */
async function ask(page: Page, text: string) {
  await panel(page).getByRole("textbox").fill(text);
  await panel(page).getByRole("button", { name: "Send" }).click();
  await expect(card(page).getByTestId("proposal-request")).toHaveText(text);
}

function report(what: string, ms: number) {
  console.log(`[UI-005 timing] ${what}: ${ms} ms`);
}

// D123: D063's form, as walls.spec.ts gates D090's browser checks.
const RUNS = 5;
const median = (values: number[]) => [...values].sort((a, b) => a - b)[Math.floor(values.length / 2)] ?? Number.NaN;
const budget = (what: string, times: number[], ceilingMs: number) => {
  const m = median(times);
  console.log(`[budget] ${what}: median ${m} ms of ${times.length} (${times.join(", ")} ms), ${Math.round((100 * m) / ceilingMs)}% of the ${ceilingMs / 1000} s ceiling`);
  expect(m, `${what}: median ${m} ms is over the ${ceilingMs} ms budget (D123)`).toBeLessThanOrEqual(ceilingMs);
};

test.describe("10. end to end (§16)", () => {
  test("request, review, approve, undo (AC3-10, AC3-04, AC3-05)", async ({ page }) => {
    await newProject(page);
    await ask(page, "Switch to stud infill and make it 40 feet wide");
    await expect(card(page).getByTestId("proposal-explanation")).toContainText("Written by the AI; not checked");
    await expect(card(page).getByTestId("proposal-explanation")).toContainText("Switches every wall to the stud-infill assembly");
    await expect(steps(page)).toHaveCount(2);
    await expect(steps(page).nth(0)).toHaveAttribute("data-classification", "consequential");
    await expect(steps(page).nth(1)).toHaveAttribute("data-classification", "consequential");
    await expect(steps(page).nth(0)).toContainText("Switch every wall to Stud infill");
    await expect(steps(page).nth(1)).toContainText(`Set the footprint to 40' 0" × 24' 0"`);
    await expect(review(page).getByTestId("impact-members")).toHaveText("Timber members: 6 added, 0 removed, 155 updated.");
    await expect(review(page).getByTestId("impact-connections")).toHaveText("Connections: 12 added, 0 removed, 240 updated.");
    await expect(review(page).getByTestId("impact-walls")).toHaveText("Walls: 0 added, 0 removed, 20 updated.");
    await expect(review(page).getByTestId("impact-wall-framing")).toHaveText("Wall framing: 258 added, 79 removed, 0 updated.");
    await expect(review(page).getByTestId("impact-artifacts")).toHaveText("Updates: 2D plan, 3D model, Timber schedule, Assembly schedule, Estimate.");
    // The candidate's views, then Before (the head's).
    await expect(views(page)).toHaveAttribute("data-candidate", "after");
    await expect(mesh(page)).toHaveAttribute("data-framing-count", "258");
    const candidateRevision = await views(page).getAttribute("data-source-revision-id");
    await page.getByTestId("candidate-banner").getByRole("button", { name: "Before" }).click();
    await expect(views(page)).toHaveAttribute("data-candidate", "before");
    await expect(mesh(page)).toHaveAttribute("data-framing-count", "79");
    // Making the proposal changed nothing (AC3-01).
    await expect(history(page)).toHaveCount(1);
    await revision(page, 1);

    await card(page).getByRole("button", { name: "Approve" }).click();
    await expect(history(page)).toHaveCount(2);
    await expect(history(page).nth(1)).toContainText("2. AI proposal: “Switch to stud infill and make it 40 feet wide”");
    await expect(card(page).getByTestId("proposal-status")).toHaveText("Applied as revision 2");
    await expect(views(page)).not.toHaveAttribute("data-candidate", /.*/);
    await expect(mesh(page)).toHaveAttribute("data-framing-count", "258");
    // The commit created exactly the revision the candidate's views showed (one command_id per review).
    await expect(views(page)).toHaveAttribute("data-source-revision-id", candidateRevision!);

    await card(page).getByRole("button", { name: "Undo" }).click();
    await expect(dialog(page)).toBeVisible();
    await dialog(page).getByRole("button", { name: "Confirm" }).click();
    await revision(page, 3);
    await expect(mesh(page)).toHaveAttribute("data-framing-count", "79");
    await expect(card(page).getByTestId("proposal-status")).toHaveText("Applied as revision 2");
  });

  test("an all-routine proposal still needs Approve, and Reject changes nothing (AC3-03)", async ({ page }) => {
    await newProject(page);
    await ask(page, "Move the first window 10 cm");
    await expect(steps(page)).toHaveCount(1);
    await expect(steps(page).first()).toHaveAttribute("data-classification", "routine");
    await expect(card(page).getByRole("button", { name: "Approve" })).toBeVisible();
    await expect(history(page)).toHaveCount(1);
    await card(page).getByRole("button", { name: "Reject" }).click();
    await expect(card(page).getByTestId("proposal-status")).toHaveText("Rejected");
    await expect(card(page).getByRole("button", { name: "Approve" })).toHaveCount(0);
    await expect(history(page)).toHaveCount(1);
    await revision(page, 1);
  });

  test("invalid, then a follow-up after one repair", async ({ page }) => {
    await newProject(page);
    await ask(page, "Make it 90 feet wide");
    await expect(card(page).getByTestId("proposal-status")).toHaveText("Could not make a valid change");
    const details = card(page).getByTestId("invalid-details").locator("li");
    await expect(details).toHaveCount(2);
    await expect(details.nth(0)).toContainText(/^Step 1: /);
    await expect(details.nth(1)).toContainText(/^Step 1: /);
    await expect(card(page).getByTestId("invalid-details")).toContainText(`Footprint · width: Outside the supported range (OUT_OF_SUPPORTED_RANGE), 90' 0"`);
    await card(page).getByRole("button", { name: "Follow up" }).click();
    await expect(panel(page)).toContainText("Follow up on: “Make it 90 feet wide”");
    await ask(page, "Make it 90 feet wide, or as wide as allowed");
    await expect(card(page)).toHaveAttribute("data-thread-position", "2");
    await expect(card(page)).toHaveAttribute("data-status", "open");
    await expect(card(page).getByTestId("proposal-repairs")).toContainText("The server refused the AI's first attempt; this is its corrected answer.");
    await expect(steps(page).first()).toContainText(`Set the footprint to 72' 0" × `);
    await expect(card(page).getByTestId("proposal-thread")).toContainText("Earlier in this thread:");
  });

  test("out of date after an edit; Ask again fills the box as a follow-up", async ({ page }) => {
    await newProject(page);
    const sent = Date.now();
    await ask(page, "Remove every window");
    const shown = Date.now();
    await expect(review(page).getByTestId("removed-openings")).toContainText("These 19 openings will be removed. Undo restores them.");
    await expect(review(page).getByTestId("removed-openings").locator("li")).toHaveCount(19);
    const impact = Date.now();
    await expect(views(page)).toHaveAttribute("data-candidate", "after");
    await expect(mesh(page)).toHaveAttribute("data-framing-count", "3");
    const viewsShown = Date.now();
    report("Remove every window: Send until the card shows", shown - sent);
    report("Remove every window: Send until its impact shows", impact - sent);
    report("Remove every window: Send until its views show", viewsShown - sent);
    await expect(steps(page)).toHaveCount(19);

    // Change the footprint in the Footprint tab (preview and confirm).
    await page.getByRole("tab", { name: "Footprint" }).click();
    await page.getByRole("textbox", { name: /Width/ }).fill("38'");
    await page.getByRole("tabpanel").getByRole("button", { name: "Preview" }).click();
    await dialog(page).getByRole("button", { name: "Confirm" }).click();
    await revision(page, 2);
    await expect(card(page).getByTestId("proposal-status")).toHaveText("Out of date: the project changed after this proposal was made");
    await expect(card(page).getByRole("button", { name: "Approve" })).toHaveCount(0);
    await card(page).getByRole("button", { name: "Ask again" }).click();
    await expect(panel(page).getByRole("textbox")).toHaveValue("Remove every window");
    await expect(panel(page)).toContainText("Follow up on: “Remove every window”");
  });

  test("partial and no change; the list survives a reload, newest first", async ({ page }) => {
    await newProject(page);
    await ask(page, "Add a window and a bathroom");
    await expect(card(page).getByTestId("proposal-unsupported")).toContainText("Not done: a bathroom.");
    await expect(steps(page)).toHaveCount(1);
    await ask(page, "Add a bathroom");
    await expect(card(page).getByTestId("proposal-status")).toHaveText("No change");
    await expect(card(page).getByTestId("proposal-no-change")).toContainText("No change: Rooms are not part of the model yet");
    await expect(card(page).getByTestId("proposal-warnings").locator("li")).toHaveCount(2);

    await page.reload();
    const entries = panel(page).getByTestId("proposal-list").locator("li");
    await expect(entries).toHaveCount(2);
    await expect(entries.nth(0)).toContainText("Add a bathroom");
    await expect(entries.nth(0)).toContainText("No change");
    await expect(entries.nth(1)).toContainText("Add a window and a bathroom");
    await expect(entries.nth(1)).toContainText("Open: waiting for your decision");
    await expect(card(page).getByTestId("proposal-request")).toHaveText("Add a bathroom"); // the route keeps the card open
  });

  test("approving the largest scripted proposal: Approve until the head's views show the result, within 10 s (D123)", async ({ page }) => {
    test.setTimeout(300_000);
    const times: number[] = [];
    for (let i = 0; i < RUNS; i++) {
      // A proposal is applied once, so one project per run; the first run signs in.
      if (i === 0) await newProject(page);
      else {
        await page.goto("/#/projects");
        await page.getByRole("button", { name: "Create Reference House 001" }).click();
        await expect(page.getByTestId("views-paired")).toBeVisible();
        await expect(panel(page)).toHaveAttribute("data-ai-engine", "scripted");
      }
      await ask(page, "Remove every window");
      await expect(mesh(page)).toHaveAttribute("data-framing-count", "3");
      const start = Date.now();
      await card(page).getByRole("button", { name: "Approve" }).click();
      await expect(card(page).getByTestId("proposal-status")).toHaveText("Applied as revision 2");
      await expect(views(page)).not.toHaveAttribute("data-candidate", /.*/);
      await expect(mesh(page)).toHaveAttribute("data-framing-count", "3");
      const elapsed = Date.now() - start;
      times.push(elapsed);
      report("Remove every window: Approve until the head's views show the result", elapsed);
    }
    budget("browser: Remove every window, Approve pressed until the head's views show the result", times, 10_000);
  });
});
