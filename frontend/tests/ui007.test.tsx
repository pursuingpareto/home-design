/**
 * UI-007 §19, Vitest tests 1–14 and 16, against the captured fixture (ALT-001 §14's test data, `ui007` in the fixture)
 * through the fake API and the real client. One `describe` per test number (§16, for TEST-005's traceability). Test 15
 * is `e2e/alternatives.spec.ts`; test 17 is every earlier file, unchanged but for §17's routes in the fake API.
 */

import { readFileSync } from "node:fs";
import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { AlternativeWorkspace } from "../src/alternatives/AlternativeWorkspace";
import { ComparisonPage } from "../src/alternatives/ComparisonPage";
import { tonnesToKg, uToSi } from "../src/alternatives/TargetsEditor";
import { mapStepPaths, NOOP_TEXT, STEP_COUNT_TEXT, VERSION_CONFLICT_TEXT } from "../src/alternatives/useAlternativeFlow";
import { CHOOSE_NOOP, OUT_OF_DATE_CHOICE } from "../src/alternatives/useChoose";
import { EMPTY_TEXT, LIMIT_TEXT, NO_OFFERS_TEXT, OUT_OF_DATE_TEXT, TARGETS_SAVED_TEXT } from "../src/alternatives/words";
import { ApiError } from "../src/api/client";
import type { Alternative, AlternativeList, Comparison, ProposalRecord } from "../src/api/types";
import { AppContext, type Handoff } from "../src/app/context";
import { href, parseRoute, useRoute } from "../src/app/routing";
import { DetailsPage } from "../src/details/DetailsPage";
import { ReadinessPage } from "../src/details/ReadinessPage";
import type { UnitSystem } from "../src/units/length";
import { R_IP_PER_SI } from "../src/units/thermal";
import { Workspace } from "../src/workspace/Workspace";
import { fakeApi, type Call } from "./fakeApi";
import { fixture, ui007 as u } from "./fixtures";

vi.mock("../src/site/LeafletMap", async () => {
  const { MapStub } = await import("./mapStub");
  return { default: MapStub, LeafletMap: MapStub };
});

// Each case renders a whole page (the 3D view, 193 member rows): under a full parallel run they can pass 5 s.
vi.setConfig({ testTimeout: 20_000 });

const projectId = fixture.project.project_id;
const base = `/api/v1/projects/${projectId}`;
const head = fixture.project.head_revision_id;
type Reply = { status: number; body: unknown; headers?: Record<string, string> };
type Override = (call: Call) => Reply | undefined | Promise<Reply | undefined>;
const ok = (body: unknown, status = 200): Reply => ({ status, body });
const path = (call: Call): string => call.path.split("?")[0] ?? "";
const isGet = (call: Call, p: string) => call.method === "GET" && path(call) === p;
const isPost = (call: Call, p: string) => call.method === "POST" && path(call) === p;
const captured = (c: { status: number; body: unknown }): Reply => ({ status: c.status, body: c.body });
const chain =
  (...overrides: Override[]): Override =>
  async (call) => {
    for (const o of overrides) {
      const reply = await o(call);
      if (reply) return reply;
    }
    return undefined;
  };
const A = u.alternative_a;
const B = u.alternative_b;
const USER = u.alternative_user_appended;
const KEY = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;

/** Summaries of open records, as the list serves them (newest first). */
const listOf = (...records: Alternative[]): AlternativeList => ({
  alternatives: records.map(({ steps: _s, version: _v, version_created_at: _c, change: _ch, replayed: _r, ...summary }) => summary),
  next_before: null,
});
const withList = (list: AlternativeList): Override => (call) => (isGet(call, `${base}/alternatives`) ? ok(list) : undefined);
const withRecord =
  (record: Alternative): Override =>
  (call) =>
    isGet(call, `${base}/alternatives/${record.alternative_id}`) ? ok(record) : undefined;
const withComparison = (c: Comparison): Override => (call) => (isGet(call, `${base}/comparison`) ? ok(c) : undefined);

beforeEach(() => {
  localStorage.clear();
  sessionStorage.clear();
  window.location.hash = "";
});
afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.restoreAllMocks();
  window.location.hash = "";
});

const noop = () => {};

function Harness({ api, units }: { api: ReturnType<typeof fakeApi>["api"]; units: UnitSystem }) {
  const route = useRoute();
  const [handoff, setHandoff] = useState<Handoff | null>(null);
  let page = null;
  if (route.name === "workspace")
    page = <Workspace key={`${route.projectId}/${route.revisionId ?? "head"}`} projectId={route.projectId} revisionId={route.revisionId} proposalId={route.proposalId ?? null} />;
  else if (route.name === "compare") page = <ComparisonPage projectId={route.projectId} />;
  else if (route.name === "alternative") page = <AlternativeWorkspace key={route.alternativeId} projectId={route.projectId} alternativeId={route.alternativeId} />;
  else if (route.name === "alternative-details")
    page = <DetailsPage projectId={route.projectId} revisionId={null} artifact={route.artifact} alternativeId={route.alternativeId} version={route.version} />;
  else if (route.name === "details") page = <DetailsPage projectId={route.projectId} revisionId={route.revisionId} artifact={route.artifact} />;
  else if (route.name === "readiness") page = <ReadinessPage projectId={route.projectId} revisionId={route.revisionId} />;
  return <AppContext.Provider value={{ api, units, setUnits: noop, signOut: noop, handoff, setHandoff }}>{page}</AppContext.Provider>;
}

function renderApp({ override, units = "imperial", hash }: { override?: Override; units?: UnitSystem; hash?: string } = {}) {
  window.location.hash = hash ?? href({ name: "workspace", projectId, revisionId: null });
  const { api, calls } = fakeApi(override);
  const view = render(<Harness api={api} units={units} />);
  return { calls, api, view };
}

const panel = () => screen.findByTestId("alternatives-panel");
const entry = (id: string, status: string) => document.querySelector<HTMLElement>(`[data-alternative-id="${id}"][data-status="${status}"]`)!;
const comparePage = () => href({ name: "compare", projectId });
const altPage = (alternativeId: string) => href({ name: "alternative", projectId, alternativeId });
const readyComparison = async () => {
  const table = await screen.findByTestId("comparison");
  await waitFor(() => expect(table).toHaveAttribute("data-state", "current"));
  return table;
};
const cell = (row: string, column: number) => screen.getByTestId("comparison").querySelector<HTMLElement>(`td[data-row="${row}"][data-column="${column}"]`)!;

// --- 1 ----------------------------------------------------------------------------------------------------------------------

describe("UI-007 test 1: the list (AC4-07)", () => {
  it("words each status with its buttons, and the origins", async () => {
    renderApp({ override: (call) => (isGet(call, `${base}/alternatives`) ? ok(u.alternative_list) : isGet(call, `${base}/revisions`) ? ok({ revisions: u.revisions_after_choose_b }) : undefined) });
    await panel();
    const [recreated, user, kept, chosen, outOfDate] = u.alternative_list.alternatives;
    await waitFor(() => expect(entry(recreated!.alternative_id, "open")).not.toBeNull());
    const open = entry(recreated!.alternative_id, "open");
    expect(open).toHaveAttribute("data-origin", "recreated");
    expect(open).toHaveTextContent("Stud infill walls");
    expect(open).toHaveTextContent("Recreated from 'Stud infill walls' · 1 change");
    expect(within(open).getByRole("link", { name: "Edit" })).toHaveAttribute("href", altPage(recreated!.alternative_id));
    expect(within(open).getByRole("button", { name: "Discard" })).toBeInTheDocument();

    const earlier = screen.getByTestId("alternatives-earlier");
    expect(earlier).not.toHaveAttribute("open"); // closed by default
    const stale = entry(user!.alternative_id, "out_of_date");
    expect(stale).toHaveAttribute("data-origin", "user");
    expect(stale).toHaveTextContent("Made by you");
    expect(stale).toHaveTextContent(OUT_OF_DATE_TEXT);
    expect(within(stale).getByRole("button", { name: "Recreate on the current design" })).toBeInTheDocument();
    expect(within(stale).getByRole("button", { name: "Discard" })).toBeInTheDocument();
    const keptEntry = entry(kept!.alternative_id, "discarded");
    expect(keptEntry).toHaveTextContent("From an AI proposal");
    expect(within(keptEntry).getByRole("link", { name: "From an AI proposal" })).toHaveAttribute("href", href({ name: "workspace", projectId, revisionId: null, proposalId: kept!.origin.proposal_id! }));
    expect(keptEntry).toHaveTextContent("Discarded");
    const chosenEntry = entry(chosen!.alternative_id, "chosen");
    expect(chosenEntry).toHaveTextContent("Ready-made");
    expect(within(chosenEntry).getByRole("link", { name: "Chosen as revision 2" })).toHaveAttribute("href", href({ name: "workspace", projectId, revisionId: chosen!.revision_id! }));
    expect(entry(outOfDate!.alternative_id, "out_of_date")).toHaveTextContent("Ready-made");
    // Earlier ones newest first, as served.
    expect([...earlier.querySelectorAll("li[data-alternative-id]")].map((li) => li.getAttribute("data-status"))).toEqual(["out_of_date", "discarded", "chosen", "out_of_date"]);
  });

  it("lists open alternatives oldest first", async () => {
    renderApp({ override: withList(listOf(B, A)) }); // the list is newest first
    await panel();
    await waitFor(() => expect(screen.getByTestId("alternatives-open").querySelectorAll("li")).toHaveLength(2));
    expect([...screen.getByTestId("alternatives-open").querySelectorAll("li")].map((li) => li.getAttribute("data-alternative-id"))).toEqual([A.alternative_id, B.alternative_id]);
  });

  it("shows the empty state with the buttons", async () => {
    renderApp();
    const p = await panel();
    expect(await screen.findByTestId("alternatives-empty")).toHaveTextContent(EMPTY_TEXT);
    expect(within(p).getByRole("button", { name: "New alternative" })).toBeInTheDocument();
    expect(within(p).getByRole("link", { name: "Compare" })).toBeInTheDocument();
    expect(within(p).getByRole("button", { name: "Your targets" })).toBeInTheDocument();
  });

  it("is not shown on a historical revision", async () => {
    renderApp({ hash: href({ name: "workspace", projectId, revisionId: head }) + "x", override: (call) => (isGet(call, `${base}/revisions`) ? ok({ revisions: u.revisions_after_choose_b }) : undefined) });
    cleanup();
    renderApp({ hash: href({ name: "workspace", projectId, revisionId: u.revisions_after_choose_b[0]!.revision_id }), override: (call) => (isGet(call, `${base}/revisions`) ? ok({ revisions: u.revisions_after_choose_b }) : isGet(call, base) ? ok({ ...fixture.project, head_revision_id: u.revisions_after_choose_b[1]!.revision_id }) : undefined) });
    await screen.findByTestId("historical-notice");
    expect(screen.queryByTestId("alternatives-panel")).toBeNull();
  });
});

