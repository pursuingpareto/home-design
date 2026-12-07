/**
 * UI-005 §16, Vitest tests 1–9 and 12, against the captured fixture (scripted engine, fixed request keys)
 * through the fake API and the real client: the panel, asking, create errors, cards, steps in words, the
 * review, the candidate views, threads, history marks, and honesty. One `describe` per test number (§13).
 */

import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { CommitResponse, ProposalRecord, ProposalStep } from "../src/api/types";
import { AppContext } from "../src/app/context";
import { href, parseRoute, useRoute } from "../src/app/routing";
import { formatLength, formatPitch, type UnitSystem } from "../src/units/length";
import { formatWait } from "../src/proposals/RequestBox";
import { describeStep, statusText, stepLabels } from "../src/proposals/steps";
import { entitiesOf } from "../src/workspace/editors/model";
import { snapshotLabels } from "../src/workspace/wallLabels";
import { Workspace } from "../src/workspace/Workspace";
import { applyPreviewOf, fakeApi, type Call } from "./fakeApi";
import { fixture, proposals as P } from "./fixtures";

const projectId = fixture.project.project_id;
const head = fixture.project.head_revision_id;
const base = `/api/v1/projects/${projectId}`;
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;

type Reply = { status: number; body: unknown; headers?: Record<string, string> };
type Override = (call: Call) => Reply | undefined | Promise<Reply | undefined>;

const error = (status: number, code: string, details: unknown[] = [], headers?: Record<string, string>): Reply => ({
  status,
  body: { error: { code, message: "Refused.", details, request_id: "22222222-3333-4444-8555-666666666666" } },
  headers,
});
const ok = (body: unknown, status = 200): Reply => ({ status, body });

beforeEach(() => {
  localStorage.clear();
  window.location.hash = "";
});
afterEach(() => {
  cleanup();
  vi.useRealTimers();
  window.location.hash = "";
});

/** The app's routing around the workspace, so the panel's links and Close navigate as in the browser. */
function Harness() {
  const route = useRoute();
  if (route.name !== "workspace") return null;
  return <Workspace key={`${route.projectId}/${route.revisionId ?? "head"}`} projectId={route.projectId} revisionId={route.revisionId} proposalId={route.proposalId ?? null} />;
}

function renderApp({ override, proposal, revision, units = "imperial" }: { override?: Override; proposal?: string; revision?: string; units?: UnitSystem } = {}) {
  window.location.hash = href({ name: "workspace", projectId, revisionId: revision ?? null, proposalId: proposal ?? null });
  const { api, calls } = fakeApi(override);
  render(
    <AppContext.Provider value={{ api, units, setUnits: () => {}, signOut: () => {} }}>
      <Harness />
    </AppContext.Provider>,
  );
  return calls;
}

const panel = () => screen.findByTestId("proposal-panel");
const card = () => screen.findByTestId("proposal-card");
const creates = (calls: Call[]) => calls.filter((c) => c.method === "POST" && c.path === `${base}/proposals`);
const previews = (calls: Call[]) => calls.filter((c) => c.method === "POST" && c.path === `${base}/commands/preview`);
const commits = (calls: Call[]) => calls.filter((c) => c.method === "POST" && c.path === `${base}/commands/commit`);
const isGet = (call: Call, path: string) => call.method === "GET" && call.path.split("?")[0] === path;
const box = () => screen.findByRole("textbox", { name: /Describe a change|Follow up on/ });

const commitResponse = (revisionId: string, sequence: number): CommitResponse => ({
  artifact_statuses: {},
  is_noop: false,
  operation_id: "33333333-4444-4555-8666-777777777777",
  parent_revision_id: head,
  project_id: projectId,
  revision_id: revisionId,
  sequence,
});

/** Records as the routes would serve them after a change elsewhere (a status the fixture captured on another record). */
const withStatus = (record: ProposalRecord, patch: Partial<ProposalRecord>): ProposalRecord => ({ ...record, ...patch });

// ---------------------------------------------------------------------------------------------------------

describe("1. panel and availability (§4, §9)", () => {
  it("shows the box and the scripted disclosure with the scripted status", async () => {
    renderApp();
    const p = await panel();
    expect(p).toHaveAttribute("data-ai-available", "true");
    expect(p).toHaveAttribute("data-ai-engine", "scripted");
    expect(within(p).getByTestId("ai-disclosure")).toHaveTextContent(
      "Answered by the scripted test engine on this server: nothing is sent elsewhere, and it knows only a fixed set of requests. Up to 30 requests per hour.",
    );
    expect(await box()).toBeEnabled();
    expect(within(p).getByText("What is sent?")).toBeInTheDocument();
  });

  it("names the provider and the model as served, never a constant", async () => {
    const served = { ...fixture.ai_status_anthropic, model: "served-model-7" };
    renderApp({ override: (c) => (isGet(c, "/api/v1/ai") ? ok(served) : undefined) });
    const disclosure = await screen.findByTestId("ai-disclosure");
    expect(disclosure).toHaveTextContent("are sent to Anthropic (served-model-7) to write a proposal. Nothing changes until you approve it. Up to 30 requests per hour.");
    expect(disclosure).not.toHaveTextContent(fixture.ai_status_anthropic.model!);
    expect(within(disclosure).getByText(/Never your price book/)).toBeInTheDocument();
  });

  it("shows no panel when the AI is off and the project has no proposals", async () => {
    const calls = renderApp({
      override: (c) => (isGet(c, "/api/v1/ai") ? ok(fixture.ai_status_off) : isGet(c, `${base}/proposals`) ? ok({ proposals: [], next_before: null }) : undefined),
    });
    await screen.findByTestId("history");
    await waitFor(() => expect(calls.some((c) => isGet(c, `${base}/proposals`))).toBe(true));
    await waitFor(() => expect(calls.some((c) => isGet(c, "/api/v1/ai"))).toBe(true));
    expect(screen.queryByTestId("proposal-panel")).toBeNull();
  });

  it("keeps stored proposals reviewable and approvable when the AI is off, without the box, Follow up, or Ask again", async () => {
    let committed = false;
    const calls = renderApp({
      proposal: P.open_stud_40ft.proposal_id,
      override: (c) => {
        if (isGet(c, "/api/v1/ai")) return ok(fixture.ai_status_off);
        if (c.method === "POST" && c.path === `${base}/commands/commit`) return (committed = true), ok(commitResponse(fixture.revisions_with_proposal[1]!.revision_id, 2), 201);
        if (committed && isGet(c, `${base}/proposals/${P.open_stud_40ft.proposal_id}`)) return ok(P.applied_stud_40ft);
        if (committed && isGet(c, `${base}/revisions`)) return ok({ revisions: fixture.revisions_with_proposal });
        if (committed && isGet(c, base)) return ok({ ...fixture.project, head_revision_id: fixture.revisions_with_proposal[1]!.revision_id });
        return undefined;
      },
    });
    const p = await panel();
    expect(p).toHaveAttribute("data-ai-available", "false");
    expect(within(p).getByTestId("ai-off")).toHaveTextContent("The AI is off on this server. Earlier proposals can still be reviewed, approved, or rejected.");
    expect(within(p).queryByRole("textbox")).toBeNull();
    expect(within(p).getByTestId("proposal-list").querySelectorAll("li")).toHaveLength(fixture.proposal_list.proposals.length);
    const c = await card();
    expect(within(c).queryByRole("button", { name: "Follow up" })).toBeNull();
    expect(within(c).queryByRole("button", { name: "Ask again" })).toBeNull();
    const approve = await within(c).findByRole("button", { name: "Approve" });
    await waitFor(() => expect(approve).toBeEnabled());
    await userEvent.click(approve);
    await waitFor(() => expect(commits(calls)).toHaveLength(1));
    expect(await within(await card()).findByTestId("proposal-status")).toHaveTextContent("Applied as revision 2");
  });

  it("offers Retry when the status route fails", async () => {
    let fail = true;
    renderApp({ override: (c) => (isGet(c, "/api/v1/ai") && fail ? error(500, "INTERNAL") : undefined) });
    const notice = await screen.findByTestId("ai-status-error");
    expect(notice).toHaveTextContent("Could not check whether the AI is available.");
    expect(within(await panel()).getByTestId("proposal-list")).toBeInTheDocument();
    fail = false;
    await userEvent.click(within(notice).getByRole("button", { name: "Retry" }));
    expect(await box()).toBeInTheDocument();
    expect(screen.queryByTestId("ai-status-error")).toBeNull();
  });

  it("is absent on a historical revision", async () => {
    renderApp({ revision: head });
    await screen.findByTestId("historical-notice").catch(() => undefined);
    await screen.findByTestId("history");
    expect(screen.queryByTestId("proposal-panel")).toBeNull();
  });
});

