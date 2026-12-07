/**
 * The project's proposals for the panel and the history (UI-005 §4, §6.6, §9, §10): the AI's status, the
 * list (first page, then Show earlier), the open record, the records fetched by ID (thread entries and
 * history marks), and the base revision's snapshot for the open card's labels. Nothing is polled: the
 * workspace re-reads after commits (§10).
 */

import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { ApiError, type Api } from "../api/client";
import type { AiStatus, ProposalRecord, ProposalSummary, RevisionSummary, Snapshot } from "../api/types";

/** A list summary or a full record: what the list, the threads, and the history need from either. */
export type Known = ProposalSummary | ProposalRecord;

export type RecordState =
  | { kind: "none" }
  | { kind: "loading"; proposalId: string }
  | { kind: "loaded"; record: ProposalRecord }
  | { kind: "not-found"; proposalId: string }
  | { kind: "error"; proposalId: string; error: unknown };

/** Earlier entries fetched by `follows_proposal_id` for one card: at most 9 (D105: 10 per thread). */
const THREAD_FETCH_LIMIT = 9;

export interface ProposalsOptions {
  api: Api;
  projectId: string;
  /** The open card's proposal, from the route. */
  proposalId: string | null;
  revisions: RevisionSummary[];
  /** The head snapshot, when loaded (labels for a proposal made on the head). */
  headSnapshot: Snapshot | null;
  onError: (error: unknown) => void;
}