// --- 2 ----------------------------------------------------------------------------------------------------------------------

describe("UI-007 test 2: New alternative", () => {
  it("prefills the name, requires 1–80 characters, and opens the new alternative's route on 201", async () => {
    const { calls } = renderApp();
    const p = await panel();
    await screen.findByTestId("alternatives-empty");
    await userEvent.click(within(p).getByRole("button", { name: "New alternative" }));
    const name = screen.getByLabelText("Name");
    expect(name).toHaveValue("Alternative 1");
    await userEvent.clear(name);
    expect(screen.getByText("Enter a name.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Make it" })).toBeDisabled();
    await userEvent.click(name);
    await userEvent.paste("x".repeat(81));
    expect(screen.getByText("At most 80 characters.")).toBeInTheDocument();
    await userEvent.clear(name);
    await userEvent.type(name, "Wider house");
    await userEvent.click(screen.getByRole("button", { name: "Make it" }));
    await waitFor(() => expect(window.location.hash).toBe(altPage(u.alternative_user.alternative_id)));
    const post = calls.filter((c) => isPost(c, `${base}/alternatives`));
    expect(post).toHaveLength(1);
    expect(post[0]!.body).toEqual({ label: "Wider house", origin: { kind: "user" }, request_key: expect.stringMatching(KEY) });
  });

  it("retries a network failure with the same request key", async () => {
    let attempts = 0;
    const { calls } = renderApp({ override: (call) => (isPost(call, `${base}/alternatives`) && attempts++ === 0 ? { status: 0, body: null } : undefined) });
    const p = await panel();
    await screen.findByTestId("alternatives-empty");
    await userEvent.click(within(p).getByRole("button", { name: "New alternative" }));
    await userEvent.click(screen.getByRole("button", { name: "Make it" }));
    await waitFor(() => expect(window.location.hash).toBe(altPage(u.alternative_user.alternative_id)));
    const keys = calls.filter((c) => isPost(c, `${base}/alternatives`)).map((c) => (c.body as { request_key: string }).request_key);
    expect(keys).toHaveLength(2);
    expect(keys[0]).toBe(keys[1]);
  });

  it("disables every making button at the limit, with its sentence", async () => {
    renderApp({ override: withList(listOf(u.alternative_kept, B, A)) });
    const p = await panel();
    await waitFor(() => expect(screen.getByTestId("alternatives-limit")).toHaveTextContent(LIMIT_TEXT));
    expect(within(p).getByRole("button", { name: "New alternative" })).toBeDisabled();
    for (const button of within(p).getAllByTestId("ready-made")) expect(button).toBeDisabled();
  });

  it("shows the limit's sentence for a raced 422 ALTERNATIVE_LIMIT", async () => {
    renderApp({ override: (call) => (isPost(call, `${base}/alternatives`) ? captured(u.error_alternative_limit) : undefined) });
    const p = await panel();
    await screen.findByTestId("alternatives-empty");
    await userEvent.click(within(p).getByRole("button", { name: "New alternative" }));
    await userEvent.click(screen.getByRole("button", { name: "Make it" }));
    expect(await screen.findByTestId("alternatives-limit")).toHaveTextContent(LIMIT_TEXT);
    expect(window.location.hash).toBe(href({ name: "workspace", projectId, revisionId: null }));
  });
});

// --- 3 ----------------------------------------------------------------------------------------------------------------------

describe("UI-007 test 3: ready-made alternatives (AC4-07, D180)", () => {
  it("offers one button per offer with its label and what it changes", async () => {
    renderApp();
    await panel();
    const buttons = await screen.findAllByTestId("ready-made");
    expect(buttons.map((b) => [b.textContent, b.getAttribute("data-kind")])).toEqual([
      ["Stud infill walls", "other_wall_assembly"],
      ["All engineered connections", "engineered_connections"],
    ]);
    expect(screen.getAllByTestId("ready-made-description").map((d) => d.textContent)).toEqual([
      "Every wall uses stud infill (1 change).",
      "Every joint type that is not engineered becomes its engineered choice (7 changes).",
    ]);
  });

  it("creates it in one click with the offer's kind and a fresh key, and sends no steps", async () => {
    const { calls } = renderApp();
    await panel();
    const [stud, engineered] = await screen.findAllByTestId("ready-made");
    await userEvent.click(stud!);
    await userEvent.click(engineered!);
    await waitFor(() => expect(calls.filter((c) => isPost(c, `${base}/alternatives`))).toHaveLength(2));
    const bodies = calls.filter((c) => isPost(c, `${base}/alternatives`)).map((c) => c.body as Record<string, unknown>);
    expect(bodies[0]).toEqual({ label: "Stud infill walls", origin: { kind: "ready_made", ready_made: "other_wall_assembly" }, request_key: expect.stringMatching(KEY) });
    expect(bodies[1]).toEqual({ label: "All engineered connections", origin: { kind: "ready_made", ready_made: "engineered_connections" }, request_key: expect.stringMatching(KEY) });
    expect(bodies[0]!.request_key).not.toBe(bodies[1]!.request_key);
    expect(calls.some((c) => path(c).startsWith(`${base}/commands`))).toBe(false); // nothing is chosen
    expect(window.location.hash).toBe(href({ name: "workspace", projectId, revisionId: null }));
  });

  it("lists the changes in words under Show the changes", async () => {
    renderApp();
    await panel();
    await screen.findAllByTestId("ready-made");
    await userEvent.click(screen.getByRole("button", { name: "Show the changes" }));
    const steps = screen.getByTestId("ready-made-steps").querySelectorAll("li");
    expect(steps).toHaveLength(7);
    expect(steps[0]).toHaveTextContent(/^Use .+ for .+$/);
  });

  it("says when nothing is offered, and re-reads the offers on READY_MADE_NOT_OFFERED", async () => {
    renderApp({ override: (call) => (isGet(call, `${base}/alternatives/ready-made`) ? ok({ ...u.ready_made_offers, offers: [] }) : undefined) });
    expect(await screen.findByTestId("no-offers")).toHaveTextContent(NO_OFFERS_TEXT);
    cleanup();
    const { calls } = renderApp({ override: (call) => (isPost(call, `${base}/alternatives`) ? captured(u.error_ready_made_not_offered) : undefined) });
    await panel();
    const [stud] = await screen.findAllByTestId("ready-made");
    const reads = () => calls.filter((c) => isGet(c, `${base}/alternatives/ready-made`)).length;
    const before = reads();
    await userEvent.click(stud!);
    await waitFor(() => expect(reads()).toBe(before + 1));
  });
});

// --- 4 ----------------------------------------------------------------------------------------------------------------------