describe("2. asking (§5)", () => {
  it("posts the text with a canonical UUID key and no follow-up; Send is disabled for white space", async () => {
    const calls = renderApp({ override: (c) => (c.method === "POST" && c.path === `${base}/proposals` ? ok(P.open_posts, 201) : undefined) });
    const input = await box();
    const send = within(await panel()).getByRole("button", { name: "Send" });
    expect(send).toBeDisabled();
    await userEvent.type(input, "   ");
    expect(send).toBeDisabled();
    await userEvent.clear(input);
    await userEvent.type(input, "Use 10x10 posts");
    await userEvent.click(send);
    await waitFor(() => expect(creates(calls)).toHaveLength(1));
    const body = creates(calls)[0]!.body as { request_key: string; request_text: string; follows_proposal_id: null };
    expect(body).toEqual({ request_key: expect.stringMatching(UUID), request_text: "Use 10x10 posts", follows_proposal_id: null });
    // A 201 opens the new card and clears the box.
    expect(await card()).toHaveAttribute("data-proposal-id", P.open_posts.proposal_id);
    expect(await box()).toHaveValue("");
  });

  it("sends with Ctrl+Enter", async () => {
    const calls = renderApp({ override: (c) => (c.method === "POST" && c.path === `${base}/proposals` ? ok(P.open_posts, 201) : undefined) });
    await userEvent.type(await box(), "Use 10x10 posts{Control>}{Enter}{/Control}");
    await waitFor(() => expect(creates(calls)).toHaveLength(1));
  });

  it("shows the counter from 1,800 code points, counting an emoji as one", async () => {
    renderApp();
    const input = await box();
    fireEvent.change(input, { target: { value: "😀".repeat(1799) } });
    expect(screen.queryByTestId("request-counter")).toBeNull();
    fireEvent.change(input, { target: { value: "😀".repeat(1800) } });
    expect(screen.getByTestId("request-counter")).toHaveTextContent("1,800 / 2,000");
    fireEvent.change(input, { target: { value: "a".repeat(2100) } });
    expect(screen.getByTestId("request-counter")).toHaveTextContent("2,100 / 2,000");
    expect(within(await panel()).getByRole("button", { name: "Send" })).toBeEnabled(); // the server owns the bound
  });

  it("waits with elapsed seconds, the box disabled and the editors enabled", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    let answer: (reply: Reply) => void = () => {};
    renderApp({ override: (c) => (c.method === "POST" && c.path === `${base}/proposals` ? new Promise<Reply>((resolve) => (answer = resolve)) : undefined) });
    const input = await box();
    fireEvent.change(input, { target: { value: "Remove every window" } });
    fireEvent.click(within(await panel()).getByRole("button", { name: "Send" }));
    const waiting = await screen.findByTestId("proposal-waiting");
    expect(waiting).toHaveAttribute("role", "status");
    expect(waiting).toHaveTextContent("Waiting for the AI… 0 s. If you change the project before it answers, its proposal will be out of date.");
    expect(input).toBeDisabled();
    await act(async () => void vi.advanceTimersByTime(3000));
    expect(screen.getByTestId("proposal-waiting")).toHaveTextContent("Waiting for the AI… 3 s.");
    expect(screen.getByRole("button", { name: "Preview" })).toBeEnabled(); // the Footprint editor
    expect(within(screen.getByTestId("proposal-list")).getAllByRole("link")[0]).toBeVisible();
    await act(async () => answer(ok(P.open_remove_windows, 201)));
    expect(await card()).toHaveAttribute("data-proposal-id", P.open_remove_windows.proposal_id);
  });

  it("retries a network failure with the same key", async () => {
    let first = true;
    const calls = renderApp({
      override: (c) => {
        if (c.method !== "POST" || c.path !== `${base}/proposals`) return undefined;
        if (first) return (first = false), { status: 0, body: null };
        return ok(P.open_posts, 201);
      },
    });
    await userEvent.type(await box(), "Use 10x10 posts");
    await userEvent.click(within(await panel()).getByRole("button", { name: "Send" }));
    expect(await card()).toHaveAttribute("data-proposal-id", P.open_posts.proposal_id);
    const keys = creates(calls).map((c) => (c.body as { request_key: string }).request_key);
    expect(keys).toHaveLength(2);
    expect(keys[0]).toBe(keys[1]);
  });

  it("resends the same key after a 503 with Try again, and mints a new key after a stored answer", async () => {
    let unavailable = true;
    const calls = renderApp({
      override: (c) => {
        if (c.method !== "POST" || c.path !== `${base}/proposals`) return undefined;
        if (unavailable) return (unavailable = false), error(503, "AI_UNAVAILABLE");
        return ok(P.open_posts, 201);
      },
    });
    await userEvent.type(await box(), "Use 10x10 posts");
    await userEvent.click(within(await panel()).getByRole("button", { name: "Send" }));
    const failure = await screen.findByTestId("request-error");
    expect(failure).toHaveTextContent("The AI is unavailable right now. Nothing was saved. Try again in a moment.");
    expect(await box()).toHaveValue("Use 10x10 posts");
    await userEvent.click(within(failure).getByRole("button", { name: "Try again" }));
    await card();
    // The same text again is a new request: a new key.
    await userEvent.type(await box(), "Use 10x10 posts");
    await userEvent.click(within(await panel()).getByRole("button", { name: "Send" }));
    await waitFor(() => expect(creates(calls)).toHaveLength(3));
    const keys = creates(calls).map((c) => (c.body as { request_key: string }).request_key);
    expect(keys[0]).toBe(keys[1]);
    expect(keys[2]).not.toBe(keys[1]);
  });

  it("opens the stored card for a 200 replay", async () => {
    renderApp({ override: (c) => (c.method === "POST" && c.path === `${base}/proposals` ? ok({ ...P.open_move_window, replayed: true }, 200) : undefined) });
    await userEvent.type(await box(), "Move the first window 10 cm");
    await userEvent.click(within(await panel()).getByRole("button", { name: "Send" }));
    expect(await card()).toHaveAttribute("data-proposal-id", P.open_move_window.proposal_id);
    expect(await box()).toHaveValue("");
  });
});

