/**
 * Reviewing a proposal (UI-005 §7, §8; D116, D117): the `ApplyProposal` preview, Approve, Reject, and the
 * candidate views.
 *
 * - The review is a second instance of the editors' command flow (`useCommandFlow`), so the token, the
 *   same `command_id` on retries, expired previews refreshed and confirmed again, and conflicts reloaded
 *   stay in one place; only the notices are worded for a proposal.
 * - One `command_id` per review: the preview, the views, and the commit use it (API-002 §8; AC3-04).
 * - The views of an open proposal load as soon as its preview succeeds; a closed proposal's on Show result,
 *   with a new `command_id` and its base revision's stored views as "Before" (§8.4).
 */

import { useCallback, useEffect, useRef, useState } from "react";

import { ApiError, type Api } from "../api/client";
import type { ApplyProposal, Command, CommitResponse, MeshEnvelope, PlanEnvelope, ProposalRecord, ProposalViews } from "../api/types";
import { newCommandId } from "../workspace/commands";
import { useCommandFlow, type FlowMessages, type FlowState } from "../workspace/useCommandFlow";
import { closedWord } from "./steps";

const CONFLICT = "The project changed since this proposal was made, so it cannot be applied. Ask again.";

/** §7.4's notices, through the shared flow. */
export const PROPOSAL_MESSAGES: FlowMessages = {
  previewConflict: CONFLICT,
  commitConflict: CONFLICT,
  applyConflict: CONFLICT,
  expired: "The review expired, so it was refreshed. Check it and approve again.",
};

export function applyCommand(projectId: string, record: ProposalRecord): ApplyProposal {
  return {
    command_id: newCommandId(),
    project_id: projectId,
    base_revision_id: record.base_revision_id,
    type: "ApplyProposal",
    args: { proposal_id: record.proposal_id },
  };
}

const proposalOf = (command: Command): string | null => (command.type === "ApplyProposal" ? command.args.proposal_id : null);

export const isNotOpen = (error: unknown): boolean => error instanceof ApiError && error.details.some((d) => d.code === "PROPOSAL_NOT_OPEN");

export interface Candidate {
  proposalId: string;
  commandId: string;
  /** "review" for an open proposal under review; "result" for a closed one's Show result. */
  kind: "review" | "result";
  views: ProposalViews | null;
  error: unknown;
  /** The base revision's stored views (a closed proposal), or null for the head's (an open one). */
  before: { plan: PlanEnvelope | null; mesh: MeshEnvelope | null } | null;
}

export interface ReviewOptions {
  api: Api;
  projectId: string;
  record: ProposalRecord | null;
  headRevisionId: string | null;
  /** The approval committed: the workspace reloads the head and re-reads the proposals. */
  onCommitted: (result: CommitResponse, command: Command) => void;
  /** A conflict: the workspace reloads the head and re-reads the proposals. */
  onConflict: () => void;
  onUnauthorized: () => void;
  refreshRecord: () => Promise<void>;
  setRecord: (record: ProposalRecord) => void;
  refreshList: () => Promise<unknown>;
}