const open = fixture.proposals.open_stud_40ft;
const kept: ProposalRecord = { ...open, status: "kept", alternative_id: u.alternative_kept.alternative_id, closed_at: open.created_at };
const keptCard = (record: ProposalRecord, after: ProposalRecord, more?: Override): Override => {
  let keptYet = false;
  return chain(
    (call) => {
      if (isPost(call, `${base}/alternatives`)) {
        keptYet = true;
        return ok(u.alternative_kept, 201);
      }
      if (isGet(call, `${base}/proposals/${record.proposal_id}`)) return ok(keptYet ? after : record);
      if (isGet(call, `${base}/proposals`) && keptYet) return ok({ ...fixture.proposal_list, proposals: fixture.proposal_list.proposals.map((p) => (p.proposal_id === record.proposal_id ? { ...p, status: "kept", alternative_id: after.alternative_id } : p)) });
      return undefined;
    },
    more ?? (() => undefined),
  );
};

describe("UI-007 test 4: keeping a proposal (AC4-07)", () => {
  const cardRoute = href({ name: "workspace", projectId, revisionId: null, proposalId: open.proposal_id });

  it("keeps an open card's proposal with its ID and no label; the card then reads Kept, with Open it and no Approve or Reject", async () => {
    const { calls } = renderApp({ hash: cardRoute, override: keptCard(open, kept) });
    const card = await screen.findByTestId("proposal-card");
    await within(card).findByRole("button", { name: "Approve" });
    const keep = within(card).getByRole("button", { name: "Keep as alternative" });
    // Between Approve and Reject.
    const names = within(card).getAllByRole("button").map((b) => b.textContent);
    expect(names.indexOf("Keep as alternative")).toBe(names.indexOf("Approve") + 1);
    expect(names.indexOf("Reject")).toBe(names.indexOf("Keep as alternative") + 1);
    await userEvent.click(keep);
    await waitFor(() => expect(screen.getByTestId("proposal-kept")).toHaveTextContent(`Kept as alternative '${u.alternative_kept.label}'. Open it`));
    expect(calls.find((c) => isPost(c, `${base}/alternatives`))!.body).toEqual({ label: null, origin: { kind: "proposal", proposal_id: open.proposal_id }, request_key: expect.stringMatching(KEY) });
    expect(within(screen.getByTestId("proposal-kept")).getByRole("link", { name: "Open it" })).toHaveAttribute("href", altPage(u.alternative_kept.alternative_id));
    const after = screen.getByTestId("proposal-card");
    expect(within(after).queryByRole("button", { name: "Approve" })).toBeNull();
    expect(within(after).queryByRole("button", { name: "Reject" })).toBeNull();
    expect(within(after).queryByRole("button", { name: "Keep as alternative" })).toBeNull();
    expect(screen.getByTestId("proposal-status")).toHaveTextContent("Kept");
    await waitFor(() => expect(screen.getByTestId("proposal-list").querySelector(`li[data-proposal-id="${open.proposal_id}"]`)).toHaveTextContent("Kept"));
    // The review ended: the views are the head's again (D117).
    expect(screen.queryByTestId("candidate-banner")).toBeNull();
  });

  it("is offered on an open card only", async () => {
    renderApp({ hash: href({ name: "workspace", projectId, revisionId: null, proposalId: fixture.proposals.rejected_move_window.proposal_id }) });
    const card = await screen.findByTestId("proposal-card");
    await waitFor(() => expect(card).toHaveAttribute("data-status", "rejected"));
    expect(within(card).queryByRole("button", { name: "Keep as alternative" })).toBeNull();
  });

  it("works with the AI off", async () => {
    renderApp({ hash: cardRoute, override: keptCard(open, kept, (call) => (isGet(call, "/api/v1/ai") ? ok(fixture.ai_status_off) : undefined)) });
    const card = await screen.findByTestId("proposal-card");
    await screen.findByTestId("ai-off");
    await userEvent.click(within(card).getByRole("button", { name: "Keep as alternative" }));
    await screen.findByTestId("proposal-kept");
  });

  it("re-reads the card on PROPOSAL_NOT_OPEN", async () => {
    const rejected: ProposalRecord = { ...open, status: "rejected", closed_at: open.created_at };
    let refused = false;
    const { calls } = renderApp({
      hash: cardRoute,
      override: (call) => {
        if (isPost(call, `${base}/alternatives`)) {
          refused = true;
          return captured(u.error_proposal_not_open);
        }
        if (isGet(call, `${base}/proposals/${open.proposal_id}`)) return ok(refused ? rejected : open);
        return undefined;
      },
    });
    const card = await screen.findByTestId("proposal-card");
    await userEvent.click(within(card).getByRole("button", { name: "Keep as alternative" }));
    await waitFor(() => expect(screen.getByTestId("proposal-card")).toHaveAttribute("data-status", "rejected"));
    expect(calls.filter((c) => isGet(c, `${base}/proposals/${open.proposal_id}`)).length).toBeGreaterThan(1);
  });
});

// --- 5 ----------------------------------------------------------------------------------------------------------------------

const altRoute = (record: Alternative, more?: Override) => chain(withRecord(record), more ?? (() => undefined));