describe("3. create errors (§5.5)", () => {
  async function ask(reply: Reply, text = "Make it wider") {
    const calls = renderApp({ override: (c) => (c.method === "POST" && c.path === `${base}/proposals` ? reply : undefined) });
    await userEvent.type(await box(), text);
    await userEvent.click(within(await panel()).getByRole("button", { name: "Send" }));
    return { calls, failure: await screen.findByTestId("request-error") };
  }

  it("429: the wait in minutes and seconds, and Try again disabled until then", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const { failure } = await ask(error(429, "AI_RATE_LIMITED", [], { "Retry-After": "754" }));
    expect(failure).toHaveTextContent("You have reached the limit of 30 AI requests per hour. Try again in 12 minutes 34 seconds.");
    const again = within(failure).getByRole("button", { name: "Try again" });
    expect(again).toBeDisabled();
    await act(async () => void vi.advanceTimersByTime(755_000));
    await waitFor(() => expect(again).toBeEnabled());
    expect(await box()).toHaveValue("Make it wider");
    expect(formatWait(60)).toBe("1 minute");
    expect(formatWait(1)).toBe("1 second");
  });

  it("PAYLOAD_LIMIT_EXCEEDED at request_text", async () => {
    const { failure } = await ask(error(422, "VALIDATION_FAILED", [{ code: "PAYLOAD_LIMIT_EXCEEDED", path: "request_text", value: 2001 }]));
    expect(failure).toHaveTextContent("The request is too long: 2001 characters. Shorten it to 2,000 or fewer.");
    expect(failure).toHaveTextContent("PAYLOAD_LIMIT_EXCEEDED");
    expect(await box()).toHaveValue("Make it wider");
  });

  it("EMPTY_TEXT and INVALID_CHARACTER at request_text", async () => {
    const { failure } = await ask(error(422, "VALIDATION_FAILED", [{ code: "EMPTY_TEXT", path: "request_text" }]));
    expect(failure).toHaveTextContent("Type a request first.");
    cleanup();
    const second = await ask(error(422, "VALIDATION_FAILED", [{ code: "INVALID_CHARACTER", path: "request_text" }]));
    expect(second.failure).toHaveTextContent("The request contains a character that cannot be stored (U+0000). Remove it and send again.");
    expect(await box()).toHaveValue("Make it wider");
  });

  /** A follow-up of the repaired proposal (the latest of its thread), refused with `reply`. */
  async function followUp(reply: Reply, list?: () => Reply | undefined) {
    const calls = renderApp({
      proposal: P.repaired_90ft.proposal_id,
      override: (c) => (c.method === "POST" && c.path === `${base}/proposals` ? reply : isGet(c, `${base}/proposals`) ? list?.() : undefined),
    });
    await userEvent.click(within(await card()).getByRole("button", { name: "Follow up" }));
    const input = await box();
    expect(screen.getByText(`Follow up on: “${P.repaired_90ft.request_text}”`)).toBeInTheDocument();
    await userEvent.type(input, "Try 72 feet instead");
    await userEvent.click(within(await panel()).getByRole("button", { name: "Send" }));
    return { calls, failure: await screen.findByTestId("request-error") };
  }

  it("PAYLOAD_LIMIT_EXCEEDED at follows_proposal_id offers New request, which keeps the text", async () => {
    const { failure } = await followUp(error(422, "VALIDATION_FAILED", [{ code: "PAYLOAD_LIMIT_EXCEEDED", path: "follows_proposal_id", value: 10 }]));
    expect(failure).toHaveTextContent("This thread has reached 10 requests. Start a new request instead.");
    await userEvent.click(within(failure).getByRole("button", { name: "New request" }));
    expect(screen.getByText("Describe a change")).toBeInTheDocument();
    expect(await box()).toHaveValue("Try 72 feet instead");
  });

  it("DANGLING_REFERENCE clears the follow-up", async () => {
    const { failure } = await followUp(error(422, "VALIDATION_FAILED", [{ code: "DANGLING_REFERENCE", path: "follows_proposal_id", value: P.repaired_90ft.proposal_id }]));
    expect(failure).toHaveTextContent("The proposal you were following no longer exists in this project.");
    expect(screen.getByText("Describe a change")).toBeInTheDocument();
    expect(await box()).toHaveValue("Try 72 feet instead");
  });

  it("PROPOSAL_NOT_LATEST refreshes the list and follows the thread's latest, keeping the text", async () => {
    const newer = {
      ...fixture.proposal_list.proposals.find((s) => s.proposal_id === P.repaired_90ft.proposal_id)!,
      proposal_id: "99999999-0000-4000-8000-000000000009",
      follows_proposal_id: P.repaired_90ft.proposal_id,
      thread_position: 3,
      request_text: "Make it 80 feet wide",
    };
    let posted = false;
    renderApp({
      proposal: P.repaired_90ft.proposal_id,
      override: (c) => {
        if (c.method === "POST" && c.path === `${base}/proposals`) {
          posted = true;
          return error(422, "VALIDATION_FAILED", [{ code: "PROPOSAL_NOT_LATEST", path: "follows_proposal_id", value: P.repaired_90ft.proposal_id }]);
        }
        if (posted && isGet(c, `${base}/proposals`)) return ok({ ...fixture.proposal_list, proposals: [newer, ...fixture.proposal_list.proposals] });
        return undefined;
      },
    });
    await userEvent.click(within(await card()).getByRole("button", { name: "Follow up" }));
    await userEvent.type(await box(), "Try 72 feet instead");
    await userEvent.click(within(await panel()).getByRole("button", { name: "Send" }));
    expect(await screen.findByText("Follow up on: “Make it 80 feet wide”")).toBeInTheDocument();
    expect(await box()).toHaveValue("Try 72 feet instead");
  });
});

