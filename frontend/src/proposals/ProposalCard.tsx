/**
 * A proposal's card (UI-005 §6, §7): the request, the status, the AI's text labeled as the AI's, the steps
 * in words, repairs, the outcome's body or the inline review (D116), the record's warnings, and the actions.
 * Everything the AI or the user wrote is rendered as text (React text nodes), never as markup (§17).
 */

import { useEffect, useRef } from "react";

import { ApiError } from "../api/client";
import type { ErrorDetail, PreviewStep, ProposalRecord } from "../api/types";
import { ErrorNotice } from "../app/ErrorNotice";
import { href } from "../app/routing";
import type { UnitSystem } from "../units/length";
import { ImpactContent } from "../workspace/ImpactDialog";
import type { Known } from "./useProposals";
import type { ProposalReview } from "./useProposalReview";
import { describeStep, detailParts, statusText, type StepLabels } from "./steps";

/** A server detail with its step number and its path read as a name (§6.3, D100). */
export function ProposalDetail({ detail, labels, units }: { detail: ErrorDetail; labels: StepLabels; units: UnitSystem }) {
  const { step, name, text } = detailParts(detail, labels, units);
  return (
    <>
      {step}
      <code title={detail.path}>{name}</code>: {text}
    </>
  );
}

function DetailList({ details, labels, units, testId }: { details: readonly ErrorDetail[]; labels: StepLabels; units: UnitSystem; testId: string }) {
  return (
    <ul data-testid={testId}>
      {details.map((d, i) => (
        <li key={i}>
          <ProposalDetail detail={d} labels={labels} units={units} />
        </li>
      ))}
    </ul>
  );
}

/** UI-007 §5.4: Keep as alternative, and what the card says once kept. */
export interface KeepProps {
  onKeep: () => void;
  keeping: boolean;
  /** The limit's sentence when three alternatives are open (D169), else null. */
  blocked: string | null;
  error: unknown;
  /** A kept proposal's alternative: its label (from the alternatives list) and its route. */
  label: (alternativeId: string) => string | undefined;
  href: (alternativeId: string) => string;
}

export interface ProposalCardProps {
  projectId: string;
  record: ProposalRecord;
  labels: StepLabels;
  units: UnitSystem;
  sequenceOf: (revisionId: string) => number | undefined;
  review: ProposalReview;
  thread: { earlier: Known[]; latest: Known | null };
  /** The AI's status: Follow up and Ask again need an engine (D118). */
  aiAvailable: boolean;
  headRevisionId: string | null;
  /** An editor command is in flight: Approve waits (one command at a time, UI-002 §4). */
  editorBusy: boolean;
  onFollowUp: (record: Known) => void;
  onAskAgain: (record: ProposalRecord) => void;
  onUndo: (targetRevisionId: string) => void;
  onClose: () => void;
  keep?: KeepProps;
}

