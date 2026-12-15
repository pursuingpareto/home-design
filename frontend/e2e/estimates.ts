/**
 * UI-006 §16: helpers for the specs that set prices or read the estimate's lines. The per-line table moved
 * to the cost Details page (D174), which opens in a new tab, and the price-book form became Your prices
 * (From and an optional To, D175), which closes on save.
 */

import { expect, type Locator, type Page } from "@playwright/test";

const escape = (text: string) => text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

/** Opens Your prices from the cost summary (or from `button`, an editor's pricing note). */
export async function openPrices(page: Page, button?: Locator): Promise<Locator> {
  await (button ?? page.getByTestId("cost-summary").getByRole("button", { name: "Your prices" })).click();
  const editor = page.getByTestId("price-editor");
  await expect(editor).toBeVisible();
  return editor;
}

export async function aboutPrices(editor: Locator, source: string, region: string) {
  await editor.getByLabel("Source of these prices").fill(source);
  await editor.getByLabel("Region").fill(region);
}

/** A line's material From field, by the line's label (a prefix of it for connections, whose label is the description). */
export const material = (editor: Locator, label: string) => editor.getByLabel(new RegExp(`^Material, ${escape(label)}.* from$`));

/** Saves, and waits for the editor to close and the estimate to be re-read. */
export async function savePrices(page: Page, editor: Locator) {
  await editor.getByRole("button", { name: "Save prices" }).click();
  await expect(page.getByTestId("saved-notice")).toHaveText("Saved. The estimate was updated.");
  await expect(editor).toHaveCount(0);
  await expect(page.getByTestId("cost-summary").getByRole("link", { name: "Details" })).toBeVisible();
}

/** Opens a summary's Details page in its new tab. */
export async function openDetails(page: Page, artifact: "checks" | "cost" | "carbon"): Promise<Page> {
  const summary = { checks: "structure-summary", cost: "cost-summary", carbon: "carbon-summary" }[artifact];
  const [details] = await Promise.all([page.waitForEvent("popup"), page.getByTestId(summary).getByRole("link", { name: "Details" }).click()]);
  await expect(details.getByTestId("details-page")).toHaveAttribute("data-artifact", artifact);
  return details;
}

/** The cost Details page's row for a line. */
export const costLine = (details: Page, key: string) => details.getByTestId("estimate-lines").locator(`tr[data-key="${key}"]`);