export function useProposals({ api, projectId, proposalId, revisions, headSnapshot, onError }: ProposalsOptions) {
  const [status, setStatus] = useState<AiStatus | null>(null);
  const [statusError, setStatusError] = useState<unknown>(null);
  const [list, setList] = useState<ProposalSummary[] | null>(null);
  const [nextBefore, setNextBefore] = useState<string | null>(null);
  const [listError, setListError] = useState<unknown>(null);
  const [byId, setById] = useState<Record<string, Known>>({});
  const [record, setRecordState] = useState<RecordState>({ kind: "none" });
  const [baseSnapshots, setBaseSnapshots] = useState<Record<string, Snapshot>>({});
  const requested = useRef(new Set<string>());
  const openId = useRef(proposalId);
  openId.current = proposalId;

  const remember = useCallback((items: Known[]) => setById((m) => ({ ...m, ...Object.fromEntries(items.map((k) => [k.proposal_id, k])) })), []);

  /** `GET /api/v1/ai`, once per workspace load and again after a 503 (§9). */
  const refreshStatus = useCallback(async (): Promise<AiStatus | null> => {
    try {
      const next = await api.aiStatus();
      setStatus(next);
      setStatusError(null);
      return next;
    } catch (error) {
      setStatusError(error);
      if (error instanceof ApiError && error.status === 401) onError(error);
      return null;
    }
  }, [api, onError]);

  /** The first page again; earlier pages are dropped and can be shown again (§10: re-read, not polled). */
  const refreshList = useCallback(async (): Promise<ProposalSummary[] | null> => {
    try {
      const page = await api.listProposals(projectId);
      setList(page.proposals);
      setNextBefore(page.next_before);
      setListError(null);
      remember(page.proposals);
      return page.proposals;
    } catch (error) {
      setListError(error);
      onError(error);
      return null;
    }
  }, [api, projectId, remember, onError]);

  const showEarlier = useCallback(async () => {
    if (!nextBefore) return;
    try {
      const page = await api.listProposals(projectId, { before: nextBefore });
      setList((current) => [...(current ?? []), ...page.proposals.filter((p) => !(current ?? []).some((c) => c.proposal_id === p.proposal_id))]);
      setNextBefore(page.next_before);
      remember(page.proposals);
    } catch (error) {
      setListError(error);
      onError(error);
    }
  }, [api, projectId, nextBefore, remember, onError]);

  /** Re-read the open card's record. */
  const refreshRecord = useCallback(async () => {
    const id = openId.current;
    if (!id) return;
    try {
      const next = await api.getProposal(projectId, id);
      if (openId.current !== id) return;
      setRecordState({ kind: "loaded", record: next });
      remember([next]);
    } catch (error) {
      if (openId.current !== id) return;
      if (error instanceof ApiError && error.status === 404) setRecordState({ kind: "not-found", proposalId: id });
      else {
        setRecordState({ kind: "error", proposalId: id, error });
        if (error instanceof ApiError && error.status === 401) onError(error);
      }
    }
  }, [api, projectId, remember, onError]);

  /** A record the client already holds (a create's or a reject's response). */
  const setRecord = useCallback(
    (next: ProposalRecord) => {
      remember([next]);
      if (openId.current === next.proposal_id) setRecordState({ kind: "loaded", record: next });
    },
    [remember],
  );

  /** After any commit: the list's first page and the open record (§10). */
  const refresh = useCallback(async () => {
    await Promise.all([refreshList(), refreshRecord()]);
  }, [refreshList, refreshRecord]);

  useEffect(() => {
    void refreshStatus();
    void refreshList();
  }, [refreshStatus, refreshList]);

  // The open card follows the route.
  useEffect(() => {
    if (!proposalId) {
      setRecordState({ kind: "none" });
      return;
    }
    setRecordState((current) => (current.kind === "loaded" && current.record.proposal_id === proposalId ? current : { kind: "loading", proposalId }));
    void refreshRecord();
  }, [proposalId, refreshRecord]);

  const open = record.kind === "loaded" ? record.record : null;

  // History marks (§10) and earlier thread entries (§6.6) that the loaded summaries do not hold.
  useEffect(() => {
    const wanted = new Set<string>();
    for (const r of revisions) if (r.proposal_id && !byId[r.proposal_id]) wanted.add(r.proposal_id);
    let follows = open?.follows_proposal_id ?? null;
    for (let i = 0; follows && i < THREAD_FETCH_LIMIT; i++) {
      const known = byId[follows];
      if (!known) {
        wanted.add(follows);
        break;
      }
      follows = known.follows_proposal_id;
    }
    for (const id of wanted) {
      if (requested.current.has(id)) continue;
      requested.current.add(id);
      api.getProposal(projectId, id).then(
        (r) => remember([r]),
        () => undefined, // the line keeps "AI proposal"; the card says the entry could not be loaded
      );
    }
  }, [api, projectId, revisions, open, byId, remember]);

  // Labels come from the proposal's base revision (§6.4): the head's, or fetched once per base.
  const base = open?.base_revision_id ?? null;
  const baseIsHead = !!base && headSnapshot?.revision_id === base;
  useEffect(() => {
    if (!base || baseIsHead || baseSnapshots[base]) return;
    let live = true;
    api.getRevision(projectId, base).then(
      (snapshot) => live && setBaseSnapshots((m) => ({ ...m, [base]: snapshot })),
      () => undefined, // the steps then show their raw IDs (§6.4), never a guess
    );
    return () => {
      live = false;
    };
  }, [api, projectId, base, baseIsHead, baseSnapshots]);
  const baseSnapshot = !base ? null : baseIsHead ? headSnapshot : (baseSnapshots[base] ?? null);

  /** The open card's thread: the earlier entries, oldest first, and the thread's latest known entry. */
  const thread = useMemo(() => {
    if (!open) return { earlier: [] as Known[], latest: null as Known | null };
    const earlier: Known[] = [];
    let follows = open.follows_proposal_id;
    for (let i = 0; follows && i < THREAD_FETCH_LIMIT; i++) {
      const known = byId[follows];
      if (!known) break;
      earlier.unshift(known);
      follows = known.follows_proposal_id;
    }
    return { earlier, latest: latestOf(open, Object.values(byId)) };
  }, [open, byId]);

  return {
    status,
    statusError,
    refreshStatus,
    list,
    nextBefore,
    listError,
    showEarlier,
    refreshList,
    byId,
    record,
    open,
    refreshRecord,
    setRecord,
    refresh,
    baseSnapshot,
    thread,
  };
}

/** The latest known entry of a record's thread (D110: threads are linear). */
export function latestOf(entry: Known, known: Known[]): Known {
  return known.filter((k) => k.thread_id === entry.thread_id).reduce((a, b) => (b.thread_position > a.thread_position ? b : a), entry);
}

export type Proposals = ReturnType<typeof useProposals>;