describe("4. cards (§6.1–§6.3)", () => {
  const order = (c: HTMLElement, ids: string[]) => {
    const found = ids.map((id) => within(c).queryByTestId(id)).filter((e): e is HTMLElement => e !== null);
    for (let i = 1; i < found.length; i++) expect(found[i - 1]!.compareDocumentPosition(found[i]!) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    return found.length;
  };
  const PARTS = ["proposal-request", "proposal-status", "proposal-explanation", "proposal-unsupported", "proposal-steps", "proposal-repairs", "proposal-no-change", "proposal-invalid", "proposal-review", "proposal-warnings"];
  const STATUS: Record<string, string> = {
    open_move_window: "Open: waiting for your decision",
    open_stud_40ft: "Open: waiting for your decision",
    open_remove_windows: "Open: waiting for your decision",
    open_posts: "Open: waiting for your decision",
    invalid_90ft: "Could not make a valid change",
    repaired_90ft: "Open: waiting for your decision",
    partial_bathroom: "Open: waiting for your decision",
    no_change_bathroom: "No change",
    rejected_move_window: "Rejected",
    out_of_date_remove_windows: "Out of date: the project changed after this proposal was made",
  };

  for (const [name, words] of Object.entries(STATUS)) {
    it(`${name}: parts in order, the status words, the AI's text labeled, and the record's warnings as served`, async () => {
      const record = P[name as keyof typeof P];
      renderApp({ proposal: record.proposal_id, override: (c) => (isGet(c, `${base}/proposals/${record.proposal_id}`) ? ok(record) : undefined) });
      const c = await card();
      expect(c).toHaveAttribute("data-outcome", record.outcome);
      expect(c).toHaveAttribute("data-status", record.status ?? "");
      expect(c).toHaveAttribute("data-thread-position", String(record.thread_position));
      expect(within(c).getByTestId("proposal-request")).toHaveTextContent(record.request_text);
      expect(within(c).getByTestId("proposal-status")).toHaveTextContent(words);
      expect(order(c, PARTS)).toBeGreaterThanOrEqual(3);
      const warnings = within(c).getByTestId("proposal-warnings");
      expect([...warnings.querySelectorAll("li")].map((li) => li.textContent)).toEqual(record.warnings.map((w) => w.message));
      expect(record.warnings.map((w) => w.code)).toEqual(["PRELIMINARY_UNVERIFIED", "AI_GENERATED_UNVERIFIED"]);
      if (record.outcome !== "invalid" && record.explanation) {
        const ai = within(c).getByTestId("proposal-explanation");
        expect(ai).toHaveTextContent("The AI says");
        expect(ai).toHaveTextContent("Written by the AI; not checked");
        expect(ai).toHaveTextContent(record.explanation);
      }
    });
  }

  it("the partial card's notice precedes the steps", async () => {
    renderApp({ proposal: P.partial_bathroom.proposal_id });
    const c = await card();
    const note = within(c).getByTestId("proposal-unsupported");
    expect(note).toHaveAttribute("role", "note");
    expect(note).toHaveTextContent("Not done: a bathroom. The AI cannot do this part with the commands available.");
    expect(note.compareDocumentPosition(within(c).getByTestId("proposal-steps")) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(within(c).getByTestId("proposal-steps").querySelectorAll("li")).toHaveLength(1);
  });

  it("the repaired card says one attempt was refused", async () => {
    renderApp({ proposal: P.repaired_90ft.proposal_id });
    const repairs = within(await card()).getByTestId("proposal-repairs");
    expect(repairs).toHaveTextContent("The server refused the AI's first attempt; this is its corrected answer.");
    expect(within(repairs).getByText("Show")).toBeInTheDocument();
  });

  for (const [units, width] of [
    ["imperial", `90' 0"`],
    ["metric", "27.432 m"],
  ] as const) {
    it(`the invalid card lists the last attempt's two details with "Step 1:" (${units})`, async () => {
      renderApp({ proposal: P.invalid_90ft.proposal_id, units });
      const c = await card();
      expect(within(c).getByTestId("proposal-invalid")).toHaveTextContent("The AI could not produce a valid change after 3 attempts. The server refused its last attempt:");
      const items = [...within(c).getByTestId("invalid-details").querySelectorAll("li")].map((li) => li.textContent);
      expect(items).toHaveLength(2);
      for (const item of items) expect(item).toMatch(/^Step 1: /);
      expect(items).toContain(`Step 1: Footprint · width: Outside the supported range (OUT_OF_SUPPORTED_RANGE), ${width}`);
      expect(items).toContain("Step 1: Timber grid · x lines: Outside the supported range (OUT_OF_SUPPORTED_RANGE)");
      expect(c).toHaveTextContent("The AI's last answer (not valid)");
      expect(within(c).queryByRole("button", { name: "Approve" })).toBeNull();
    });
  }

  it("the no_change card shows its reason and no Approve or Reject", async () => {
    renderApp({ proposal: P.no_change_bathroom.proposal_id });
    const c = await card();
    expect(within(c).getByTestId("proposal-no-change")).toHaveTextContent(`No change: ${P.no_change_bathroom.no_change_reason}`);
    expect(within(c).queryByRole("button", { name: "Approve" })).toBeNull();
    expect(within(c).queryByRole("button", { name: "Reject" })).toBeNull();
    expect(within(c).queryByTestId("proposal-steps")).toBeNull();
  });

  it("shows request text with markup as text", async () => {
    const record = withStatus(P.no_change_bathroom, { request_text: "<b>x</b> [link](http://example.com)", explanation: "<img src=x onerror=alert(1)>" });
    renderApp({ proposal: record.proposal_id, override: (c) => (isGet(c, `${base}/proposals/${record.proposal_id}`) ? ok(record) : undefined) });
    const c = await card();
    expect(within(c).getByTestId("proposal-request").textContent).toBe("<b>x</b> [link](http://example.com)");
    expect(c.querySelector("b, img")).toBeNull();
    expect(within(c).getByTestId("proposal-explanation")).toHaveTextContent("<img src=x onerror=alert(1)>");
  });
});

describe("5. steps in words (§6.4)", () => {
  const snapshot = fixture.snapshot;
  const walls = entitiesOf(snapshot, "Wall");
  const openings = entitiesOf(snapshot, "Opening");
  const SW0 = walls.find((w) => w.generation_key === "wall/axis-x/y0/x0-x1/level-0")!;
  const W0 = walls.find((w) => w.generation_key.startsWith("wall/axis-y/x0/") && w.generation_key.endsWith("level-0"))!;
  const window0 = openings.find((o) => o.wall_id === SW0.id)!;
  const stud = entitiesOf(snapshot, "AssemblyDefinition").find((d) => d.family === "STUD_INFILL")!;
  const section8x8 = entitiesOf(snapshot, "Section").find((s) => s.nominal_label === "8x8")!;

  for (const units of ["imperial", "metric"] as const) {
    const L = (m: number) => formatLength(m, units);
    const labels = stepLabels(snapshot, units);
    const words = (step: { type: string; args: unknown }, steps: { type: string; args?: unknown }[] = [step]) => describeStep(step as ProposalStep, labels, units, steps);
    const sw0 = snapshotLabels(snapshot, units).wall(SW0.id)!.replace(/^S/, "s");
    const w0 = snapshotLabels(snapshot, units).wall(W0.id)!.replace(/^W/, "w");
    const opening0 = snapshotLabels(snapshot, units).opening(window0.id)!.replace(/^W/, "w");

    it(`describes each of the 12 types (${units})`, () => {
      expect(words({ type: "SetFootprintDimensions", args: { width_m: 12.192, depth_m: 7.3152 } })).toBe(`Set the footprint to ${L(12.192)} × ${L(7.3152)}`);
      expect(words({ type: "SetStoryHeights", args: { story_heights_m: [3.048, 2.7432] } })).toBe(`Set the story heights to ${L(3.048)} (Level 0) and ${L(2.7432)} (Level 1)`);
      expect(words({ type: "SetGableRoofParameters", args: { pitch_rad: 0.6435011087932844, eave_overhang_m: 0.6096 } })).toBe(
        `Set the roof pitch to ${formatPitch(0.6435011087932844)} and the eave overhang to ${L(0.6096)}`,
      );
      expect(
        words({ type: "SetFrameParameters", args: { joist_spacing_m: 0.6096, purlins_per_slope: 2, knee_brace_leg_m: 0.9144, knee_braces_level_1: true, knee_braces_eave: false } }),
      ).toBe(`Set the frame: joists at ${L(0.6096)}, 2 purlins per slope, knee brace legs ${L(0.9144)}, knee braces at Level 1 on, at the eaves off`);
      expect(words({ type: "SetMemberSection", args: { role: "FLOOR_JOIST", section_id: section8x8.id } })).toBe("Use 8x8 for every floor joist");
      expect(
        words({
          type: "SetTimberGrid",
          args: { x_lines: [{ fraction: 0 }, { id: "x1", fraction: 1 / 3 }, { fraction: 2 / 3 }, { fraction: 1 }], y_lines: [{ fraction: 0 }, { fraction: 0.5 }, { fraction: 1 }] },
        }),
      ).toBe("Set the grid lines: across the width at 0%, 33.3%, 66.7%, 100%; across the depth at 0%, 50%, 100%");
      expect(words({ type: "SetConnectionType", args: { junction_class: "joist-beam", connection_type: "JOIST_HANGER" } })).toBe("Use Joist hanger for Joist–beam");
      expect(words({ type: "AddSection", args: { nominal_label: "10x10", actual_width_m: 0.2413, actual_depth_m: 0.2413 } })).toBe(`Add a section 10x10, ${L(0.2413)} × ${L(0.2413)}`);
      expect(words({ type: "SetWallAssembly", args: { assembly_definition_id: stud.id } })).toBe("Switch every wall to Stud infill");
      expect(
        words({ type: "AddOpening", args: { opening_kind: "WINDOW", wall_id: SW0.id, width_m: 0.3048, height_m: 0.3048, sill_height_m: 1.8288, offset_m: 2.7432 } }),
      ).toBe(`Add a window ${L(0.3048)} × ${L(0.3048)} to the ${sw0}, sill ${L(1.8288)}, ${L(2.7432)} from the west post`);
      expect(words({ type: "AddOpening", args: { opening_kind: "DOOR", wall_id: W0.id, width_m: 0.9144, height_m: 2.0, sill_height_m: 0, offset_m: 1 } })).toBe(
        `Add a door ${L(0.9144)} × ${L(2.0)} to the ${w0}, sill ${L(0)}, ${L(1)} from the south post`,
      );
      expect(words({ type: "SetOpening", args: { opening_id: window0.id, width_m: 1.524, height_m: 1.2192, sill_height_m: 0.9144, offset_m: 1.1668 } })).toBe(
        `Change the ${opening0} to ${L(1.524)} × ${L(1.2192)}, sill ${L(0.9144)}, ${L(1.1668)} from the west post`,
      );
      expect(words({ type: "RemoveOpening", args: { opening_id: window0.id } })).toBe(`Remove the ${opening0}`);
    });
  }

  it(`"Use 10x10 posts" reads as D094's example, with the step reference`, () => {
    const labels = stepLabels(snapshot, "imperial");
    const steps = P.open_posts.steps;
    expect(steps.map((s) => describeStep(s, labels, "imperial", steps))).toEqual([`Add a section 10x10, 0' 9 1/2" × 0' 9 1/2"`, "Use the section added in step 1 for every post"]);
    const opening = [
      { type: "AddOpening", args: { opening_kind: "WINDOW", wall_id: SW0.id, width_m: 1, height_m: 1, sill_height_m: 1, offset_m: 1 } },
      { type: "RemoveOpening", args: { opening_id: { created_by_step: 0 } } },
    ];
    expect(describeStep(opening[1] as ProposalStep, labels, "imperial", opening)).toBe("Remove the opening added in step 1");
  });

  it("shows an unknown type, or an ID the base does not have, as its type and JSON", () => {
    const labels = stepLabels(snapshot, "imperial");
    expect(describeStep({ type: "SetRoomCount", args: { rooms: 3 } }, labels, "imperial", [])).toBe('SetRoomCount {"rooms":3}');
    const unknownId = "00000000-0000-4000-8000-00000000dead";
    expect(describeStep({ type: "RemoveOpening", args: { opening_id: unknownId } } as ProposalStep, labels, "imperial", [])).toBe(`RemoveOpening {"opening_id":"${unknownId}"}`);
  });

  it("reads labels for a proposal made on an earlier head from its base revision, fetched once", async () => {
    const newHead = fixture.revisions_with_proposal[1]!.revision_id;
    const calls = renderApp({
      proposal: P.out_of_date_remove_windows.proposal_id,
      override: (c) => (isGet(c, base) ? ok({ ...fixture.project, head_revision_id: newHead }) : undefined),
    });
    const c = await card();
    const first = within(c).getByTestId("proposal-steps").querySelector("li")!;
    await waitFor(() => expect(first.textContent).toMatch(/^Remove the window /));
    const fetched = calls.filter((x) => isGet(x, `${base}/revisions/${head}`));
    expect(fetched).toHaveLength(1);
    await userEvent.click(within(c).getByRole("button", { name: "Show result" }));
    expect(calls.filter((x) => isGet(x, `${base}/revisions/${head}`))).toHaveLength(1);
  });

  it("words the status of every summary as the card does", () => {
    const sequenceOf = (id: string) => fixture.revisions_with_proposal.find((r) => r.revision_id === id)?.sequence;
    expect(statusText(P.applied_stud_40ft, sequenceOf)).toBe("Applied as revision 2");
    expect(statusText(withStatus(P.repaired_90ft, { status: "superseded", superseded_reason: "follow_up" }), sequenceOf)).toBe("Replaced by a follow-up");
  });
});

describe("6. review (§7)", () => {
  it("previews ApplyProposal on the record's base with a new command_id and shows the stud infill impact", async () => {
    const calls = renderApp({ proposal: P.open_stud_40ft.proposal_id });
    const review = await screen.findByTestId("proposal-review");
    await within(review).findByTestId("impact-members");
    const command = previews(calls)[0]!.body as { command_id: string; type: string; base_revision_id: string; args: unknown };
    expect(command).toEqual({
      command_id: expect.stringMatching(UUID),
      project_id: projectId,
      base_revision_id: P.open_stud_40ft.base_revision_id,
      type: "ApplyProposal",
      args: { proposal_id: P.open_stud_40ft.proposal_id },
    });
    expect(within(review).getByTestId("impact-members")).toHaveTextContent("Timber members: 6 added, 0 removed, 155 updated.");
    expect(within(review).getByTestId("impact-wall-framing")).toHaveTextContent("Wall framing: 258 added, 79 removed, 0 updated.");
    expect(within(review).getByTestId("impact-artifacts")).toHaveTextContent("Updates: 2D plan, 3D model, Timber schedule, Assembly schedule, Estimate.");
    expect(review).toHaveTextContent("Classification: consequential (vs03-change-classes-1)");
    const steps = [...within(await card()).getByTestId("proposal-steps").querySelectorAll("li")];
    expect(steps.map((li) => li.getAttribute("data-classification"))).toEqual(["consequential", "consequential"]);
    expect(steps.map((li) => li.textContent)).toEqual(["Switch every wall to Stud infill (consequential)", `Set the footprint to 40' 0" × 24' 0" (consequential)`]);
    for (const w of fixture.apply_preview_stud_40ft.warnings) expect(review).toHaveTextContent(w.message);
  });

  it(`shows D088's block for "Remove every window" with 19 windows`, async () => {
    renderApp({ proposal: P.open_remove_windows.proposal_id });
    const block = await within(await screen.findByTestId("proposal-review")).findByTestId("removed-openings");
    expect(block).toHaveTextContent("These 19 openings will be removed. Undo restores them.");
    const items = [...block.querySelectorAll("li")];
    expect(items).toHaveLength(19);
    for (const li of items) expect(li.textContent).toMatch(/^Window /);
  });

  it("still requires Approve for one routine step", async () => {
    renderApp({ proposal: P.open_move_window.proposal_id });
    const c = await card();
    await waitFor(() => expect(within(c).getByTestId("proposal-steps").querySelector("li")).toHaveAttribute("data-classification", "routine"));
    expect(within(c).getByTestId("proposal-review")).toHaveTextContent("Classification: consequential");
    expect(within(c).getByRole("button", { name: "Approve" })).toBeEnabled();
  });

  it("Approve commits the same command with the token, then re-reads the record", async () => {
    const applied = fixture.revisions_with_proposal[1]!.revision_id;
    let committed = false;
    const calls = renderApp({
      proposal: P.open_stud_40ft.proposal_id,
      override: (c) => {
        if (c.method === "POST" && c.path === `${base}/commands/commit`) return (committed = true), ok(commitResponse(applied, 2), 201);
        if (!committed) return undefined;
        if (isGet(c, `${base}/proposals/${P.open_stud_40ft.proposal_id}`)) return ok(P.applied_stud_40ft);
        if (isGet(c, `${base}/revisions`)) return ok({ revisions: fixture.revisions_with_proposal });
        if (isGet(c, base)) return ok({ ...fixture.project, head_revision_id: applied });
        return undefined;
      },
    });
    const approve = await within(await card()).findByRole("button", { name: "Approve" });
    await waitFor(() => expect(approve).toBeEnabled());
    await userEvent.click(approve);
    await waitFor(() => expect(commits(calls)).toHaveLength(1));
    const preview = previews(calls)[0]!.body as { command_id: string };
    expect(commits(calls)[0]!.body).toEqual({ command: preview, preview_token: fixture.apply_preview_stud_40ft.preview_token });
    const c = await card();
    await waitFor(() => expect(within(c).getByTestId("proposal-status")).toHaveTextContent("Applied as revision 2"));
    expect(within(c).getByRole("button", { name: "Undo" })).toBeInTheDocument();
    expect(screen.getByTestId("views-paired").getAttribute("data-candidate")).toBeNull();
  });

  it("Reject posts {} and shows Rejected", async () => {
    const rejected = withStatus(P.open_move_window, { status: "rejected", closed_at: "2026-11-19T12:00:00.000000Z" });
    const calls = renderApp({
      proposal: P.open_move_window.proposal_id,
      override: (c) => (c.method === "POST" && c.path.endsWith("/reject") ? ok(rejected) : undefined),
    });
    await userEvent.click(within(await card()).getByRole("button", { name: "Reject" }));
    await waitFor(() => expect(within(screen.getByTestId("proposal-card")).getByTestId("proposal-status")).toHaveTextContent("Rejected"));
    const post = calls.find((c) => c.method === "POST" && c.path.endsWith("/reject"))!;
    expect(post.path).toBe(`${base}/proposals/${P.open_move_window.proposal_id}/reject`);
    expect(post.body).toEqual({});
    expect(commits(calls)).toHaveLength(0);
  });

  it("REVISION_CONFLICT reloads and shows the out-of-date card", async () => {
    let conflicted = false;
    const stale = withStatus(P.open_stud_40ft, { status: "superseded", superseded_reason: "head_moved" });
    renderApp({
      proposal: P.open_stud_40ft.proposal_id,
      override: (c) => {
        if (c.method === "POST" && c.path === `${base}/commands/preview`) return (conflicted = true), error(409, "REVISION_CONFLICT");
        if (conflicted && isGet(c, `${base}/proposals/${P.open_stud_40ft.proposal_id}`)) return ok(stale);
        return undefined;
      },
    });
    const notice = await screen.findByTestId("proposal-notice");
    expect(notice).toHaveTextContent("The project changed since this proposal was made, so it cannot be applied. Ask again.");
    const c = await card();
    expect(within(c).getByTestId("proposal-status")).toHaveTextContent("Out of date: the project changed after this proposal was made");
    expect(within(c).queryByRole("button", { name: "Approve" })).toBeNull();
    expect(within(c).getByRole("button", { name: "Ask again" })).toBeInTheDocument();
  });

  it("PREVIEW_EXPIRED previews again with the same command and asks again", async () => {
    let expired = true;
    const calls = renderApp({
      proposal: P.open_stud_40ft.proposal_id,
      override: (c) => (c.method === "POST" && c.path === `${base}/commands/commit` && expired ? ((expired = false), error(422, "PREVIEW_EXPIRED")) : undefined),
    });
    const approve = await within(await card()).findByRole("button", { name: "Approve" });
    await waitFor(() => expect(approve).toBeEnabled());
    await userEvent.click(approve);
    expect(await screen.findByTestId("proposal-notice")).toHaveTextContent("The review expired, so it was refreshed. Check it and approve again.");
    const ids = previews(calls).map((c) => (c.body as { command_id: string }).command_id);
    expect(ids).toHaveLength(2);
    expect(ids[0]).toBe(ids[1]);
  });

  it("PROPOSAL_NOT_OPEN re-reads the record and shows its new status", async () => {
    let closed = false;
    renderApp({
      proposal: P.open_stud_40ft.proposal_id,
      override: (c) => {
        if (c.method === "POST" && c.path === `${base}/commands/commit`)
          return (closed = true), error(422, "VALIDATION_FAILED", [{ code: "PROPOSAL_NOT_OPEN", path: "args.proposal_id", value: "applied" }]);
        if (closed && isGet(c, `${base}/proposals/${P.open_stud_40ft.proposal_id}`)) return ok(P.applied_stud_40ft);
        return undefined;
      },
    });
    const approve = await within(await card()).findByRole("button", { name: "Approve" });
    await waitFor(() => expect(approve).toBeEnabled());
    await userEvent.click(approve);
    expect(await screen.findByTestId("proposal-notice")).toHaveTextContent("This proposal was already applied.");
    expect(within(await card()).getByTestId("proposal-status")).toHaveTextContent(/^Applied/);
  });

  it("Undo on an applied card previews UndoToRevision to the base through the dialog", async () => {
    const applied = fixture.revisions_with_proposal[1]!.revision_id;
    const calls = renderApp({
      proposal: P.applied_stud_40ft.proposal_id,
      override: (c) => {
        if (isGet(c, `${base}/proposals/${P.applied_stud_40ft.proposal_id}`)) return ok(P.applied_stud_40ft);
        if (isGet(c, `${base}/revisions`)) return ok({ revisions: fixture.revisions_with_proposal });
        if (isGet(c, base)) return ok({ ...fixture.project, head_revision_id: applied });
        return undefined;
      },
    });
    await userEvent.click(await within(await card()).findByRole("button", { name: "Undo" }));
    expect(await screen.findByTestId("impact-dialog")).toBeInTheDocument();
    expect(previews(calls).map((c) => c.body)).toContainEqual(
      expect.objectContaining({ type: "UndoToRevision", base_revision_id: applied, args: { target_revision_id: P.applied_stud_40ft.base_revision_id } }),
    );
  });

  it("disables Approve while an editor command is in flight", async () => {
    renderApp({
      proposal: P.open_stud_40ft.proposal_id,
      override: (c) => (c.method === "POST" && c.path === `${base}/commands/preview` && (c.body as { type: string }).type === "SetFootprintDimensions" ? new Promise<Reply>(() => {}) : undefined),
    });
    const approve = await within(await card()).findByRole("button", { name: "Approve" });
    await waitFor(() => expect(approve).toBeEnabled());
    await userEvent.click(screen.getByRole("button", { name: "Preview" }));
    await waitFor(() => expect(approve).toBeDisabled());
  });
});

describe("7. views (§8)", () => {
  const mesh = () => document.querySelector("figure.mesh3d")!;

  it("loads the candidate with the preview's command_id, under the banner, and Before shows the head", async () => {
    const calls = renderApp({ proposal: P.open_stud_40ft.proposal_id });
    const banner = await screen.findByTestId("candidate-banner");
    expect(banner).toHaveTextContent("Showing the proposal's result. Nothing is saved until you approve.");
    await waitFor(() => expect(screen.getByTestId("views-paired")).toHaveAttribute("data-candidate", "after"));
    const views = calls.find((c) => c.method === "GET" && c.path.includes("/views?"))!;
    const preview = previews(calls)[0]!.body as { command_id: string };
    expect(new URL(views.path, "http://x").searchParams.get("command_id")).toBe(preview.command_id);
    expect(mesh()).toHaveAttribute("data-framing-count", "258");
    await userEvent.click(within(banner).getByRole("button", { name: "Before" }));
    expect(screen.getByTestId("views-paired")).toHaveAttribute("data-candidate", "before");
    expect(mesh()).toHaveAttribute("data-framing-count", "79");
  });

  it("keeps the plane and the switches across the toggle", async () => {
    renderApp({ proposal: P.open_stud_40ft.proposal_id });
    const banner = await screen.findByTestId("candidate-banner");
    await waitFor(() => expect(mesh()).toHaveAttribute("data-framing-count", "258"));
    await userEvent.click(screen.getByRole("button", { name: "Level 1" }));
    await userEvent.click(screen.getByRole("switch", { name: "Wall layers" }));
    const layers = (screen.getByRole("switch", { name: "Wall layers" }) as HTMLInputElement).checked;
    await userEvent.click(within(banner).getByRole("button", { name: "Before" }));
    expect(screen.getByRole("button", { name: "Level 1" })).toHaveAttribute("aria-pressed", "true");
    expect((screen.getByRole("switch", { name: "Wall layers" }) as HTMLInputElement).checked).toBe(layers);
  });

  it("clears the selection on entering and ignores picks in the candidate", async () => {
    renderApp();
    const row = (await screen.findByTestId("schedule-members")).querySelector("tbody tr")!;
    await userEvent.click(row);
    expect(row).toHaveAttribute("aria-selected", "true");
    window.location.hash = href({ name: "workspace", projectId, revisionId: null, proposalId: P.open_stud_40ft.proposal_id });
    await screen.findByTestId("candidate-banner");
    await waitFor(() => expect(screen.getByTestId("schedule-members").querySelector("tbody tr")).toHaveAttribute("aria-selected", "false"));
    const member = document.querySelector(".plan2d [data-member-id]");
    if (member) await userEvent.click(member);
    expect(screen.getByTestId("schedule-members").querySelectorAll('tr[aria-selected="true"]')).toHaveLength(0);
  });

  it("returns to the head on Close and on Reject", async () => {
    const rejected = withStatus(P.open_stud_40ft, { status: "rejected" });
    renderApp({ proposal: P.open_stud_40ft.proposal_id, override: (c) => (c.method === "POST" && c.path.endsWith("/reject") ? ok(rejected) : undefined) });
    await screen.findByTestId("candidate-banner");
    await userEvent.click(within(await card()).getByRole("button", { name: "Reject" }));
    await waitFor(() => expect(screen.queryByTestId("candidate-banner")).toBeNull());
    expect(screen.getByTestId("views-paired").getAttribute("data-candidate")).toBeNull();
    cleanup();
    renderApp({ proposal: P.open_stud_40ft.proposal_id });
    await screen.findByTestId("candidate-banner");
    await userEvent.click(within(await card()).getByRole("button", { name: "Close" }));
    await waitFor(() => expect(screen.queryByTestId("proposal-card")).toBeNull());
    expect(screen.queryByTestId("candidate-banner")).toBeNull();
  });

  it("a views failure shows Retry and leaves Approve enabled", async () => {
    let fail = true;
    renderApp({ proposal: P.open_stud_40ft.proposal_id, override: (c) => (c.method === "GET" && c.path.includes("/views?") && fail ? error(500, "INTERNAL") : undefined) });
    const failed = await screen.findByTestId("candidate-error");
    expect(failed).toHaveTextContent("The proposal's views could not be loaded.");
    expect(within(await card()).getByRole("button", { name: "Approve" })).toBeEnabled();
    fail = false;
    await userEvent.click(within(failed).getByRole("button", { name: "Retry" }));
    await waitFor(() => expect(mesh()).toHaveAttribute("data-framing-count", "258"));
  });

  it("Show result on a closed card loads views with a new command_id and Before from the base revision", async () => {
    const calls = renderApp({
      proposal: P.rejected_move_window.proposal_id,
      override: (c) => (c.method === "GET" && c.path.includes(`/proposals/${P.rejected_move_window.proposal_id}/views?`) ? ok(fixture.proposal_views_stud_40ft) : undefined),
    });
    await userEvent.click(within(await card()).getByRole("button", { name: "Show result" }));
    const banner = await screen.findByTestId("candidate-banner");
    expect(banner).toHaveTextContent("Showing this proposal's result");
    const views = calls.find((c) => c.method === "GET" && c.path.includes("/views?"))!;
    expect(new URL(views.path, "http://x").searchParams.get("command_id")).toMatch(UUID);
    expect(previews(calls)).toHaveLength(0);
    expect(calls.some((c) => c.method === "GET" && c.path === `${base}/artifacts/plan2d?revision_id=${P.rejected_move_window.base_revision_id}`)).toBe(true);
    expect(calls.some((c) => c.method === "GET" && c.path === `${base}/artifacts/mesh3d?revision_id=${P.rejected_move_window.base_revision_id}`)).toBe(true);
    await userEvent.click(within(await card()).getByRole("button", { name: "Hide result" }));
    expect(screen.queryByTestId("candidate-banner")).toBeNull();
  });
});

describe("8. threads (§6.5, §6.6)", () => {
  it("Follow up on a thread's latest sets the label and sends its ID", async () => {
    const calls = renderApp({ proposal: P.repaired_90ft.proposal_id, override: (c) => (c.method === "POST" && c.path === `${base}/proposals` ? ok(P.open_posts, 201) : undefined) });
    await userEvent.click(within(await card()).getByRole("button", { name: "Follow up" }));
    expect(screen.getByText(`Follow up on: “${P.repaired_90ft.request_text}”`)).toBeInTheDocument();
    expect(await box()).toHaveFocus();
    await userEvent.type(await box(), "Try 72 feet instead");
    await userEvent.click(within(await panel()).getByRole("button", { name: "Send" }));
    await waitFor(() => expect(creates(calls)).toHaveLength(1));
    expect(creates(calls)[0]!.body).toMatchObject({ request_text: "Try 72 feet instead", follows_proposal_id: P.repaired_90ft.proposal_id });
  });

  it("an older entry links to the thread's latest and offers no Follow up", async () => {
    renderApp({ proposal: P.invalid_90ft.proposal_id });
    const c = await card();
    const later = await within(c).findByTestId("thread-latest");
    expect(later).toHaveTextContent(`Later in this thread: ${P.repaired_90ft.request_text}`);
    expect(within(later).getByRole("link")).toHaveAttribute("href", href({ name: "workspace", projectId, revisionId: null, proposalId: P.repaired_90ft.proposal_id }));
    expect(within(c).queryByRole("button", { name: "Follow up" })).toBeNull();
  });

  it("the card lists the earlier entries", async () => {
    renderApp({ proposal: P.repaired_90ft.proposal_id });
    const thread = await within(await card()).findByTestId("proposal-thread");
    expect(thread).toHaveTextContent("Earlier in this thread:");
    expect(within(thread).getByRole("link", { name: P.invalid_90ft.request_text })).toHaveAttribute(
      "href",
      href({ name: "workspace", projectId, revisionId: null, proposalId: P.invalid_90ft.proposal_id }),
    );
    expect(await card()).toHaveTextContent("Follow-up 2 in this thread");
  });

  it("Ask again on an out-of-date card fills the box as a follow-up without sending", async () => {
    const calls = renderApp({ proposal: P.out_of_date_remove_windows.proposal_id });
    const c = await card();
    expect(c).toHaveTextContent("Ask again to get a proposal for the current project.");
    expect(within(c).queryByRole("button", { name: "Approve" })).toBeNull();
    await userEvent.click(within(c).getByRole("button", { name: "Ask again" }));
    expect(await box()).toHaveValue("Remove every window");
    expect(screen.getByText("Follow up on: “Remove every window”")).toBeInTheDocument();
    expect(await box()).toHaveFocus();
    expect(creates(calls)).toHaveLength(0);
  });
});

describe("9. history and route (§10)", () => {
  it("marks a revision made from a proposal and links to its card", async () => {
    renderApp({ override: (c) => (isGet(c, `${base}/revisions`) ? ok({ revisions: fixture.revisions_with_proposal }) : undefined) });
    const entry = await waitFor(() => {
      const li = screen.getByTestId("history").querySelector(`li[data-proposal-id="${P.applied_stud_40ft.proposal_id}"]`);
      expect(li).not.toBeNull();
      return li as HTMLElement;
    });
    await waitFor(() => expect(entry).toHaveTextContent(`2. AI proposal: “${P.applied_stud_40ft.request_text}” · ${fixture.revisions_with_proposal[1]!.revision_id.slice(0, 8)}`));
    await userEvent.click(within(entry).getByRole("link", { name: "Proposal" }));
    expect(await card()).toHaveAttribute("data-proposal-id", P.applied_stud_40ft.proposal_id);
  });

  it("fetches a marked revision's request text when the list does not hold it", async () => {
    const calls = renderApp({
      override: (c) =>
        isGet(c, `${base}/revisions`) ? ok({ revisions: fixture.revisions_with_proposal }) : isGet(c, `${base}/proposals`) ? ok({ proposals: [], next_before: null }) : undefined,
    });
    const entry = await waitFor(() => {
      const li = screen.getByTestId("history").querySelector(`li[data-proposal-id]`);
      expect(li).not.toBeNull();
      return li as HTMLElement;
    });
    await waitFor(() => expect(entry).toHaveTextContent(`AI proposal: “${P.applied_stud_40ft.request_text}”`));
    expect(calls.filter((c) => isGet(c, `${base}/proposals/${P.applied_stud_40ft.proposal_id}`))).toHaveLength(1);
  });

  it("round-trips the proposal route; the existing routes are unchanged", () => {
    const route = { name: "workspace" as const, projectId, revisionId: null, proposalId: P.open_posts.proposal_id };
    expect(href(route)).toBe(`#/projects/${projectId}/proposals/${P.open_posts.proposal_id}`);
    expect(parseRoute(href(route))).toEqual(route);
    expect(parseRoute(`#/projects/${projectId}/revisions/${head}`)).toEqual({ name: "workspace", projectId, revisionId: head });
    expect(parseRoute(`#/projects/${projectId}`)).toEqual({ name: "workspace", projectId, revisionId: null });
  });

  it("shows Proposal not found for an unknown proposal", async () => {
    renderApp({ proposal: "00000000-0000-4000-8000-00000000beef" });
    expect(await screen.findByTestId("proposal-not-found")).toHaveTextContent("Proposal not found.");
    expect(screen.getByTestId("proposal-list")).toBeInTheDocument();
  });
});

describe("12. honest (AC3-07)", () => {
  const CLAIM = /\b(safe|compliant|adequate|verified)\b/i;
  for (const [name, record] of Object.entries(P).filter(([n]) => n !== "applied_stud_40ft")) {
    it(`${name}: both warnings, the explanation labeled as the AI's, and no claim beyond the served warnings`, async () => {
      renderApp({ proposal: record.proposal_id, override: (c) => (isGet(c, `${base}/proposals/${record.proposal_id}`) ? ok(record) : undefined) });
      const c = await card();
      if (applyPreviewOf(record.proposal_id)) await within(c).findByTestId("impact-members");
      const served = [...record.warnings, ...fixture.apply_preview_stud_40ft.warnings].map((w) => w.message);
      expect(within(c).getByTestId("proposal-warnings").querySelectorAll("li")).toHaveLength(2);
      if (record.explanation) expect(c).toHaveTextContent("Written by the AI; not checked");
      let text = c.textContent ?? "";
      for (const message of served) text = text.split(message).join("");
      expect(text).not.toMatch(CLAIM);
      expect(screen.getByTestId("preliminary-banner")).toHaveTextContent(fixture.envelopes.plan2d.warnings.find((w) => w.code === "PRELIMINARY_UNVERIFIED")!.message);
    });
  }

  it("the impact shows the preview's warnings", async () => {
    renderApp({ proposal: P.open_stud_40ft.proposal_id });
    const review = await screen.findByTestId("proposal-review");
    await within(review).findByTestId("impact-members");
    const listed = [...review.querySelectorAll(".warnings li")].map((li) => li.textContent);
    expect(listed).toEqual(fixture.apply_preview_stud_40ft.warnings.map((w) => w.message));
    const banner = await screen.findByTestId("candidate-banner");
    expect(banner.textContent).not.toMatch(CLAIM);
  });
});