export function useProposalReview({ api, projectId, record, headRevisionId, onCommitted, onConflict, onUnauthorized, refreshRecord, setRecord, refreshList }: ReviewOptions) {
  const flow = useCommandFlow({ api, projectId, onCommitted, onConflict, onUnauthorized, messages: PROPOSAL_MESSAGES });
  const { preview, cancel } = flow;
  const [rejecting, setRejecting] = useState(false);
  const [rejectFailure, setRejectFailure] = useState<{ proposalId: string; error: unknown } | null>(null);
  const [candidate, setCandidate] = useState<Candidate | null>(null);
  const [showing, setShowing] = useState<"after" | "before">("after");
  const started = useRef<string | null>(null);
  const reread = useRef<unknown>(null);

  const pid = record?.proposal_id ?? null;
  const isOpen = !!record && record.outcome === "proposal" && record.status === "open";
  const st = flow.state;
  const flowPid = st.step === "idle" ? null : proposalOf(st.command);

  // Opening an open proposal's card previews it at once (§7.2), on the head it was made on.
  useEffect(() => {
    if (!record) {
      started.current = null;
      return;
    }
    if (!isOpen || headRevisionId !== record.base_revision_id || started.current === record.proposal_id) return;
    started.current = record.proposal_id;
    void preview(applyCommand(projectId, record));
  }, [record, isOpen, headRevisionId, projectId, preview]);

  // Another card, or this one closed (applied, rejected, out of date): the review ends. A failure stays
  // on its own card, so its notice can be read.
  useEffect(() => {
    if (st.step === "idle" || st.step === "committing" || !flowPid) return;
    const keep = flowPid === pid && (isOpen || st.step === "error");
    if (!keep) cancel();
  }, [st, flowPid, pid, isOpen, cancel]);

  // PROPOSAL_NOT_OPEN: closed elsewhere (another tab); re-read and show its status (§7.4).
  useEffect(() => {
    if (st.step === "error" && isNotOpen(st.error) && reread.current !== st.error) {
      reread.current = st.error;
      void refreshRecord();
    }
  }, [st, refreshRecord]);

  const loadViews = useCallback(
    async (next: Candidate) => {
      setCandidate(next);
      const sameCandidate = (c: Candidate | null) => c?.commandId === next.commandId && c.proposalId === next.proposalId;
      try {
        const views = await api.proposalViews(projectId, next.proposalId, next.commandId);
        setCandidate((c) => (sameCandidate(c) ? { ...c!, views } : c));
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) onUnauthorized();
        setCandidate((c) => (sameCandidate(c) ? { ...c!, error } : c));
      }
    },
    [api, projectId, onUnauthorized],
  );

  // The candidate views of an open proposal, with the preview's command_id, once the preview succeeds (§8.2).
  const reviewCommandId = isOpen && flowPid === pid && (st.step === "review" || st.step === "committing" || st.step === "previewing") ? st.command.command_id : null;
  useEffect(() => {
    if (reviewCommandId === null) {
      setCandidate((c) => (c?.kind === "review" ? null : c));
      return;
    }
    if (st.step !== "review" || candidate?.commandId === reviewCommandId || !pid) return;
    setShowing("after");
    void loadViews({ proposalId: pid, commandId: reviewCommandId, kind: "review", views: null, error: null, before: null });
  }, [reviewCommandId, st.step, candidate?.commandId, pid, loadViews]);

  // A result shown for another card goes away with it.
  useEffect(() => {
    setCandidate((c) => (c?.kind === "result" && c.proposalId !== pid ? null : c));
  }, [pid]);

  /** Show result for a closed proposal (§8.4): views with a new command_id, Before from the base revision. */
  const showResult = useCallback(async () => {
    if (!record || record.outcome !== "proposal") return;
    const base = record.base_revision_id;
    setShowing("after");
    const next: Candidate = { proposalId: record.proposal_id, commandId: newCommandId(), kind: "result", views: null, error: null, before: { plan: null, mesh: null } };
    const before = Promise.all([api.artifact(projectId, "plan2d", base), api.artifact(projectId, "mesh3d", base)]).then(
      ([plan, mesh]) => setCandidate((c) => (c?.commandId === next.commandId ? { ...c, before: { plan, mesh } } : c)),
      (error) => setCandidate((c) => (c?.commandId === next.commandId ? { ...c, error } : c)),
    );
    await Promise.all([loadViews(next), before]);
  }, [api, projectId, record, loadViews]);

  const hideResult = useCallback(() => setCandidate((c) => (c?.kind === "result" ? null : c)), []);

  const retryViews = useCallback(() => {
    if (candidate) void loadViews({ ...candidate, views: null, error: null });
  }, [candidate, loadViews]);

  const reject = useCallback(async () => {
    if (!record) return;
    setRejecting(true);
    setRejectFailure(null);
    try {
      const next = await api.rejectProposal(projectId, record.proposal_id);
      setRecord(next);
      void refreshList();
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) onUnauthorized();
      setRejectFailure({ proposalId: record.proposal_id, error });
      if (isNotOpen(error)) await refreshRecord();
    } finally {
      setRejecting(false);
    }
  }, [api, projectId, record, setRecord, refreshList, refreshRecord, onUnauthorized]);

  /** A notice for this card (§7.4), or null. */
  let notice: string | null = null;
  if (record && flowPid === pid && st.step === "error" && st.error instanceof ApiError) {
    if (st.error.code === "REVISION_CONFLICT") notice = st.notice ?? CONFLICT;
    else if (isNotOpen(st.error) && record.status !== "open") notice = `This proposal was already ${closedWord(record.status)}.`;
  } else if (record && flowPid === pid && st.step === "review" && st.notice) {
    notice = st.notice;
  }
  if (!notice && record && rejectFailure?.proposalId === pid && isNotOpen(rejectFailure.error) && record.status !== "open") {
    notice = `This proposal was already ${closedWord(record.status)}.`;
  }
  /** A review failure that is not one of §7.4's handled cases: its details are shown, and Approve is not offered. */
  const failure: unknown =
    record && flowPid === pid && st.step === "error" && !(st.error instanceof ApiError && (st.error.code === "REVISION_CONFLICT" || isNotOpen(st.error))) ? st.error : null;
  /** A failed reject (other than PROPOSAL_NOT_OPEN, which re-reads the record): shown; Reject can be pressed again. */
  const rejectError: unknown = rejectFailure?.proposalId === pid && !isNotOpen(rejectFailure.error) ? rejectFailure.error : null;

  const reviewState: FlowState | null = record && flowPid === pid ? st : null;
  const approving = st.step === "committing";

  return {
    flow,
    reviewState,
    approving,
    approve: flow.confirm,
    reject,
    rejecting,
    notice,
    failure,
    rejectError,
    candidate,
    showing,
    setShowing,
    showResult,
    hideResult,
    retryViews,
  };
}

export type ProposalReview = ReturnType<typeof useProposalReview>;
