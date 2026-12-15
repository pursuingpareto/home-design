/**
 * "Ask the AI" (UI-005 §4, §9; D115, D118): the request box with its disclosure, the project's proposals
 * newest first, and the open card. On the head only; the workspace renders it there.
 */

import { useCallback, useMemo, useRef, useState } from "react";

import type { Api } from "../api/client";
import type { Alternatives } from "../alternatives/useAlternatives";
import { hasDetail } from "../alternatives/useAlternatives";
import { LIMIT_TEXT } from "../alternatives/words";
import type { ProposalRecord } from "../api/types";
import { ErrorNotice } from "../app/ErrorNotice";
import { href, navigate } from "../app/routing";
import type { UnitSystem } from "../units/length";
import { ProposalCard } from "./ProposalCard";
import { RequestBox, type FollowTarget } from "./RequestBox";
import { statusText, stepLabels } from "./steps";
import { latestOf, type Known, type Proposals } from "./useProposals";
import type { ProposalReview } from "./useProposalReview";

export interface ProposalPanelProps {
  api: Api;
  projectId: string;
  /** The open card's proposal, from the route. */
  proposalId: string | null;
  proposals: Proposals;
  review: ProposalReview;
  units: UnitSystem;
  sequenceOf: (revisionId: string) => number | undefined;
  headRevisionId: string | null;
  editorBusy: boolean;
  onUndo: (targetRevisionId: string) => void;
  onError: (error: unknown) => void;
  /** UI-007 §5.4: keeping a proposal as an alternative. */
  alternatives?: Alternatives;
}

const target = (k: Known): FollowTarget => ({ proposalId: k.proposal_id, threadId: k.thread_id, requestText: k.request_text });