export function ProposalCard({ projectId, record, labels, units, sequenceOf, review, thread, aiAvailable, headRevisionId, editorBusy, onFollowUp, onAskAgain, onUndo, onClose, keep }: ProposalCardProps) {
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => heading.current?.focus(), [record.proposal_id]);
  const link = (proposalId: string) => href({ name: "workspace", projectId, revisionId: null, proposalId });
  const state = review.reviewState;
  const preview = state && (state.step === "review" || state.step === "committing") ? state.preview : null;
  const previewSteps: PreviewStep[] = preview?.steps ?? [];
  const isOpen = record.outcome === "proposal" && record.status === "open";
  const outOfDate = record.status === "superseded" && record.superseded_reason === "head_moved";
  const isLatest = !thread.latest || thread.latest.proposal_id === record.proposal_id;
  const last = record.attempts[record.attempts.length - 1];
  const failureDetails = review.failure instanceof ApiError ? review.failure.details : [];
  const resultShown = review.candidate?.kind === "result" && review.candidate.proposalId === record.proposal_id;

  return (
    <article
      className="proposal-card"
      aria-labelledby="proposal-card-heading"
      data-testid="proposal-card"
      data-proposal-id={record.proposal_id}
      data-outcome={record.outcome}
      data-status={record.status ?? ""}
      data-thread-position={record.thread_position}
    >
      <header>
        <h3 id="proposal-card-heading" ref={heading} tabIndex={-1}>
          You asked
        </h3>
        <p className="request-text" data-testid="proposal-request">
          {record.request_text}
        </p>
        <p className="hint">
          <time dateTime={record.created_at}>{new Date(record.created_at).toLocaleString()}</time>
          {record.thread_position > 1 && <> · Follow-up {record.thread_position} in this thread</>}
        </p>
      </header>

      <p className="proposal-status" data-testid="proposal-status" data-status={record.status ?? ""} data-outcome={record.outcome}>
        {statusText(record, sequenceOf)}
        {record.status === "superseded" && record.superseded_reason === "follow_up" && record.superseded_by && (
          <>
            {" "}
            <a href={link(record.superseded_by)}>Open the follow-up</a>
          </>
        )}
      </p>
      {outOfDate && aiAvailable && <p className="notice">Ask again to get a proposal for the current project.</p>}
      {record.status === "kept" && record.alternative_id && (
        <p className="notice" data-testid="proposal-kept">
          {keep?.label(record.alternative_id) !== undefined ? `Kept as alternative '${keep.label(record.alternative_id)}'.` : "Kept as alternative."}{" "}
          {keep && <a href={keep.href(record.alternative_id)}>Open it</a>}
        </p>
      )}
      {isOpen && keep?.blocked && (
        <p className="notice" data-testid="keep-limit">
          {keep.blocked}
        </p>
      )}
      {keep?.error !== undefined && keep.error !== null && <ErrorNotice error={keep.error} />}
      {review.notice && (
        <p className="notice" role="status" data-testid="proposal-notice">
          {review.notice}
        </p>
      )}

      {record.outcome !== "invalid" && record.explanation !== "" && (
        <section className="ai-text" aria-label="The AI says" data-testid="proposal-explanation">
          <h4>The AI says</h4>
          <p className="label">Written by the AI; not checked</p>
          <p className="text">{record.explanation}</p>
        </section>
      )}

      {record.unsupported !== null && (
        <p className="unsupported" role="note" data-testid="proposal-unsupported">
          Not done: {record.unsupported}. The AI cannot do this part with the commands available.
        </p>
      )}

      {record.outcome === "proposal" && (
        <section className="proposal-steps" aria-label="Steps">
          <h4>Steps (written by the AI, checked by the server)</h4>
          <ol data-testid="proposal-steps">
            {record.steps.map((step, i) => {
              const checked = previewSteps[i];
              return (
                <li key={i} data-step-index={i} data-classification={checked?.classification}>
                  {describeStep(step, labels, units, record.steps)}
                  {checked && (
                    <span className="step-class">
                      {" "}
                      ({checked.classification}
                      {checked.is_noop ? "; no change" : ""})
                    </span>
                  )}
                </li>
              );
            })}
          </ol>
        </section>
      )}

      {record.outcome === "proposal" && record.attempts.length > 0 && (
        <div className="repairs" data-testid="proposal-repairs">
          <p>
            The server refused the AI's first {record.attempts.length === 1 ? "attempt" : `${record.attempts.length} attempts`}; this is its corrected answer.
          </p>
          <details>
            <summary>Show</summary>
            {record.attempts.map((attempt, i) => (
              <div key={i}>
                <p>Attempt {i + 1}:</p>
                <DetailList details={attempt.details} labels={labels} units={units} testId="attempt-details" />
              </div>
            ))}
          </details>
        </div>
      )}

      {record.outcome === "no_change" && (
        <p className="no-change" data-testid="proposal-no-change">
          No change: {record.no_change_reason}
        </p>
      )}

      {record.outcome === "invalid" && (
        <div className="invalid" data-testid="proposal-invalid">
          <p>The AI could not produce a valid change after {record.attempts.length} attempts. The server refused its last attempt:</p>
          {last && <DetailList details={last.details} labels={labels} units={units} testId="invalid-details" />}
          {record.explanation !== "" && (
            <section className="ai-text" aria-label="The AI's last answer (not valid)">
              <h4>The AI's last answer (not valid)</h4>
              <p className="label">Written by the AI; not checked</p>
              <p className="text">{record.explanation}</p>
            </section>
          )}
        </div>
      )}

      {isOpen && (
        <section className="proposal-review" aria-label="Review" data-testid="proposal-review">
          {(!state || state.step === "previewing") && !review.failure && <p role="status">Checking the proposal…</p>}
          {preview && <ImpactContent preview={preview} units={units} labels={labels} />}
        </section>
      )}
      {review.failure !== null && (
        <div className="review-failure" data-testid="review-failure">
          <ErrorNotice error={review.failure} />
          {failureDetails.length > 0 && <DetailList details={failureDetails} labels={labels} units={units} testId="review-details" />}
        </div>
      )}
      {review.rejectError !== null && <ErrorNotice error={review.rejectError} />}

      <ul className="warnings" data-testid="proposal-warnings">
        {record.warnings.map((w) => (
          <li key={w.code} data-code={w.code}>
            {w.message}
          </li>
        ))}
      </ul>

      {(thread.earlier.length > 0 || !isLatest) && (
        <div className="thread" data-testid="proposal-thread">
          {thread.earlier.length > 0 && (
            <>
              <p>Earlier in this thread:</p>
              <ol>
                {thread.earlier.map((k) => (
                  <li key={k.proposal_id} data-proposal-id={k.proposal_id}>
                    <a href={link(k.proposal_id)}>{k.request_text}</a>
                  </li>
                ))}
              </ol>
            </>
          )}
          {!isLatest && thread.latest && (
            <p data-testid="thread-latest">
              Later in this thread: <a href={link(thread.latest.proposal_id)}>{thread.latest.request_text}</a>
            </p>
          )}
        </div>
      )}

      <div className="actions">
        {isOpen && preview && !preview.is_noop && !review.failure && (
          <button type="button" onClick={() => void review.approve()} disabled={review.approving || review.rejecting || editorBusy || state?.step !== "review"}>
            {review.approving ? "Approving…" : "Approve"}
          </button>
        )}
        {isOpen && keep && (
          <button type="button" onClick={keep.onKeep} disabled={keep.keeping || keep.blocked !== null || review.approving || review.rejecting}>
            {keep.keeping ? "Keeping…" : "Keep as alternative"}
          </button>
        )}
        {isOpen && (
          <button type="button" onClick={() => void review.reject()} disabled={review.approving || review.rejecting || (keep?.keeping ?? false)}>
            {review.rejecting ? "Rejecting…" : "Reject"}
          </button>
        )}
        {record.status === "applied" && record.revision_id !== null && record.revision_id === headRevisionId && (
          <button type="button" onClick={() => onUndo(record.base_revision_id)} disabled={editorBusy || review.approving}>
            Undo
          </button>
        )}
        {aiAvailable && isLatest && (
          <button type="button" onClick={() => onFollowUp(record)}>
            Follow up
          </button>
        )}
        {aiAvailable && outOfDate && (
          <button type="button" onClick={() => onAskAgain(record)}>
            Ask again
          </button>
        )}
        {record.outcome === "proposal" && !isOpen && (
          <button type="button" onClick={() => void (resultShown ? review.hideResult() : review.showResult())}>
            {resultShown ? "Hide result" : "Show result"}
          </button>
        )}
        <button type="button" onClick={onClose}>
          Close
        </button>
      </div>
    </article>
  );
}
