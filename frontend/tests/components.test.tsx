import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { AppContext } from "../src/app/context";
import { NO_HIGHLIGHT } from "../src/views/highlight";
import { Plan2dView } from "../src/views/Plan2dView";
import { placeDetails } from "../src/workspace/commands";
import { FootprintEditor } from "../src/workspace/editors/FootprintEditor";
import { ImpactDialog } from "../src/workspace/ImpactDialog";
import { PreliminaryBanner, SchedulePanel } from "../src/workspace/panels";
import { CostSummary } from "../src/estimates/CostSummary";
import { buildPriceBook, initialForm, type PriceForm } from "../src/estimates/PriceEditor";
import { CostDetails } from "../src/details/CostDetails";
import { formatCents } from "../src/units/money";
import { Workspace } from "../src/workspace/Workspace";
import { editorProps } from "./editorProps";
import { fakeApi } from "./fakeApi";
import { catalog, estimateComplete, estimateNone, estimatePartial, fixture, plan, schedule } from "./fixtures";
import type { LegacyPriceBook, PriceBook, StoredPriceBook } from "../src/api/types";

afterEach(cleanup);

describe("Plan2dView", () => {
  it("labels dimensions from value_m and shows every member of each plane", async () => {
    const { container } = render(<Plan2dView plan={plan.payload!} units="imperial" highlight={NO_HIGHLIGHT} showConnections onSelect={() => {}} />);
    expect(screen.getByTestId("dim-footprint-width")).toHaveTextContent(`Width: 36' 0"`);
    expect(screen.getByTestId("dim-footprint-depth")).toHaveTextContent(`Depth: 24' 0"`);
    expect(screen.getByRole("img")).toHaveAccessibleName(`Plan, Level 0. Width 36' 0", Depth 24' 0".`);
    const ids: string[] = [];
    for (const label of ["Level 0", "Level 1", "Eave", "Roof"]) {
      await userEvent.click(screen.getByRole("button", { name: label }));
      container.querySelectorAll("[data-member-id]").forEach((el) => ids.push(el.getAttribute("data-member-id")!));
    }
    // Every role, once (ART-002 §4.1, §9).
    expect(ids.sort()).toEqual(schedule.payload!.members.map((m) => m.member_id).sort());
  });

  it("shows rafters and purlins on the roof tab, with their role styles (UI-003 §4)", async () => {
    const { container } = render(<Plan2dView plan={plan.payload!} units="imperial" highlight={NO_HIGHLIGHT} showConnections onSelect={() => {}} />);
    await userEvent.click(screen.getByRole("button", { name: "Roof" }));
    expect(screen.getByRole("img")).toHaveAccessibleName(/^Plan, Roof\./);
    expect(container.querySelectorAll('line[data-array="rafters"]')).toHaveLength(8);
    expect(container.querySelectorAll('line[data-array="purlins"]')).toHaveLength(12);
    expect(container.querySelectorAll(".member")).toHaveLength(20);
    expect(container.querySelectorAll(".post, .beam")).toHaveLength(0);
  });

  it("reports selection by member ID", async () => {
    const onSelect = vi.fn();
    const { container } = render(<Plan2dView plan={plan.payload!} units="metric" highlight={NO_HIGHLIGHT} showConnections onSelect={onSelect} />);
    const first = container.querySelector("[data-member-id]")!;
    await userEvent.click(first);
    expect(onSelect).toHaveBeenCalledWith({ kind: "member", id: first.getAttribute("data-member-id") });
    expect(screen.getByTestId("dim-footprint-width")).toHaveTextContent("10.973 m");
  });
});