describe("UI-007 test 5: editing an alternative (AC4-07, D178)", () => {
  it("reads the candidate's snapshot, views, and five artifacts at the version shown, with the banner", async () => {
    const { calls } = renderApp({ hash: altPage(USER.alternative_id), override: altRoute(USER) });
    const banner = await screen.findByTestId("alternative-banner");
    await waitFor(() => expect(banner).toHaveAttribute("data-version", "2"));
    expect(banner).toHaveAttribute("data-alternative-id", USER.alternative_id);
    expect(banner).toHaveAttribute("data-step-count", "1");
    expect(banner).toHaveTextContent("Editing alternative 'Alternative 4' (1 of 20 changes). The current design does not change until you choose this alternative.");
    await screen.findByTestId("views-paired");
    const a = `${base}/alternatives/${USER.alternative_id}`;
    for (const p of ["snapshot", "views", "artifacts/timber_schedule", "artifacts/assembly_schedule", "artifacts/preliminary_estimate", "artifacts/structural_checks", "artifacts/embodied_carbon"])
      await waitFor(() => expect(calls.some((c) => c.method === "GET" && c.path === `${a}/${p}?version=2`)).toBe(true));
    // Not on this route: the AI panel, the history, Your prices, Your carbon factors, the revision bar.
    expect(screen.queryByTestId("proposal-panel")).toBeNull();
    expect(screen.queryByTestId("history")).toBeNull();
    expect(screen.queryByRole("button", { name: "Your prices" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Your carbon factors" })).toBeNull();
    expect(screen.queryByTestId("revision-label")).toBeNull();
    expect(screen.getByRole("group", { name: "Before or after the alternative" })).toBeInTheDocument();
    // The Before views are the base revision's stored views.
    expect(calls.some((c) => c.method === "GET" && c.path === `${base}/artifacts/plan2d?revision_id=${USER.base_revision_id}`)).toBe(true);
    expect(screen.getByTestId("alternative-steps").querySelectorAll("li")).toHaveLength(1);
  });

  it("shows the alternative's figures in the summaries and the members table, each headed with its name", async () => {
    renderApp({ hash: altPage(A.alternative_id), override: altRoute(A) });
    const cost = await screen.findByTestId("cost-summary");
    await waitFor(() => expect(screen.getByTestId("estimate-total")).toHaveTextContent("Frame and walls: $180,859–$355,563"));
    expect(cost.previousElementSibling).toHaveTextContent("Alternative 'Stud infill walls'");
    expect(screen.getByTestId("structure-summary").previousElementSibling).toHaveTextContent("Alternative 'Stud infill walls'");
    expect(screen.getByTestId("carbon-summary").previousElementSibling).toHaveTextContent("Alternative 'Stud infill walls'");
    await waitFor(() => expect(screen.getByTestId("checks-table").querySelectorAll("tbody tr").length).toBeGreaterThan(0));
    // Details link to the alternative's pages at this version (§7.5).
    expect(within(cost).getByRole("link", { name: "Details" })).toHaveAttribute("href", href({ name: "alternative-details", projectId, alternativeId: A.alternative_id, version: 1, artifact: "cost" }));
  });

  it("appends a routine command at once, with no preview and no commit", async () => {
    const { calls } = renderApp({ hash: altPage(USER.alternative_id), override: altRoute(USER) });
    await screen.findByTestId("views-paired");
    await userEvent.click(screen.getByRole("tab", { name: "Sections" }));
    await userEvent.type(screen.getByLabelText("Label"), "10x14");
    await userEvent.type(screen.getByLabelText("Actual width"), '9 1/2"');
    await userEvent.type(screen.getByLabelText("Actual depth"), '13 1/2"');
    await userEvent.click(screen.getByRole("button", { name: "Add section" }));
    await waitFor(() => expect(calls.some((c) => isPost(c, `${base}/alternatives/${USER.alternative_id}/steps`))).toBe(true));
    const append = calls.find((c) => isPost(c, `${base}/alternatives/${USER.alternative_id}/steps`))!;
    expect(append.body).toMatchObject({ version: 2, request_key: expect.stringMatching(KEY), step: { type: "AddSection", args: { nominal_label: "10x14" } } });
    expect(calls.some((c) => path(c).endsWith("/steps/preview"))).toBe(false);
    expect(calls.some((c) => path(c).startsWith(`${base}/commands`))).toBe(false);
    expect(await screen.findByTestId("alternative-notice")).toHaveTextContent(`Added to '${u.alternative_user_appended.label}' (change ${u.alternative_user_appended.step_count}).`);
  });

  it("previews a consequential command on the candidate, with Add to alternative, and appends on confirm", async () => {
    const { calls } = renderApp({ hash: altPage(USER.alternative_id), override: altRoute(USER) });
    await screen.findByTestId("views-paired");
    const width = screen.getByLabelText("Width (east–west)");
    await waitFor(() => expect(width).not.toHaveValue(""));
    await userEvent.clear(width);
    await userEvent.type(width, "40'");
    await userEvent.click(screen.getByRole("button", { name: "Preview" }));
    const dialog = await screen.findByTestId("impact-dialog");
    expect(within(dialog).getByTestId("impact-note")).toHaveTextContent("This changes the alternative only.");
    const preview = calls.find((c) => isPost(c, `${base}/alternatives/${USER.alternative_id}/steps/preview`))!;
    expect(preview.body).toEqual({ version: 2, step: { type: "SetFootprintDimensions", args: { width_m: 12.192, depth_m: expect.any(Number) } } });
    await userEvent.click(within(dialog).getByRole("button", { name: "Add to alternative" }));
    await waitFor(() => expect(calls.some((c) => isPost(c, `${base}/alternatives/${USER.alternative_id}/steps`))).toBe(true));
    expect(calls.find((c) => isPost(c, `${base}/alternatives/${USER.alternative_id}/steps`))!.body).toMatchObject({ version: 2, step: preview.body && (preview.body as { step: unknown }).step });
    expect(calls.some((c) => path(c).startsWith(`${base}/commands`))).toBe(false); // the head never changes
  });

  it("keeps picking on, with joins from the candidate's schedules", async () => {
    renderApp({ hash: altPage(A.alternative_id), override: altRoute(A) });
    await screen.findByTestId("views-paired");
    const schedule = await screen.findByTestId("schedule-members");
    const row = schedule.querySelector<HTMLElement>("tbody tr")!;
    await userEvent.click(row);
    await waitFor(() => expect(row).toHaveAttribute("aria-selected", "true"));
    // The views and the schedules name the same candidate revision (D086).
    expect(screen.getByTestId("views-paired")).toHaveAttribute("data-source-revision-id", u.alternative_a_artifacts.timber_schedule.source_revision_id);
  });
});

// --- 6 ----------------------------------------------------------------------------------------------------------------------

describe("UI-007 test 6: Undo last change (D170)", () => {
  it("is disabled with no change", async () => {
    renderApp({ hash: altPage(u.alternative_user_removed.alternative_id), override: altRoute(u.alternative_user_removed) });
    const banner = await screen.findByTestId("alternative-banner");
    await waitFor(() => expect(banner).toHaveAttribute("data-step-count", "0"));
    expect(within(banner).getByRole("button", { name: "Undo last change" })).toBeDisabled();
  });

  it("sends remove-last with the version shown and a fresh key, then re-reads the views and figures", async () => {
    let removed = false;
    const { calls } = renderApp({
      hash: altPage(USER.alternative_id),
      override: (call) => {
        if (isPost(call, `${base}/alternatives/${USER.alternative_id}/steps/remove-last`)) {
          removed = true;
          return ok(u.alternative_user_removed, 201);
        }
        if (isGet(call, `${base}/alternatives/${USER.alternative_id}`)) return ok(removed ? u.alternative_user_removed : USER);
        return undefined;
      },
    });
    const banner = await screen.findByTestId("alternative-banner");
    await waitFor(() => expect(banner).toHaveAttribute("data-step-count", "1"));
    await screen.findByTestId("views-paired");
    await userEvent.click(within(banner).getByRole("button", { name: "Undo last change" }));
    await waitFor(() => expect(banner).toHaveAttribute("data-version", "3"));
    expect(calls.find((c) => isPost(c, `${base}/alternatives/${USER.alternative_id}/steps/remove-last`))!.body).toEqual({ version: 2, request_key: expect.stringMatching(KEY) });
    await waitFor(() => expect(calls.some((c) => c.path === `${base}/alternatives/${USER.alternative_id}/views?version=3`)).toBe(true));
    await waitFor(() => expect(calls.some((c) => c.path === `${base}/alternatives/${USER.alternative_id}/artifacts/preliminary_estimate?version=3`)).toBe(true));
  });
});

// --- 7 ----------------------------------------------------------------------------------------------------------------------

describe("UI-007 test 7: editing errors", () => {
  it("maps a step's paths back to the command's own", () => {
    const error = new ApiError(422, u.error_step_rejected.body.error, "x");
    const mapped = mapStepPaths(error) as ApiError;
    expect(mapped.details[0]!.related_paths).toContain("args.offset_m");
    expect(mapped.details[0]!.related_paths).not.toContain("steps[1].args.offset_m");
    const preview = mapStepPaths(new ApiError(422, { code: "VALIDATION_FAILED", message: "x", details: [{ code: "OUT_OF_SUPPORTED_RANGE", path: "step.args.width_m" }] }, "x")) as ApiError;
    expect(preview.details[0]!.path).toBe("args.width_m");
  });

  it("lands a step's rejection on the editor's field", async () => {
    const refusal = { error: { code: "VALIDATION_FAILED", message: "Out of range.", details: [{ code: "OUT_OF_SUPPORTED_RANGE", path: "steps[1].args.width_m", value: 1 }], request_id: "x" } };
    renderApp({ hash: altPage(USER.alternative_id), override: altRoute(USER, (call) => (isPost(call, `${base}/alternatives/${USER.alternative_id}/steps/preview`) ? ok(refusal, 422) : undefined)) });
    await screen.findByTestId("views-paired");
    const width = screen.getByLabelText("Width (east–west)");
    await waitFor(() => expect(width).not.toHaveValue(""));
    await userEvent.clear(width);
    await userEvent.type(width, "3'");
    await userEvent.click(screen.getByRole("button", { name: "Preview" }));
    await screen.findByText("The change was not applied");
    await userEvent.click(screen.getByRole("button", { name: "Close" }));
    expect(screen.getByLabelText("Width (east–west)")).toHaveAttribute("aria-invalid", "true");
    expect(screen.getByText(/Outside the supported range \(OUT_OF_SUPPORTED_RANGE\)/)).toBeInTheDocument();
  });

  async function appendRefused(reply: Reply) {
    const out = renderApp({ hash: altPage(USER.alternative_id), override: altRoute(USER, (call) => (isPost(call, `${base}/alternatives/${USER.alternative_id}/steps`) ? reply : undefined)) });
    await screen.findByTestId("views-paired");
    await userEvent.click(screen.getByRole("tab", { name: "Sections" }));
    await userEvent.type(screen.getByLabelText("Label"), "10x14");
    await userEvent.type(screen.getByLabelText("Actual width"), '9 1/2"');
    await userEvent.type(screen.getByLabelText("Actual depth"), '13 1/2"');
    await userEvent.click(screen.getByRole("button", { name: "Add section" }));
    return out;
  }

  it("words the no-op and the 20-change limit", async () => {
    await appendRefused(captured(u.error_step_noop));
    expect(await screen.findByTestId("dialog-notice")).toHaveTextContent(NOOP_TEXT);
    cleanup();
    await appendRefused(ok({ error: { code: "UNSUPPORTED_CONFIGURATION", message: "At most 20 steps.", details: [{ code: "PROPOSAL_STEP_COUNT", path: "steps", value: 21 }], request_id: "x" } }, 422));
    expect(await screen.findByTestId("dialog-notice")).toHaveTextContent(STEP_COUNT_TEXT);
  });

  it("re-reads on a 409 and keeps the editor's values", async () => {
    const { calls } = await appendRefused(captured(u.error_version_conflict));
    expect(await screen.findByTestId("dialog-notice")).toHaveTextContent(VERSION_CONFLICT_TEXT);
    await waitFor(() => expect(calls.filter((c) => isGet(c, `${base}/alternatives/${USER.alternative_id}`)).length).toBeGreaterThan(1));
    await userEvent.click(screen.getByRole("button", { name: "Close" }));
    expect(screen.getByLabelText("Label")).toHaveValue("10x14");
  });

  it("disables the editors for a closed or out-of-date alternative, with its status line and buttons", async () => {
    renderApp({ hash: altPage(B.alternative_id), override: altRoute(u.alternative_b_chosen) });
    await waitFor(() => expect(screen.getByTestId("alternative-banner")).toHaveAttribute("data-status", "chosen"));
    expect(screen.getByTestId("alternative-editors")).toBeDisabled();
    expect(screen.getByTestId("alternative-closed")).toHaveTextContent("Chosen");
    expect(screen.queryByRole("button", { name: "Choose this alternative" })).toBeNull();
    cleanup();
    renderApp({ hash: altPage(A.alternative_id), override: altRoute(u.alternative_a_out_of_date) });
    await waitFor(() => expect(screen.getByTestId("alternative-closed")).toHaveTextContent(OUT_OF_DATE_TEXT));
    expect(screen.getByTestId("alternative-editors")).toBeDisabled();
    expect(screen.getByRole("button", { name: "Recreate on the current design" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Discard" })).toBeInTheDocument();
  });

  it("names a refused recreate's change in words, and saves nothing", async () => {
    const x = u.alternative_x_out_of_date;
    renderApp({ hash: altPage(x.alternative_id), override: altRoute(x, (call) => (isPost(call, `${base}/alternatives/${x.alternative_id}/recreate`) ? captured(u.error_recreate_refused) : undefined)) });
    await waitFor(() => expect(screen.getByTestId("alternative-closed")).toHaveTextContent(OUT_OF_DATE_TEXT));
    await userEvent.click(screen.getByRole("button", { name: "Recreate on the current design" }));
    expect(await screen.findByTestId("alternative-notice")).toHaveTextContent(
      /^Change 1 no longer applies to the current design: Add a window .+ — The opening's framing overlaps another opening's \(OPENINGS_OVERLAP\)\. Nothing was saved\.$/,
    );
    expect(window.location.hash).toBe(altPage(x.alternative_id));
  });
});

// --- 8 ----------------------------------------------------------------------------------------------------------------------

const ROW_ORDER = ["cost", "carbon", "stored", "structure", "heat_loss", "volume", "area", "connections", "changes", "targets", "details"];

describe("UI-007 test 8: the comparison (AC4-08)", () => {
  it("shows every row in D139's order for each column, with ALT-001 §14's figures", async () => {
    renderApp({ hash: comparePage() });
    const table = await readyComparison();
    expect(table).toHaveAttribute("data-columns", "3");
    expect([...table.querySelectorAll("tbody tr")].map((r) => r.getAttribute("data-row"))).toEqual(ROW_ORDER);
    for (const column of [0, 1, 2]) for (const row of ROW_ORDER) expect(cell(row, column)).not.toBeNull();
    expect(table.querySelector("thead")).toHaveTextContent("Current design (revision 1)");
    expect(cell("cost", 0)).toHaveTextContent("$179,558–$352,818");
    expect(cell("cost", 1)).toHaveTextContent("$180,859–$355,563");
    expect(cell("cost", 2)).toHaveTextContent("$159,978–$310,578");
    expect(cell("carbon", 0)).toHaveTextContent("5.4–10.4 t CO2e");
    expect(cell("carbon", 2)).toHaveTextContent("10.5–20.4 t CO2e");
    expect(cell("structure", 0)).toHaveTextContent("108 members checked: 61 within estimated loads, 47 over capacity");
    expect(cell("structure", 0)).toHaveTextContent("Over capacity: 47");
    expect(cell("heat_loss", 0)).toHaveTextContent("Missing information (6 layer values)");
    expect(cell("volume", 0)).toHaveTextContent("706.7 ft³");
    expect(cell("connections", 2)).toHaveTextContent("Joist hanger: 60");
    expect(cell("changes", 0).textContent).toBe("");
    expect(cell("changes", 1)).toHaveTextContent("1 change");
    expect(cell("changes", 1)).toHaveTextContent("Walls: 0 added, 0 removed, 20 updated.");
    expect(cell("changes", 2)).toHaveTextContent("Connections: 0 added, 0 removed, 312 updated.");
  });

  it("keeps stored carbon on its own row, never in the carbon cell, and shows no net figure", async () => {
    renderApp({ hash: comparePage() });
    await readyComparison();
    expect(cell("stored", 0)).toHaveTextContent("25.2–29.1 t (not subtracted)");
    for (const column of [0, 1, 2]) {
      expect(cell("carbon", column)).not.toHaveTextContent(/stored|subtract/i);
      expect(cell("carbon", column)).not.toHaveTextContent(/25\.2|21\.1/);
    }
    expect(screen.getByTestId("comparison-page")).not.toHaveTextContent(/\bnet\b(?! wall)/i);
  });

  it("shows a partial cost with no sum", async () => {
    renderApp({ hash: comparePage(), override: withComparison(u.comparison_missing) });
    await readyComparison();
    for (const column of [0, 1, 2]) {
      expect(cell("cost", column)).toHaveTextContent("Partial: missing information (2 items missing)");
      expect(cell("cost", column)).not.toHaveTextContent("$");
    }
  });

  it("flags over capacity in text, and shows TEST_VALUES as served", async () => {
    renderApp({ hash: comparePage() });
    await readyComparison();
    const flags = screen.getAllByTestId("over-capacity-flag");
    expect(flags.map((f) => f.textContent)).toEqual(["Over capacity: 47 members", "Over capacity: 47 members", "Over capacity: 47 members"]);
    for (const flag of flags) expect(flag.getAttribute("style")).toBeNull();
    const warnings = screen.getByTestId("comparison-warnings");
    expect(warnings.querySelector('[data-code="TEST_VALUES"]')).toHaveTextContent(u.comparison_ab.warnings.find((w) => w.code === "TEST_VALUES")!.message);
    expect(warnings.querySelector('[data-code="PRELIMINARY_UNVERIFIED"]')).not.toBeNull();
  });
});

// --- 9 ----------------------------------------------------------------------------------------------------------------------

describe("UI-007 test 9: \"lowest\" (AC4-08)", () => {
  it("says the ranges overlap, with no column header saying Lowest", async () => {
    renderApp({ hash: comparePage() });
    await readyComparison();
    expect(screen.getByTestId("lowest-cost")).toHaveTextContent("Lowest cost: cannot say; the ranges overlap.");
    expect(screen.getByTestId("lowest-cost")).toHaveAttribute("data-result", "ranges_overlap");
    expect(screen.getByTestId("lowest-carbon")).toHaveTextContent("Lowest embodied carbon: cannot say; the ranges overlap.");
    expect(screen.getByTestId("comparison").querySelector("thead")).not.toHaveTextContent("Lowest");
  });

  it("names the lowest column, with its over-capacity flag beside it", async () => {
    renderApp({ hash: comparePage(), override: withComparison(u.comparison_b) });
    await readyComparison();
    const line = screen.getByTestId("lowest-carbon");
    expect(line).toHaveTextContent("Lowest embodied carbon: Current design, which has members over capacity.");
    expect(line).toHaveAttribute("data-result", "lowest");
    expect(line).toHaveAttribute("data-column", "0");
    expect(screen.getByTestId("header-lowest-carbon").closest("th")).toHaveAttribute("data-column", "0");
    expect(screen.getByTestId("header-lowest-carbon").closest("th")!.querySelector('[data-testid="over-capacity-flag"]')).not.toBeNull();
    expect(screen.queryByTestId("header-lowest-cost")).toBeNull();
  });

  it("words lowest without over capacity, missing information, and nothing with one column", async () => {
    renderApp({ hash: comparePage(), override: withComparison({ ...u.comparison_b, lowest_carbon: { result: "lowest", column: 1, over_capacity: false } }) });
    await readyComparison();
    expect(screen.getByTestId("lowest-carbon")).toHaveTextContent("Lowest embodied carbon: 'All engineered connections'.");
    cleanup();
    renderApp({ hash: comparePage(), override: withComparison(u.comparison_missing) });
    await readyComparison();
    expect(screen.getByTestId("lowest-cost")).toHaveTextContent("Lowest cost: cannot say; some figures are missing information.");
    expect(screen.getByTestId("lowest-cost")).toHaveAttribute("data-result", "missing_information");
    cleanup();
    renderApp({ hash: comparePage(), override: withComparison(u.comparison_current) });
    await readyComparison();
    expect(screen.queryByTestId("lowest-cost")).toBeNull();
    expect(screen.queryByTestId("lowest-carbon")).toBeNull();
  });
});

// --- 10 ---------------------------------------------------------------------------------------------------------------------

describe("UI-007 test 10: the page and loading (D177, D179)", () => {
  it("Compare opens the page in the same tab; the workspace reads nothing for the comparison", async () => {
    const { calls } = renderApp();
    const p = await panel();
    const link = within(p).getByRole("link", { name: "Compare" });
    expect(link).toHaveAttribute("href", comparePage());
    expect(link).not.toHaveAttribute("target");
    await screen.findByTestId("views-paired");
    expect(calls.some((c) => path(c) === `${base}/comparison`)).toBe(false);
    await userEvent.click(link);
    await readyComparison();
    expect(parseRoute(window.location.hash)).toEqual({ name: "compare", projectId });
    expect(calls.filter((c) => path(c) === `${base}/comparison`)).toHaveLength(1);
  });

  it("says Comparing… n s while it loads, with Back to the design", async () => {
    let release!: () => void;
    const pending = new Promise<void>((resolve) => (release = resolve));
    renderApp({ hash: comparePage(), override: async (call) => (isGet(call, `${base}/comparison`) ? (await pending, ok(u.comparison_ab)) : undefined) });
    expect(await screen.findByTestId("comparison-loading")).toHaveTextContent("Comparing… 0 s");
    expect(screen.getByRole("link", { name: "Back to the design" })).toHaveAttribute("href", href({ name: "workspace", projectId, revisionId: null }));
    await waitFor(() => expect(screen.getByTestId("comparison-loading")).toHaveTextContent("Comparing… 1 s"), { timeout: 2500 });
    release();
    await readyComparison();
  });

  it("re-reads once after a target is saved and on Compare again, dimming the old table meanwhile", async () => {
    let release: (() => void) | null = null;
    const { calls } = renderApp({
      hash: comparePage(),
      override: async (call) => {
        if (!isGet(call, `${base}/comparison`)) return undefined;
        if (calls.filter((c) => path(c) === `${base}/comparison`).length > 1) await new Promise<void>((resolve) => (release = resolve));
        return ok(u.comparison_ab);
      },
    });
    await readyComparison();
    const reads = () => calls.filter((c) => path(c) === `${base}/comparison`).length;
    expect(reads()).toBe(1);
    await userEvent.click(screen.getByRole("button", { name: "Compare again" }));
    await waitFor(() => expect(screen.getByTestId("comparison")).toHaveAttribute("data-state", "updating"));
    expect(screen.getByTestId("comparison").parentElement).toHaveClass("dimmed");
    expect(screen.getByTestId("comparison-updating")).toHaveTextContent("Updating…");
    await userEvent.click(screen.getByRole("button", { name: "Compare again" })); // not stacked
    expect(reads()).toBe(2);
    release!();
    await readyComparison();
    // Your targets on the page: saving re-reads the comparison once.
    await userEvent.click(screen.getByRole("button", { name: "Your targets" }));
    const editor = await screen.findByTestId("targets-editor");
    await waitFor(() => expect(within(editor).getByRole("button", { name: "Save targets" })).toBeEnabled());
    await userEvent.click(within(editor).getByRole("button", { name: "Save targets" }));
    await waitFor(() => expect(reads()).toBe(3));
    release!();
    await readyComparison();
    expect(screen.getByTestId("comparison-notice")).toHaveTextContent(TARGETS_SAVED_TEXT);
  });

  it("says in its header which revision and when the figures were read", async () => {
    renderApp({ hash: comparePage() });
    await readyComparison();
    const page = screen.getByTestId("comparison-page");
    expect(page).toHaveAttribute("data-revision", head);
    expect(Date.parse(page.getAttribute("data-read-at")!)).not.toBeNaN();
    expect(screen.getByTestId("comparison-read-at")).toHaveTextContent(/^Figures read at \d\d:\d\d, revision 1$/);
    expect(page).toHaveTextContent("Comparison on revision 1");
  });

  it("hides every button in print", async () => {
    const css = readFileSync("src/styles.css", "utf8");
    expect(css).toMatch(/@media print \{\s*\.no-print, \.app-header, nav, button \{ display: none !important; \}/);
  });

  it("offers Try again after a failure, and never shows the old table as current", async () => {
    let fail = true;
    renderApp({ hash: comparePage(), override: (call) => (isGet(call, `${base}/comparison`) && fail ? ok({ error: { code: "INTERNAL", message: "Boom.", details: [], request_id: "x" } }, 500) : undefined) });
    await screen.findByRole("button", { name: "Try again" });
    expect(screen.queryByTestId("comparison")).toBeNull();
    fail = false;
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    await readyComparison();
  });
});

// --- 11 ---------------------------------------------------------------------------------------------------------------------

describe("UI-007 test 11: Show in views (AC4-14)", () => {
  it("shows an alternative's candidate in the workspace with the banner, Before / After, picking off, and Back to comparison", async () => {
    const { calls } = renderApp({ hash: comparePage() });
    await readyComparison();
    const header = screen.getByTestId("comparison").querySelector<HTMLElement>('th[data-column="2"]')!;
    await userEvent.click(within(header).getByRole("button", { name: "Show in views" }));
    const banner = await screen.findByTestId("candidate-banner");
    expect(window.location.hash).toBe(href({ name: "workspace", projectId, revisionId: null }));
    expect(banner).toHaveAttribute("data-kind", "look");
    expect(banner).toHaveTextContent("Showing alternative 'All engineered connections'. Nothing is saved until you choose it.");
    await waitFor(() => expect(calls.some((c) => c.path === `${base}/alternatives/${B.alternative_id}/views?version=1`)).toBe(true));
    const views = await screen.findByTestId("views-paired");
    expect(views).toHaveAttribute("data-candidate", "after");
    await userEvent.click(within(banner).getByRole("button", { name: "Before" }));
    await waitFor(() => expect(screen.getByTestId("views-paired")).toHaveAttribute("data-source-revision-id", head)); // Before is the head's
    // Picking is off: a schedule row picks, but the views show no selection.
    expect(screen.queryByTestId("members-banner")).toBeNull();
    await userEvent.click(within(banner).getByRole("button", { name: "Back to comparison" }));
    expect(window.location.hash).toBe(comparePage());
    await readyComparison();
  });

  it("is gone after a reload, and the current design's column returns to the head", async () => {
    renderApp({ hash: comparePage() });
    await readyComparison();
    const current = screen.getByTestId("comparison").querySelector<HTMLElement>('th[data-column="0"]')!;
    await userEvent.click(within(current).getByRole("button", { name: "Show in views" }));
    await screen.findByTestId("views-paired");
    expect(screen.queryByTestId("candidate-banner")).toBeNull();
    cleanup();
    renderApp(); // a reload: nothing is in the URL or in storage
    await screen.findByTestId("views-paired");
    expect(screen.queryByTestId("candidate-banner")).toBeNull();
    expect(JSON.stringify({ ...localStorage })).not.toContain(B.alternative_id);
    expect(JSON.stringify({ ...sessionStorage })).not.toContain(B.alternative_id);
  });
});

// --- 12 ---------------------------------------------------------------------------------------------------------------------

const commitOf = (preview: { preview_token: string }) => (call: Call) => isPost(call, `${base}/commands/commit`) && (call.body as { preview_token: string }).preview_token === preview.preview_token;

describe("UI-007 test 12: choosing (AC4-09)", () => {
  it("previews ApplyAlternative with the version shown, lists the changes, and commits with the token; Undo previews UndoToRevision", async () => {
    const { calls } = renderApp({
      hash: comparePage(),
      override: (call) => {
        if (isPost(call, `${base}/commands/preview`)) return (call.body as { type: string }).type === "ApplyAlternative" ? ok(u.apply_preview_a) : ok(fixture.width_preview);
        if (commitOf(u.apply_preview_a)(call)) return ok(u.commit_choose_b, 201);
        return undefined;
      },
    });
    await readyComparison();
    const header = screen.getByTestId("comparison").querySelector<HTMLElement>('th[data-column="1"]')!;
    await userEvent.click(within(header).getByRole("button", { name: "Choose" }));
    const dialog = await screen.findByTestId("impact-dialog");
    const preview = calls.find((c) => isPost(c, `${base}/commands/preview`))!;
    expect(preview.body).toMatchObject({ type: "ApplyAlternative", base_revision_id: A.base_revision_id, args: { alternative_id: A.alternative_id, version: 1 } });
    const changes = within(dialog).getByTestId("choose-changes").querySelectorAll("li");
    expect(changes).toHaveLength(1);
    expect(changes[0]).toHaveTextContent("Switch every wall to Stud infill (consequential)");
    expect(dialog).toHaveTextContent(u.apply_preview_a.warnings[0]!.message);
    await userEvent.click(within(dialog).getByRole("button", { name: "Choose" }));
    const notice = await screen.findByTestId("chosen-notice");
    expect(notice).toHaveTextContent(`Saved as revision ${u.commit_choose_b.sequence}: chose 'Stud infill walls'.`);
    const commit = calls.find((c) => isPost(c, `${base}/commands/commit`))!;
    expect((commit.body as { command: { command_id: string } }).command.command_id).toBe((preview.body as { command_id: string }).command_id);
    expect(window.location.hash).toBe(href({ name: "workspace", projectId, revisionId: null }));
    await userEvent.click(within(notice).getByRole("button", { name: "Undo" }));
    await waitFor(() => expect(calls.filter((c) => isPost(c, `${base}/commands/preview`)).map((c) => (c.body as { type: string }).type)).toContain("UndoToRevision"));
    const undo = calls.filter((c) => isPost(c, `${base}/commands/preview`)).find((c) => (c.body as { type: string }).type === "UndoToRevision")!;
    expect(undo.body).toMatchObject({ args: { target_revision_id: A.base_revision_id } });
  });

  it("shows AI_GENERATED_UNVERIFIED for an alternative kept from a proposal", async () => {
    const keptCompare = { ...u.comparison_ab, columns: [u.comparison_ab.columns[0]!, { ...u.comparison_ab.columns[1]!, source: { ...u.comparison_ab.columns[1]!.source, alternative_id: u.alternative_kept.alternative_id, label: u.alternative_kept.label, origin: "proposal" as const } }] };
    renderApp({ hash: comparePage(), override: chain(withComparison(keptCompare), (call) => (isPost(call, `${base}/commands/preview`) ? ok(u.apply_preview_kept) : undefined)) });
    await readyComparison();
    await userEvent.click(within(screen.getByTestId("comparison").querySelector<HTMLElement>('th[data-column="1"]')!).getByRole("button", { name: "Choose" }));
    const dialog = await screen.findByTestId("impact-dialog");
    expect(dialog).toHaveTextContent(u.apply_preview_kept.warnings.find((w) => w.code === "AI_GENERATED_UNVERIFIED")!.message);
  });

  it("words a no-op, and re-reads the comparison when it is closed", async () => {
    const { calls } = renderApp({ hash: comparePage(), override: (call) => (isPost(call, `${base}/commands/preview`) ? ok({ ...u.apply_preview_a, is_noop: true }) : undefined) });
    await readyComparison();
    await userEvent.click(within(screen.getByTestId("comparison").querySelector<HTMLElement>('th[data-column="1"]')!).getByRole("button", { name: "Choose" }));
    expect(await screen.findByTestId("impact-noop")).toHaveTextContent(CHOOSE_NOOP);
    await userEvent.click(screen.getByRole("button", { name: "Close" }));
    await waitFor(() => expect(calls.filter((c) => path(c) === `${base}/comparison`)).toHaveLength(2));
  });

  it("re-reads with the out-of-date sentence on REVISION_CONFLICT", async () => {
    const conflict = { error: { code: "REVISION_CONFLICT", message: "The base revision is not the head.", details: [], request_id: "x" } };
    const { calls } = renderApp({ hash: comparePage(), override: (call) => (isPost(call, `${base}/commands/preview`) ? ok(conflict, 409) : undefined) });
    await readyComparison();
    await userEvent.click(within(screen.getByTestId("comparison").querySelector<HTMLElement>('th[data-column="2"]')!).getByRole("button", { name: "Choose" }));
    expect(await screen.findByTestId("dialog-notice")).toHaveTextContent(OUT_OF_DATE_CHOICE);
    await waitFor(() => expect(calls.filter((c) => path(c) === `${base}/comparison`)).toHaveLength(2));
  });

  it("marks the revision in the history with the alternative's label", async () => {
    renderApp({
      override: (call) =>
        isGet(call, `${base}/revisions`) ? ok({ revisions: u.revisions_after_choose_b }) : isGet(call, `${base}/alternatives`) ? ok(u.alternative_list) : undefined,
    });
    const history = await screen.findByTestId("history");
    const marked = await waitFor(() => {
      const li = history.querySelector<HTMLElement>(`li[data-alternative-id="${B.alternative_id}"]`);
      expect(li).toHaveTextContent("2. Chosen alternative: 'All engineered connections'");
      return li!;
    });
    expect(within(marked).getByRole("link", { name: "Alternative" })).toHaveAttribute("href", altPage(B.alternative_id));
    cleanup();
    renderApp({ override: (call) => (isGet(call, `${base}/revisions`) ? ok({ revisions: u.revisions_after_choose_b }) : undefined) });
    await waitFor(() => expect(screen.getByTestId("history").querySelector(`li[data-alternative-id="${B.alternative_id}"]`)).toHaveTextContent(/^2\. Chosen alternative ·/));
  });
});

// --- 13 ---------------------------------------------------------------------------------------------------------------------

describe("UI-007 test 13: Your targets (AC4-10, D141)", () => {
  it("converts dollars, tonnes, and an imperial U-value exactly", () => {
    expect(tonnesToKg("10.4")).toBe(10400);
    expect(tonnesToKg("1,000.001")).toBe(1000001);
    expect(tonnesToKg("1.2345")).toBeNull();
    expect(uToSi("0.035", "imperial")).toBe(0.035 * R_IP_PER_SI);
    expect(uToSi("0.2", "metric")).toBe(0.2);
  });

  it("saves each optional field by its body path, re-reads nothing in the workspace, and creates no revision", async () => {
    const { calls } = renderApp();
    const p = await panel();
    await userEvent.click(within(p).getByRole("button", { name: "Your targets" }));
    const editor = await screen.findByTestId("targets-editor");
    const budget = editor.querySelector<HTMLInputElement>('input[name="budget.amount_minor"]')!;
    const carbon = editor.querySelector<HTMLInputElement>('input[name="carbon_kg"]')!;
    const u_ = editor.querySelector<HTMLInputElement>('input[name="wall_u_value_w_m2_k"]')!;
    await waitFor(() => expect(within(editor).getByRole("button", { name: "Save targets" })).toBeEnabled());
    expect(within(editor).getAllByLabelText("Not set").every((c) => (c as HTMLInputElement).checked)).toBe(true); // each optional
    expect(editor).toHaveTextContent("Compared with the cost of the frame and walls only, not the whole house.");
    expect(editor).not.toHaveTextContent(/requirement|limit you must meet|compliant/i);
    await userEvent.type(budget, "160,000");
    await userEvent.type(carbon, "10.4");
    await userEvent.type(u_, "0.035");
    const before = calls.length;
    await userEvent.click(within(editor).getByRole("button", { name: "Save targets" }));
    expect(await screen.findByTestId("targets-saved")).toHaveTextContent(TARGETS_SAVED_TEXT);
    const put = calls.find((c) => c.method === "PUT" && path(c) === `${base}/targets`)!;
    expect(put.body).toEqual({ format: 1, budget: { currency: "USD", amount_minor: 16000000 }, carbon_kg: 10400, wall_u_value_w_m2_k: 0.035 * R_IP_PER_SI });
    expect(calls.slice(before).map((c) => `${c.method} ${path(c)}`)).toEqual([`PUT ${base}/targets`]);
  });

  it("sends a field left Not set as null", async () => {
    const { calls } = renderApp({ override: (call) => (isGet(call, `${base}/targets`) ? ok(u.targets) : undefined) });
    const p = await panel();
    await userEvent.click(within(p).getByRole("button", { name: "Your targets" }));
    const editor = await screen.findByTestId("targets-editor");
    const carbon = editor.querySelector<HTMLInputElement>('input[name="carbon_kg"]')!;
    await waitFor(() => expect(carbon).toHaveValue("10.4"));
    expect(editor.querySelector('input[name="budget.amount_minor"]')).toHaveValue("160,000.00");
    expect(editor.querySelector('input[name="wall_u_value_w_m2_k"]')).toHaveValue((0.2 / R_IP_PER_SI).toFixed(3));
    await userEvent.click(within(carbon.closest("fieldset")!).getByLabelText("Not set"));
    await userEvent.click(within(editor).getByRole("button", { name: "Save targets" }));
    await screen.findByTestId("targets-saved");
    // Untouched fields keep the stored values exactly.
    expect(calls.find((c) => c.method === "PUT")!.body).toEqual({ format: 1, budget: { currency: "USD", amount_minor: 16000000 }, carbon_kg: null, wall_u_value_w_m2_k: 0.2 });
  });

  it("lands a 422's details on their fields, with the values kept", async () => {
    renderApp({ override: (call) => (call.method === "PUT" && path(call) === `${base}/targets` ? captured(u.error_targets) : undefined) });
    const p = await panel();
    await userEvent.click(within(p).getByRole("button", { name: "Your targets" }));
    const editor = await screen.findByTestId("targets-editor");
    const carbon = editor.querySelector<HTMLInputElement>('input[name="carbon_kg"]')!;
    await waitFor(() => expect(within(editor).getByRole("button", { name: "Save targets" })).toBeEnabled());
    await userEvent.type(carbon, "0");
    await userEvent.click(within(editor).getByRole("button", { name: "Save targets" }));
    await waitFor(() => expect(carbon).toHaveAttribute("aria-invalid", "true"));
    expect(carbon).toHaveValue("0");
    expect(carbon.closest("fieldset")).toHaveTextContent("Out of range (OUT_OF_RANGE)");
    expect(editor.querySelector<HTMLInputElement>('input[name="wall_u_value_w_m2_k"]')!.closest("fieldset")).toHaveTextContent("Out of range (OUT_OF_RANGE)");
  });

  it("states each set target in D141's four words per column, with the values once in the row name", async () => {
    renderApp({ hash: comparePage() });
    await readyComparison();
    const row = screen.getByTestId("comparison").querySelector<HTMLElement>('tr[data-row="targets"] th')!;
    expect(row).toHaveTextContent("Budget $160,000 · Carbon 10.4 t · Wall heat loss");
    expect(cell("targets", 0)).toHaveTextContent("Budget: Over targetCarbon: Within targetWall heat loss: Missing information");
    expect(cell("targets", 2)).toHaveTextContent("Budget: Range straddles targetCarbon: Over target");
    cleanup();
    renderApp({ hash: comparePage(), override: withComparison(u.comparison_current) });
    await readyComparison();
    expect(screen.getByTestId("comparison").querySelector('tr[data-row="targets"] th')).toHaveTextContent("No targets set.");
  });
});

// --- 14 ---------------------------------------------------------------------------------------------------------------------

describe("UI-007 test 14: an alternative's Details pages and What's missing", () => {
  it("reads the candidate's artifact at the version, with the header", async () => {
    const { calls } = renderApp({ hash: href({ name: "alternative-details", projectId, alternativeId: A.alternative_id, version: 1, artifact: "cost" }) });
    const page = await screen.findByTestId("details-page");
    expect(page).toHaveAttribute("data-alternative-id", A.alternative_id);
    expect(page).toHaveAttribute("data-version", "1");
    await waitFor(() => expect(screen.getByTestId("details-alternative")).toHaveTextContent("Alternative 'Stud infill walls', version 1, on revision 1. Not chosen: these are the figures the design would have if it were chosen."));
    expect(screen.getByTestId("details-alternative")).toHaveTextContent("Status when read: Open");
    expect(calls.some((c) => c.path === `${base}/alternatives/${A.alternative_id}/artifacts/preliminary_estimate?version=1`)).toBe(true);
    expect(calls.some((c) => path(c) === `${base}/artifacts/preliminary_estimate`)).toBe(false);
    await waitFor(() => expect(screen.getByTestId("estimate-lines")).toBeInTheDocument());
  });

  it("says when a version is not the latest", async () => {
    renderApp({ hash: href({ name: "alternative-details", projectId, alternativeId: USER.alternative_id, version: 2, artifact: "carbon" }), override: withRecord({ ...USER, latest_version: 3 }) });
    expect(await screen.findByText("This is not the alternative's latest version.")).toBeInTheDocument();
  });

  it("shows What's missing on the test data (empty) and the real tables (52 items), with no coordinate", async () => {
    renderApp({ hash: href({ name: "readiness", projectId, revisionId: null }) });
    const page = await screen.findByTestId("readiness-page");
    expect(await screen.findByTestId("readiness-empty")).toHaveTextContent("Nothing is missing: every figure has a value. The tables hold test values, not real data.");
    expect(screen.getByTestId("readiness-tables").querySelectorAll("li")).toHaveLength(4);
    expect(screen.getByTestId("readiness-tables")).toHaveTextContent("Prices: test-prices, version 1 · Test values, not real data");
    expect(screen.getByTestId("readiness-site")).toHaveTextContent("A site is set.Snow load: found (test values, not real data).Elevation: found (test values, not real data).");
    expect(page).not.toHaveTextContent(/44\.26|-72\.58|psf|kPa/);
    cleanup();
    renderApp({ hash: href({ name: "readiness", projectId, revisionId: null }), override: (call) => (isGet(call, `${base}/data-readiness`) ? ok(u.readiness_real) : undefined) });
    const real = await screen.findByTestId("readiness-page");
    await waitFor(() => expect(real).toHaveAttribute("data-items", "52"));
    const items = (source: string) => screen.queryByTestId(`readiness-${source}`)?.querySelectorAll("li").length ?? 0;
    expect(items("cost") + items("carbon") + items("checks")).toBe(52);
    expect(screen.getByTestId("readiness-site")).toHaveTextContent("No site is set.");
    const checks = u.readiness_real.items.filter((i) => i.source === "checks");
    for (const c of checks) expect(screen.getByTestId("readiness-checks")).toHaveTextContent(`${c.text} (${c.members} members)`);
    expect(screen.getByRole("button", { name: "Print" })).toBeInTheDocument();
  });

  it("is linked from the summaries when something is missing, and from the panel's footer, in a new tab", async () => {
    renderApp({ override: (call) => (isGet(call, `${base}/artifacts/preliminary_estimate`) ? ok(fixture.envelopes.preliminary_estimate) : undefined) });
    const p = await panel();
    const footer = within(p).getByRole("link", { name: "What's missing" });
    expect(footer).toHaveAttribute("href", href({ name: "readiness", projectId, revisionId: null }));
    expect(footer).toHaveAttribute("target", "_blank");
    expect(footer).toHaveAttribute("rel", "opener");
    const cost = await screen.findByTestId("cost-summary");
    await waitFor(() => expect(within(cost).getByTestId("whats-missing-link")).toHaveAttribute("rel", "opener"));
  });
});

// --- 16 ---------------------------------------------------------------------------------------------------------------------

/** UI-006 §18 test 7's words and §11's additions, as whole words, after removing the server's negations. */
const FORBIDDEN = [
  "pass", "OK", "adequate", "safe", "compliant", "verified", "approved", "cheapest", "saving", "low carbon", "net zero",
  "better", "best", "cheaper", "greener", "stronger", "saves", "savings", "winner", "recommended", "balanced", "optimal", "requirement met",
];
function forbiddenIn(text: string): string[] {
  // The server's negations, and ASCE 7's snow load case codes on UI-006's checks body ("balanced", served as is): not claims.
  const claims = text.replace(/\bnot (been )?(verified|approved)\b/gi, "").replace(/\b(un)?balanced(-wind-from-(south|north))?\b(?=[,)]|$|\s*·)/g, "");
  return FORBIDDEN.filter((word) => new RegExp(`\\b${word}\\b`, word === "OK" ? "" : "i").test(claims));
}
/**
 * Labels come from the owner or the server: not checked (§11). Nor are the checks' served assumption texts on UI-006's
 * unchanged body ("graded timber may do better"): server text about the method, as served, not a claim about a column.
 */
const SERVED = JSON.stringify(u.alternative_a_artifacts.structural_checks.payload).match(/"message": ?"[^"]*"/g)?.map((m) => JSON.parse(`{${m}}`).message as string) ?? [];
const withoutLabels = (text: string) => [...[A, B, USER, u.alternative_kept].map((r) => r.label), ...SERVED].reduce((t, label) => t.split(label).join(""), text);

describe("UI-007 test 16: words", () => {
  it("uses none of the forbidden words in the panel, the targets editor, the comparison, the alternative's route, its Details pages, or What's missing", async () => {
    renderApp({ override: chain(withList(u.alternative_list), (call) => (isGet(call, `${base}/targets`) ? ok(u.targets) : undefined)) });
    const p = await panel();
    await screen.findAllByTestId("ready-made");
    await userEvent.click(screen.getByRole("button", { name: "Show the changes" }));
    await userEvent.click(within(p).getByRole("button", { name: "Your targets" }));
    await screen.findByTestId("targets-editor");
    expect(forbiddenIn(withoutLabels(p.textContent! + screen.getByTestId("targets-editor").textContent!))).toEqual([]);
    for (const c of [u.comparison_ab, u.comparison_b, u.comparison_missing, u.comparison_current]) {
      cleanup();
      renderApp({ hash: comparePage(), override: withComparison(c) });
      await readyComparison();
      expect(forbiddenIn(withoutLabels(screen.getByTestId("comparison-page").textContent!))).toEqual([]);
    }
    cleanup();
    renderApp({ hash: altPage(A.alternative_id), override: altRoute(A) });
    await screen.findByTestId("views-paired");
    await waitFor(() => expect(screen.getByTestId("estimate-total")).toBeInTheDocument());
    expect(forbiddenIn(withoutLabels(document.body.textContent!))).toEqual([]);
    for (const artifact of ["checks", "cost", "carbon"] as const) {
      cleanup();
      renderApp({ hash: href({ name: "alternative-details", projectId, alternativeId: A.alternative_id, version: 1, artifact }) });
      const page = await screen.findByTestId("details-page");
      await waitFor(() => expect(page.querySelector("section")).not.toBeNull());
      expect(forbiddenIn(withoutLabels(page.textContent!))).toEqual([]);
    }
    for (const readiness of [u.readiness_test, u.readiness_real]) {
      cleanup();
      renderApp({ hash: href({ name: "readiness", projectId, revisionId: null }), override: (call) => (isGet(call, `${base}/data-readiness`) ? ok(readiness) : undefined) });
      const page = await screen.findByTestId("readiness-page");
      await waitFor(() => expect(page).toHaveAttribute("data-items", String(readiness.items.length)));
      expect(forbiddenIn(page.textContent!)).toEqual([]);
    }
  });

  it("renders labels as text, never as markup, and puts no label or coordinate in a URL", async () => {
    const markup = "<img src=x onerror=alert(1)>Mine";
    const { calls } = renderApp({ override: withList(listOf({ ...A, label: markup })) });
    await panel();
    await waitFor(() => expect(screen.getByText(markup)).toBeInTheDocument());
    expect(document.querySelector("img[src=x]")).toBeNull();
    expect(calls.every((c) => !c.path.includes("Mine") && !c.path.includes("44.26"))).toBe(true);
    expect(window.location.hash).not.toContain("Mine");
  });
});