export function ProposalPanel({ api, projectId, proposalId, proposals, review, units, sequenceOf, headRevisionId, editorBusy, onUndo, onError, alternatives }: ProposalPanelProps) {
  const [keeping, setKeeping] = useState(false);
  const [keepFailure, setKeepFailure] = useState<{ proposalId: string; error: unknown } | null>(null);
  const [text, setText] = useState("");
  const [follow, setFollow] = useState<FollowTarget | null>(null);
  const input = useRef<HTMLTextAreaElement>(null);
  const { status, statusError, list, open, record, baseSnapshot, thread } = proposals;
  const labels = useMemo(() => stepLabels(baseSnapshot, units), [baseSnapshot, units]);
  const openCard = (id: string | null) => navigate({ name: "workspace", projectId, revisionId: null, proposalId: id });

  const onStored = useCallback(
    (record: ProposalRecord) => {
      proposals.setRecord(record);
      void proposals.refreshList();
      openCard(record.proposal_id);
    },
    [proposals.setRecord, proposals.refreshList, projectId], // eslint-disable-line react-hooks/exhaustive-deps -- openCard is a plain navigation
  );

  const onNotLatest = useCallback(
    async (current: FollowTarget): Promise<FollowTarget | null> => {
      const page = (await proposals.refreshList()) ?? [];
      const known = [...page, ...Object.values(proposals.byId)].filter((k) => k.thread_id === current.threadId);
      const latest = known.reduce<Known | null>((a, b) => (!a || b.thread_position > a.thread_position ? b : a), null);
      return latest && latest.proposal_id !== current.proposalId ? target(latest) : null;
    },
    [proposals],
  );

  const focusBox = () => setTimeout(() => input.current?.focus(), 0);
  const followUp = (k: Known) => {
    setFollow(target(k));
    focusBox();
  };
  const askAgain = (r: ProposalRecord) => {
    // D120: the same text as a follow-up of this proposal (or of its thread's latest); nothing is sent.
    setFollow(target(latestOf(r, Object.values(proposals.byId))));
    setText(r.request_text);
    focusBox();
  };

  /** Keep as alternative (§5.4): no label, so the server's default (the request text) is used; no AI is needed. */
  const keep = async (record: ProposalRecord) => {
    if (!alternatives) return;
    setKeeping(true);
    setKeepFailure(null);
    try {
      await alternatives.create({ label: null, origin: { kind: "proposal", proposal_id: record.proposal_id } });
    } catch (error) {
      // PROPOSAL_NOT_OPEN: approved, rejected, or out of date meanwhile; the card is re-read below.
      if (!hasDetail(error, "PROPOSAL_NOT_OPEN") && !hasDetail(error, "ALTERNATIVE_LIMIT")) setKeepFailure({ proposalId: record.proposal_id, error });
      onError(error);
    } finally {
      setKeeping(false);
      await Promise.all([proposals.refreshRecord(), proposals.refreshList()]);
    }
  };

  const available = status?.available ?? null;
  const hasProposals = (list?.length ?? 0) > 0;
  // D118: no panel when the AI is off and the project has no proposals (and no proposal route is open).
  if (available === false && !hasProposals && !proposalId) return null;
  if (status === null && statusError === null) return null; // the status is loading

  return (
    <section className="proposal-panel" aria-labelledby="proposal-heading" data-testid="proposal-panel" data-ai-available={available === null ? "" : String(available)} data-ai-engine={status?.engine ?? ""}>
      <h2 id="proposal-heading">Ask the AI</h2>
      {statusError !== null && (
        <div className="notice" data-testid="ai-status-error">
          <p>Could not check whether the AI is available.</p>
          <button type="button" onClick={() => void proposals.refreshStatus()}>
            Retry
          </button>
        </div>
      )}
      {available === false && (
        <p className="notice" data-testid="ai-off">
          The AI is off on this server. Earlier proposals can still be reviewed, approved, or rejected.
        </p>
      )}
      {status?.available && (
        <RequestBox
          api={api}
          projectId={projectId}
          status={status}
          text={text}
          setText={setText}
          follow={follow}
          setFollow={setFollow}
          inputRef={input}
          onStored={onStored}
          onUnavailable={() => void proposals.refreshStatus()}
          onNotLatest={onNotLatest}
          onError={onError}
        />
      )}
      {proposals.listError !== null && <ErrorNotice error={proposals.listError} />}
      {hasProposals && (
        <>
          <h3 className="visually-hidden">Proposals</h3>
          <ol className="proposal-list" data-testid="proposal-list">
            {list!.map((s) => (
              <li
                key={s.proposal_id}
                data-proposal-id={s.proposal_id}
                data-outcome={s.outcome}
                data-status={s.status ?? ""}
                data-thread-position={s.thread_position}
                aria-current={s.proposal_id === proposalId ? "true" : undefined}
              >
                <a href={href({ name: "workspace", projectId, revisionId: null, proposalId: s.proposal_id })} title={s.request_text} className="request-line">
                  {s.request_text}
                </a>
                <span className="entry-status">
                  {statusText(s, sequenceOf)}
                  {s.thread_position > 1 && <> · Follow-up {s.thread_position}</>}
                </span>
              </li>
            ))}
          </ol>
          {proposals.nextBefore && (
            <button type="button" className="link" onClick={() => void proposals.showEarlier()}>
              Show earlier
            </button>
          )}
        </>
      )}
      {record.kind === "not-found" && (
        <p className="error" role="alert" data-testid="proposal-not-found">
          Proposal not found.
        </p>
      )}
      {record.kind === "error" && <ErrorNotice error={record.error} />}
      {record.kind === "loading" && <p role="status">Loading the proposal…</p>}
      {open && (
        <ProposalCard
          projectId={projectId}
          record={open}
          labels={labels}
          units={units}
          sequenceOf={sequenceOf}
          review={review}
          thread={thread}
          aiAvailable={status?.available === true}
          headRevisionId={headRevisionId}
          editorBusy={editorBusy}
          onFollowUp={followUp}
          onAskAgain={askAgain}
          onUndo={onUndo}
          onClose={() => openCard(null)}
          keep={
            alternatives
              ? {
                  onKeep: () => void keep(open),
                  keeping,
                  blocked: alternatives.atLimit ? LIMIT_TEXT : null,
                  error: keepFailure?.proposalId === open.proposal_id ? keepFailure.error : null,
                  label: alternatives.labelOf,
                  href: (alternativeId) => href({ name: "alternative", projectId, alternativeId }),
                }
              : undefined
          }
        />
      )}
    </section>
  );
}