describe("panels", () => {
  it("shows the envelope's preliminary message", () => {
    render(<PreliminaryBanner envelopes={[null, plan]} />);
    const message = plan.warnings.find((w) => w.code === "PRELIMINARY_UNVERIFIED")!.message;
    expect(screen.getByTestId("preliminary-banner")).toHaveTextContent(message);
  });

  // UI-006 §7, §16: EstimatePanel's cases, moved to the cost summary (side column) and the cost Details page.
  it("shows an unavailable estimate as not configured, never a zero total", () => {
    render(<CostSummary estimate={estimateNone} detailsHref={null} onEditPrices={null} />);
    expect(screen.getByTestId("estimate-unavailable")).toHaveTextContent("Costs not configured");
    expect(screen.queryByTestId("estimate-total")).toBeNull();
    expect(screen.getByTestId("cost-summary")).not.toHaveTextContent("$0");
    expect(screen.getByTestId("cost-summary")).toHaveAttribute("data-coverage", "unavailable");
  });

  it("shows a complete estimate's total and book", () => {
    // EST-002 §14: the total range, the categories, the table's source and region, the scope label, TEST_VALUES.
    render(<CostSummary estimate={estimateComplete} detailsHref="#/x" onEditPrices={null} />);
    const totals = estimateComplete.payload!.totals!;
    const dollars = (c: number) => formatCents(Math.round(c / 100) * 100).replace(/\.00$/, "");
    expect(screen.getByTestId("estimate-total")).toHaveTextContent(`Frame and walls: ${dollars(totals.low_minor)}–${dollars(totals.high_minor)}`);
    expect(screen.getByTestId("estimate-coverage")).toHaveTextContent("Includes your prices");
    expect(screen.getByTestId("estimate-coverage")).toHaveTextContent("Test values, not real data, Test region, as of 2026-12-10");
    const categories = screen.getByTestId("estimate-categories");
    expect(within(categories).getByText("Subcontractors").closest("tr")).toHaveTextContent("Excluded: owner-builder");
    expect(within(categories).getByText("Contingency").closest("tr")).toHaveTextContent("(10%–20%)");
    expect(screen.getByTestId("estimate-scope")).toHaveTextContent("Frame and walls only: not the cost of a whole house. Not included: foundation, roofing");
    expect(screen.getByTestId("cost-summary")).toHaveTextContent("Test values, not real data: these prices say nothing about a real building's cost.");
    expect(screen.getByTestId("cost-summary")).toHaveAttribute("data-coverage", "complete");
    // The book's identity is on the Details page.
    render(<CostDetails payload={estimateComplete.payload!} catalog={catalog} units="imperial" />);
    expect(screen.getByTestId("price-book")).toHaveTextContent("Fixture supplier quote");
    expect(screen.getByTestId("estimate-lines")).toBeInTheDocument();
  });

  it("shows a partial estimate's missing items and no sum (D161)", () => {
    render(<CostSummary estimate={estimatePartial} detailsHref={null} onEditPrices={null} />);
    const total = screen.getByTestId("estimate-total");
    expect(total).toHaveTextContent("Partial: no total");
    expect(total).toHaveTextContent(`${estimatePartial.payload!.missing.length} items are missing.`);
    expect(total).toHaveTextContent("Subcontractors: enter an amount or mark it excluded");
    expect(total).toHaveTextContent("Contingency: needs every other category priced or excluded");
    expect(screen.getByTestId("cost-summary")).not.toHaveTextContent("Priced so far");
    expect(within(screen.getByTestId("estimate-categories")).getByText("Contingency").closest("tr")).toHaveTextContent("Missing information (10%–20%)");
    expect(screen.getByTestId("cost-summary")).not.toHaveTextContent("your price");
    expect(screen.getByTestId("estimate-scope")).toHaveTextContent("Frame and walls only");
  });

  it("marks your prices, included labor, and missing information per line", () => {
    const { container } = render(<CostDetails payload={estimateComplete.payload!} catalog={catalog} units="metric" />);
    const joist = [...container.querySelector('tr[data-key="timber.FLOOR_JOIST.4x8"]')!.querySelectorAll("td")].map((td) => td.textContent);
    expect(joist[2]).toMatch(/your price Fixture supplier quote · 2026-11-01 · Chittenden County, VT$/);
    expect(joist[3]).toBe("included");
    const payload = structuredClone(estimatePartial.payload!);
    payload.line_items[0]!.labor = { ...payload.line_items[0]!.labor, status: "missing", from: null, unit_low_minor: null, unit_high_minor: null, low_minor: null, high_minor: null, source: null, as_of: null, region: null };
    const { container: other } = render(<CostDetails payload={payload} catalog={catalog} units="metric" />);
    expect([...other.querySelector(`tr[data-key="${payload.line_items[0]!.key}"]`)!.querySelectorAll("td")][3]).toHaveTextContent("Missing information");
  });

  it("shows connection lines as counts priced each, with the type's description (ART-002 §9)", () => {
    const { container } = render(<CostDetails payload={estimateComplete.payload!} catalog={catalog} units="imperial" />);
    const row = container.querySelector('tr[data-key="connection.PEGGED_MORTISE_TENON"]')!;
    const cells = [...row.querySelectorAll("td")].map((td) => td.textContent);
    const line = estimateComplete.payload!.line_items.find((li) => li.key === "connection.PEGGED_MORTISE_TENON")!;
    expect(cells.slice(0, 2)).toEqual(["Pegged mortise and tenon. Representational only: no capacity, sizes, or fasteners.", "248 each"]);
    // 4500 × 248, a range of zero width, with the book's source, date, and region (AC4-06).
    expect(cells[2]).toBe(`${formatCents(line.material.low_minor!)} $45.00 each your price Fixture supplier quote · 2026-11-01 · Chittenden County, VT`);
    // The test table's labor, with its source, date, and region (AC4-06).
    expect(cells[3]).toBe(`${formatCents(line.labor.low_minor!)}–${formatCents(line.labor.high_minor!)} $200.00–$400.00 each Test values, not real data · 2026-12-10 · Test region`);
    expect(line.material.low_minor).toBe(4500 * 248);
    const timber = [...container.querySelector('tr[data-key="timber.BEAM.8x12"]')!.querySelectorAll("td")].map((td) => td.textContent);
    expect(timber[0]).toBe("Beam 8x12"); // display labels (UI-003 §8.3)
    expect(timber[2]).toMatch(/^\$[\d,]+\.\d\d \$47\.25\/m ≈ \$/);
  });

  it("falls back to the connection type without a catalog", () => {
    const { container } = render(<CostDetails payload={estimateComplete.payload!} catalog={null} units="metric" />);
    expect(container.querySelector('tr[data-key="connection.BRIDLE"] td')).toHaveTextContent("BRIDLE");
  });

  it("lists every schedule member and the aggregates", async () => {
    const onSelect = vi.fn();
    render(<SchedulePanel schedule={schedule} units="imperial" highlight={NO_HIGHLIGHT} onSelect={onSelect} />);
    expect(within(screen.getByTestId("schedule-members")).getAllByRole("row")).toHaveLength(194);
    expect(screen.getByTestId("schedule-aggregates")).toHaveTextContent("Beam8x1234");
    await userEvent.click(within(screen.getByTestId("schedule-members")).getAllByRole("button", { name: /frame\// })[0]!);
    expect(onSelect).toHaveBeenCalledWith({ kind: "member", id: schedule.payload!.members[0]!.member_id }, false);
  });
});

describe("edit flow pieces", () => {
  it("previews with stored values for untouched fields and parsed values for edited ones", async () => {
    const onPreview = vi.fn();
    render(<FootprintEditor {...editorProps(onPreview)} />);
    const width = screen.getByLabelText(/Width/);
    expect(width).toHaveValue(`36' 0"`);
    await userEvent.clear(width);
    await userEvent.type(width, "40'");
    await userEvent.click(screen.getByRole("button", { name: "Preview" }));
    const command = onPreview.mock.calls[0]![0];
    expect(command.args).toEqual({ width_m: 12.192, depth_m: 7.3152 });
    expect(command.base_revision_id).toBe(fixture.snapshot.revision_id);
  });

  it("re-entering the current width sends the stored value exactly (a no-op)", async () => {
    const onPreview = vi.fn();
    render(<FootprintEditor {...editorProps(onPreview)} />);
    const width = screen.getByLabelText(/Width/);
    await userEvent.clear(width);
    await userEvent.type(width, "36'");
    await userEvent.click(screen.getByRole("button", { name: "Preview" }));
    expect(onPreview.mock.calls[0]![0].args.width_m).toBe(10.9728);
  });

  it("shows parse errors without previewing", async () => {
    const onPreview = vi.fn();
    render(<FootprintEditor {...editorProps(onPreview)} />);
    await userEvent.clear(screen.getByLabelText(/Depth/));
    await userEvent.type(screen.getByLabelText(/Depth/), "lots");
    await userEvent.click(screen.getByRole("button", { name: "Preview" }));
    expect(onPreview).not.toHaveBeenCalled();
    expect(screen.getByLabelText(/Depth/)).toHaveAttribute("aria-invalid", "true");
  });

  it("places server details on inputs by path and related_paths (D037)", () => {
    const { byField, other } = placeDetails(
      [
        { path: "entities[x].x_lines", code: "OUT_OF_SUPPORTED_RANGE", related_paths: ["args.width_m", "entities[f].width_m"] },
        { path: "args.depth_m", code: "WRONG_TYPE" },
        { path: "project_id", code: "DANGLING_REFERENCE" },
      ],
      { width: "args.width_m", depth: "args.depth_m" },
    );
    expect(byField.width?.map((d) => d.code)).toEqual(["OUT_OF_SUPPORTED_RANGE"]);
    expect(byField.depth?.map((d) => d.code)).toEqual(["WRONG_TYPE"]);
    expect(other.map((d) => d.code)).toEqual(["DANGLING_REFERENCE"]);
  });

  it("renders the server's impact preview in display units", () => {
    render(<ImpactDialog state={{ step: "review", command: fixture.width_command, preview: fixture.width_preview }} units="imperial" snapshot={fixture.snapshot} onConfirm={() => {}} onCancel={() => {}} />);
    const changes = screen.getByTestId("impact-changes");
    expect(changes).toHaveTextContent(`width_m36' 0"40' 0"`);
    const members = fixture.width_preview.members;
    expect(screen.getByTestId("impact-members")).toHaveTextContent(`${members.added.length} added, ${members.removed.length} removed, ${members.updated.length} updated`);
    expect(screen.getByRole("button", { name: "Confirm" })).toBeEnabled();
  });

  it("lists exactly the impacted artifacts, or says none change (DEP-001 §9.2, UI-003 §9)", () => {
    const { rerender } = render(<ImpactDialog state={{ step: "review", command: fixture.width_command, preview: fixture.width_preview }} units="imperial" snapshot={fixture.snapshot} onConfirm={() => {}} onCancel={() => {}} />);
    expect(screen.getByTestId("impact-artifacts")).toHaveTextContent(/^Updates: 2D plan, 3D model, Timber schedule, Assembly schedule, Estimate\.$/);
    const none = { ...fixture.width_preview, impacted_artifacts: [] };  // e.g. a connection type for a class with no connections
    rerender(<ImpactDialog state={{ step: "review", command: fixture.width_command, preview: none }} units="imperial" snapshot={fixture.snapshot} onConfirm={() => {}} onCancel={() => {}} />);
    expect(screen.getByTestId("impact-artifacts")).toHaveTextContent(/^No derived views or reports change\.$/);
    expect(screen.getByRole("button", { name: "Confirm" })).toBeEnabled();  // still consequential
  });

  it("offers no confirmation for a no-op", () => {
    const noop = { ...fixture.width_preview, is_noop: true, revision_id: null, changes: [], confirmation_required: false };
    render(<ImpactDialog state={{ step: "review", command: fixture.width_command, preview: noop }} units="imperial" onConfirm={() => {}} onCancel={() => {}} />);
    expect(screen.getByRole("heading", { name: "No changes" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Confirm" })).toBeNull();
  });
});

function point(key: string, unit: "m" | "m2" | "each", cents: number): PriceBook["rows"][number] {
  return { key, unit, material: { low_minor: cents, high_minor: cents }, labor: null, source: null, as_of: null, note: null };
}

function legacy(rows: LegacyPriceBook["rows"]): StoredPriceBook {
  const book: LegacyPriceBook = { currency: "USD", as_of: "2026-11-01", source: "VS-01 quote", geography: "VT", rows };
  return { ...fixture.price_book, book };
}

/** The form with one line's material typed as From (and To). */
export function typed(form: PriceForm, key: string, from: string, to = ""): PriceForm {
  return { ...form, rows: form.rows.map((r) => (r.key === key ? { ...r, material: { ...r.material, from, to, dirty: true } } : r)) };
}

// UI-006 §16: PriceBookForm's cases, moved to the Your prices editor with the same expectations.
describe("Your prices: the lines (UI-001 §5.1, moved to UI-006 §9.1)", () => {
  const meta = { source: " Quote ", geography: "VT", as_of: "2026-11-01" };
  const form = { ...initialForm(estimateNone.payload!, null, "imperial", catalog), meta };
  const rows = form.rows;
  const firstTimber = rows.find((r) => r.unit === "m")!.key;
  const pmt = rows.findIndex((r) => r.key === "connection.PEGGED_MORTISE_TENON");

  it("builds rows from the estimate's line items", () => {
    expect(rows.map((r) => r.key)).toEqual(estimateNone.payload!.line_items.map((li) => li.key));
    expect(rows.map((r) => r.unit)).toEqual(estimateNone.payload!.line_items.map((li) => li.quantity_unit));
    expect(rows[pmt]!.label).toBe("Pegged mortise and tenon. Representational only: no capacity, sizes, or fasteners.");
    expect(buildPriceBook(form, "imperial")!.book).toEqual({
      format: 2, currency: "USD", as_of: "2026-11-01", source: "Quote", geography: "VT", rows: [],
      allowances: { subcontractors: null, site_work: null, permits: null }, contingency: null, labor_excluded: null,
    });
  });

  it("converts per-foot prices half-even and leaves blank rows out (partial)", () => {
    const edited = typed(form, firstTimber, "10.00");
    expect(buildPriceBook(edited, "imperial")!.book.rows).toEqual([point(firstTimber, "m", 3281)]);
    expect(buildPriceBook(edited, "metric")!.book.rows[0]!.material).toEqual({ low_minor: 1000, high_minor: 1000 });
  });

  it("takes per-piece prices for each rows, with no unit conversion (ART-002 §9)", () => {
    const edited = typed(form, "connection.PEGGED_MORTISE_TENON", "45.00");
    for (const units of ["imperial", "metric"] as const) {
      expect(buildPriceBook(edited, units)!.book.rows).toEqual([point("connection.PEGGED_MORTISE_TENON", "each", 4500)]);
    }
    const stored = legacy([{ key: "connection.PEGGED_MORTISE_TENON", unit: "each", unit_price_minor: 4500 }]); // a VS-01 book (D162)
    for (const units of ["imperial", "metric"] as const) {
      expect(initialForm(estimateNone.payload!, stored, units, catalog).rows[pmt]!.material.from).toBe("45.00");
    }
  });

  it("keeps untouched stored prices exactly and keeps unused rows with their unit", () => {
    // EST-002 §14: every other part of a stored book (labor, allowances, contingency, labor exclusion) is kept too.
    const base = fixture.price_book.book as PriceBook;
    const extra: PriceBook["rows"] = [
      { key: "timber.RAFTER.4x8", unit: "m", material: { low_minor: 999, high_minor: 999 }, labor: null, source: null, as_of: null, note: null },
      { key: "connection.STEEL_KNIFE_PLATE", unit: "each", material: { low_minor: 12000, high_minor: 14000 }, labor: "included", source: "Quote 7", as_of: "2026-11-02", note: "n" },
    ];
    const withLabor = base.rows.map((r) => (r.key === "timber.BEAM.8x12" ? { ...r, labor: { low_minor: 8000, high_minor: 8000 }, source: "Framer" } : r));
    const book: PriceBook = { ...base, rows: [...withLabor, ...extra], contingency: { low_bp: 1500, high_bp: 1500, source: "Our choice" }, labor_excluded: { reason: "own labor" } };
    const stored: StoredPriceBook = { ...fixture.price_book, book };
    const loaded = initialForm(estimateNone.payload!, stored, "imperial", catalog);
    expect(loaded.rows.filter((r) => r.unused).map((r) => [r.key, r.unit])).toEqual([["timber.RAFTER.4x8", "m"], ["connection.STEEL_KNIFE_PLATE", "each"]]);
    const built = buildPriceBook(loaded, "imperial")!.book;
    const order = (key: string) => loaded.rows.findIndex((r) => r.key === key);
    expect(built.rows).toEqual([...book.rows].sort((a, b) => order(a.key) - order(b.key)));
    expect([built.allowances, built.contingency, built.labor_excluded]).toEqual([book.allowances, book.contingency, book.labor_excluded]);
    // Clearing the beam's material keeps its labor and drops only the material ("your price" goes back to the table).
    const cleared = typed(loaded, "timber.BEAM.8x12", "");
    expect(buildPriceBook(cleared, "imperial")!.book.rows.find((r) => r.key === "timber.BEAM.8x12")).toMatchObject({
      material: null, labor: { low_minor: 8000, high_minor: 8000 }, source: "Framer",
    });
  });

  it("reads a stored VS-01 book as material prices and saves it in format 2 (D162)", () => {
    const stored = legacy([{ key: "timber.BEAM.8x12", unit: "m", unit_price_minor: 4725 }]);
    const loaded = initialForm(estimateNone.payload!, stored, "metric", catalog);
    expect(loaded.rows.find((r) => r.key === "timber.BEAM.8x12")!.material.from).toBe("47.25");
    const built = buildPriceBook(loaded, "metric")!.book;
    expect(built.format).toBe(2);
    expect(built.rows).toEqual([point("timber.BEAM.8x12", "m", 4725)]);
  });

  it("rejects an invalid price", () => {
    expect(buildPriceBook(typed(form, firstTimber, "1.234"), "imperial")).toBeNull();
  });
});

describe("Workspace with the real client over a fake server", () => {
  it("pairs both views for one revision and shows statuses and history", async () => {
    const { api, calls } = fakeApi();
    render(
      <AppContext.Provider value={{ api, units: "imperial", setUnits: () => {}, signOut: () => {} }}>
        <Workspace projectId={fixture.project.project_id} revisionId={null} />
      </AppContext.Provider>,
    );
    const views = await screen.findByTestId("views-paired");
    expect(views).toHaveAttribute("data-source-revision-id", fixture.project.head_revision_id);
    await waitFor(() => expect(screen.getByTestId("status-preliminary_estimate")).toHaveTextContent("CURRENT")); // partial, on the test table
    expect(screen.getByTestId("revision-kind")).toHaveTextContent("Head");
    expect(screen.getByTestId("status-plan2d")).toHaveTextContent("CURRENT");
    expect(screen.getByTestId("history")).toHaveTextContent("1. CreateReferenceProject");
    expect(views.querySelector(".mesh3d")).toHaveAttribute("data-member-count", "193");
    expect(calls.every((c) => !c.path.includes("token"))).toBe(true);
  });

  it("previews a width change through the API and shows the impact", async () => {
    const { api, calls } = fakeApi();
    render(
      <AppContext.Provider value={{ api, units: "imperial", setUnits: () => {}, signOut: () => {} }}>
        <Workspace projectId={fixture.project.project_id} revisionId={null} />
      </AppContext.Provider>,
    );
    const width = await screen.findByRole("textbox", { name: /Width/ });
    await waitFor(() => expect(width).toBeEnabled());
    await userEvent.clear(width);
    await userEvent.type(width, "40'");
    await userEvent.click(screen.getByRole("button", { name: "Preview" }));
    expect(await screen.findByTestId("impact-dialog")).toHaveTextContent("Review the impact");
    const preview = calls.find((c) => c.path.endsWith("/commands/preview"))!;
    expect((preview.body as { args: unknown }).args).toEqual({ width_m: 12.192, depth_m: 7.3152 });
  });
});
