/** An in-memory HTTP fake serving the captured fixtures through the real client (createApi + openapi-fetch). */

import { createApi } from "../src/api/client";
import type { PreviewResponse, ProposalRecord } from "../src/api/types";
import { fixture } from "./fixtures";

export interface Call {
  method: string;
  path: string;
  body: unknown;
}

type Reply = { status: number; body: unknown; headers?: Record<string, string> };
type Handler = (call: Call) => Reply | undefined | Promise<Reply | undefined>;

/** The captured record with this ID; a proposal captured both open and applied is served open (the fixture's head). */
export function recordOf(proposalId: string): ProposalRecord | undefined {
  const records = Object.entries(fixture.proposals).filter(([name]) => name !== "applied_stud_40ft").map(([, r]) => r);
  return records.find((r) => r.proposal_id === proposalId);
}

/** The captured ApplyProposal preview of this proposal, if any. */
export function applyPreviewOf(proposalId: string): PreviewResponse | undefined {
  const p = fixture.proposals;
  const byId: Record<string, PreviewResponse> = {
    [p.open_stud_40ft.proposal_id]: fixture.apply_preview_stud_40ft,
    [p.open_remove_windows.proposal_id]: fixture.apply_preview_remove_windows,
    [p.open_posts.proposal_id]: fixture.apply_preview_posts,
    [p.open_move_window.proposal_id]: fixture.apply_preview_move_window,
  };
  return byId[proposalId];
}

export function fakeApi(override?: Handler) {
  const calls: Call[] = [];
  const pid = fixture.project.project_id;
  const base = `/api/v1/projects/${pid}`;
  const fetchImpl = async (input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
    const request = input instanceof Request ? input : new Request(input, init);
    const url = new URL(request.url);
    const text = request.method === "GET" ? "" : await request.text();
    const call = { method: request.method, path: url.pathname + url.search, body: text ? JSON.parse(text) : null };
    calls.push(call);
    const custom = await override?.(call);
    const reply = custom ?? route(call);
    if (reply.status === 0) throw new TypeError("Failed to fetch"); // a network failure
    // A 204 has no body (UI-006: DELETE …/site).
    return new Response(reply.status === 204 ? null : JSON.stringify(reply.body), {
      status: reply.status,
      headers: { "content-type": "application/json", "x-request-id": "11111111-2222-4333-8444-555555555555", ...reply.headers },
    });
  };

  function route({ method, path, body }: Call): Reply {
    const p = path.split("?")[0];
    if (method === "GET" && p === "/api/v1/projects") return { status: 200, body: { projects: [fixture.project] } };
    if (method === "GET" && p === base) return { status: 200, body: fixture.project };
    if (method === "GET" && p === `${base}/revisions`) return { status: 200, body: { revisions: fixture.revisions } };
    if (method === "GET" && p?.startsWith(`${base}/revisions/`)) return { status: 200, body: fixture.snapshot };
    if (method === "GET" && p === `${base}/artifacts`) return { status: 200, body: fixture.manifest };
    const artifact = p?.match(/\/artifacts\/(\w+)$/)?.[1] as keyof typeof fixture.envelopes | undefined;
    if (method === "GET" && artifact && fixture.envelopes[artifact]) return { status: 200, body: fixture.envelopes[artifact] };
    if (method === "GET" && p === `${base}/price-book`) return { status: 200, body: { price_book: null } };
    // UI-006 §16: the site (none by default), the stand-ins' status, and no carbon book.
    if (method === "GET" && p === `${base}/site`) return { status: 200, body: { site: null } };
    if (method === "GET" && p === "/api/v1/site-lookup") return { status: 200, body: fixture.site_lookup_standin };
    if (method === "GET" && p === `${base}/carbon-book`) return { status: 200, body: { carbon_book: null } };
    if (method === "POST" && p === `${base}/commands/preview`) {
      // UI-005 §14: an ApplyProposal preview by its proposal.
      const command = body as { type?: string; args?: { proposal_id?: string } } | null;
      if (command?.type === "ApplyProposal") {
        const preview = applyPreviewOf(command.args?.proposal_id ?? "");
        return preview ? { status: 200, body: preview } : { status: 422, body: { error: { code: "VALIDATION_FAILED", message: "Invalid.", details: [], request_id: "x" } } };
      }
      return { status: 200, body: fixture.width_preview };
    }
    // UI-005 §14: the AI's status (scripted), the proposal list, records by ID, and the stud infill views.
    if (method === "GET" && p === "/api/v1/ai") return { status: 200, body: fixture.ai_status_scripted };
    if (method === "GET" && p === `${base}/proposals`) return { status: 200, body: fixture.proposal_list };
    const record = p?.match(/\/proposals\/([0-9a-f-]{36})$/)?.[1];
    if (method === "GET" && record) {
      const found = recordOf(record);
      if (found) return { status: 200, body: found };
    }
    const views = p?.match(/\/proposals\/([0-9a-f-]{36})\/views$/)?.[1];
    if (method === "GET" && views && views === fixture.proposal_views_stud_40ft.proposal_id) return { status: 200, body: fixture.proposal_views_stud_40ft };
    return { status: 404, body: { error: { code: "NOT_FOUND", message: "Not found.", details: [], request_id: "x" } } };
  }

  const api = createApi({ baseUrl: "http://api.test", token: () => "test-token", fetch: fetchImpl as typeof fetch });
  return { api, calls };
}
