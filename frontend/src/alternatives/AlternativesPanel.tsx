/**
 * The Alternatives panel (UI-007 §5; D177, D180), in the side column after the Carbon summary: the open alternatives
 * oldest first, Earlier alternatives (closed), New alternative, the ready-made buttons, Compare, Your targets, and
 * What's missing. On the head only. Labels are rendered as text nodes, never as markup (§11, §20).
 */

import { useMemo, useState, type FormEvent } from "react";

import { ApiError } from "../api/client";
import type { Alternative, AlternativeSummary, ErrorDetail, ReadyMadeOffer, Snapshot } from "../api/types";
import { ErrorNotice } from "../app/ErrorNotice";
import { href, navigate } from "../app/routing";
import { describeStep, stepLabels, type StepLabels } from "../proposals/steps";
import type { UnitSystem } from "../units/length";
import { describeDetail } from "../workspace/commands";
import { snapshotLabels } from "../workspace/wallLabels";
import { hasDetail, type Alternatives } from "./useAlternatives";
import { changesText, EMPTY_TEXT, LABEL_LIMIT, LIMIT_TEXT, NO_OFFERS_TEXT, offerDescription, originText, OUT_OF_DATE_TEXT, statusWords } from "./words";

export interface AlternativesPanelProps {
  projectId: string;
  alternatives: Alternatives;
  /** The head's snapshot: the ready-made descriptions' names and a refused recreate's step in words. */
  headSnapshot: Snapshot | null;
  units: UnitSystem;
  sequenceOf: (revisionId: string) => number | undefined;
  /** An editor command, an approval, or a choice is in flight (one command at a time, UI-002 §4). */
  busy: boolean;
  onOpenTargets: (() => void) | null;
}

/**
 * A refused recreate in words (§5.5; D171): "Change n no longer applies to the current design: <the step> — <the
 * detail>. Nothing was saved.", or null when the error is not a step's refusal.
 */
export function recreateRefusal(error: unknown, original: Alternative | null, labels: StepLabels, units: UnitSystem): string | null {
  const found = error instanceof ApiError && error.status === 422 ? refusalStep(error.details) : null;
  if (!found) return null;
  const stored = original?.steps[found.index];
  const step = stored && original ? describeStep(stored, labels, units, original.steps) : `change ${found.index + 1}`;
  return `Change ${found.index + 1} no longer applies to the current design: ${step} — ${describeDetail(found.detail)}. Nothing was saved.`;
}

/** The step and the detail a refused recreate names (§5.5), from the refusal's `steps[k]` path. */
function refusalStep(details: readonly ErrorDetail[]): { index: number; detail: ErrorDetail } | null {
  for (const detail of details) {
    for (const path of [detail.path, ...(detail.related_paths ?? [])]) {
      const match = /^steps\[(\d+)\]/.exec(path);
      if (match) return { index: Number(match[1]), detail };
    }
  }
  return null;
}

export function AlternativesPanel({ projectId, alternatives, headSnapshot, units, sequenceOf, busy, onOpenTargets }: AlternativesPanelProps) {
  const { list, offers, atLimit, labelOf } = alternatives;
  const [naming, setNaming] = useState<string | null>(null);
  const [working, setWorking] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [confirmDiscard, setConfirmDiscard] = useState<AlternativeSummary | null>(null);
  const [shownChanges, setShownChanges] = useState<string | null>(null);
  const labels = useMemo(() => stepLabels(headSnapshot, units), [headSnapshot, units]);
  const definitionName = useMemo(() => snapshotLabels(headSnapshot, units).definition, [headSnapshot, units]);

  const open = (list ?? []).filter((a) => a.status === "open").reverse(); // the list is newest first; open ones oldest first (§5.1)
  const earlier = (list ?? []).filter((a) => a.status !== "open");
  const limited = atLimit || hasDetail(error, "ALTERNATIVE_LIMIT");
  const disabled = busy || working;
  const openRoute = (alternativeId: string) => navigate({ name: "alternative", projectId, alternativeId });

  async function run(action: () => Promise<void>) {
    setWorking(true);
    setError(null);
    setNotice(null);
    try {
      await action();
    } catch (e) {
      setError(e);
    } finally {
      setWorking(false);
    }
  }

  function startNaming() {
    setError(null);
    setNotice(null);
    setNaming(`Alternative ${(list?.length ?? 0) + 1}`);
  }

  function submitName(event: FormEvent) {
    event.preventDefault();
    const label = (naming ?? "").trim();
    if (label.length < 1 || [...label].length > LABEL_LIMIT) return;
    void run(async () => {
      const record = await alternatives.create({ label, origin: { kind: "user" } });
      setNaming(null);
      openRoute(record.alternative_id);
    });
  }

  const makeReadyMade = (offer: ReadyMadeOffer) =>
    run(async () => {
      await alternatives.create({ label: offer.label, origin: { kind: "ready_made", ready_made: offer.kind } });
    });

  const discard = (entry: AlternativeSummary) =>
    run(async () => {
      setConfirmDiscard(null);
      await alternatives.discard(entry.alternative_id);
    });

  const recreate = (entry: AlternativeSummary) =>
    run(async () => {
      try {
        await alternatives.recreate(entry.alternative_id);
      } catch (e) {
        // D171: one step refused, nothing saved; the step in words from the original's stored steps (§5.5).
        if (!(e instanceof ApiError && e.status === 422)) throw e;
        const original = await alternatives.getRecord(entry.alternative_id).catch(() => null);
        const text = recreateRefusal(e, original, labels, units);
        if (!text) throw e;
        setNotice(text);
      }
    });

  const nameLength = [...(naming ?? "").trim()].length;
  const nameProblem = naming === null ? null : nameLength < 1 ? "Enter a name." : nameLength > LABEL_LIMIT ? `At most ${LABEL_LIMIT} characters.` : null;

  return (
    <section className="alternatives-panel" aria-labelledby="alternatives-heading" data-testid="alternatives-panel">
      <h2 id="alternatives-heading">Alternatives</h2>
      <ErrorNotice error={alternatives.listError} />
      {list !== null && list.length === 0 && <p data-testid="alternatives-empty">{EMPTY_TEXT}</p>}
      {open.length > 0 && (
        <ol className="alternative-list" data-testid="alternatives-open">
          {open.map((a) => (
            <Entry key={a.alternative_id} entry={a} projectId={projectId} labelOf={labelOf} sequenceOf={sequenceOf}>
              <a href={href({ name: "alternative", projectId, alternativeId: a.alternative_id })}>Edit</a>{" "}
              <button type="button" disabled={disabled} onClick={() => setConfirmDiscard(a)}>
                Discard
              </button>
            </Entry>
          ))}
        </ol>
      )}
      {confirmDiscard && (
        <div className="notice" role="alertdialog" aria-labelledby="discard-question" data-testid="discard-confirm">
          <p id="discard-question">Discard '{confirmDiscard.label}'? It will be kept in Earlier alternatives but cannot be edited, compared, or chosen.</p>
          <div className="actions">
            <button type="button" disabled={disabled} onClick={() => void discard(confirmDiscard)}>
              Discard
            </button>
            <button type="button" onClick={() => setConfirmDiscard(null)}>
              Cancel
            </button>
          </div>
        </div>
      )}
      {notice && (
        <p className="notice" role="status" data-testid="alternatives-notice">
          {notice}
        </p>
      )}
      {limited && (
        <p className="notice" data-testid="alternatives-limit">
          {LIMIT_TEXT}
        </p>
      )}
      {error !== null && !hasDetail(error, "ALTERNATIVE_LIMIT") && <ErrorNotice error={error} />}

      {naming === null ? (
        <div className="actions">
          <button type="button" disabled={disabled || limited || list === null} onClick={startNaming}>
            New alternative
          </button>
          <a href={href({ name: "compare", projectId })} className="button-link" data-testid="compare-link">
            Compare
          </a>
          {onOpenTargets && (
            <button type="button" onClick={onOpenTargets}>
              Your targets
            </button>
          )}
        </div>
      ) : (
        <form onSubmit={submitName} aria-label="New alternative" data-testid="new-alternative">
          <div className="field">
            <label htmlFor="alternative-name">Name</label>
            <input
              id="alternative-name"
              value={naming}
              maxLength={LABEL_LIMIT * 2}
              aria-invalid={nameProblem !== null}
              aria-describedby={nameProblem ? "alternative-name-error" : undefined}
              onChange={(e) => setNaming(e.target.value)}
            />
            {nameProblem && (
              <p className="field-error" id="alternative-name-error" role="alert">
                {nameProblem}
              </p>
            )}
          </div>
          <div className="actions">
            <button type="submit" disabled={disabled || limited || nameProblem !== null}>
              {working ? "Making…" : "Make it"}
            </button>
            <button type="button" onClick={() => setNaming(null)}>
              Cancel
            </button>
          </div>
        </form>
      )}

      <h3>Ready-made alternatives</h3>
      <ErrorNotice error={alternatives.offersError} />
      {offers && offers.offers.length === 0 && <p data-testid="no-offers">{NO_OFFERS_TEXT}</p>}
      {offers && offers.offers.length > 0 && (
        <ul className="ready-made" data-testid="ready-made-list">
          {offers.offers.map((offer) => (
            <li key={offer.kind}>
              <button type="button" data-testid="ready-made" data-kind={offer.kind} disabled={disabled || limited} onClick={() => void makeReadyMade(offer)}>
                {offer.label}
              </button>
              <p className="hint" data-testid="ready-made-description">
                {offerDescription(offer, definitionName)}
              </p>
              {offer.kind !== "other_wall_assembly" && (
                <>
                  <button type="button" className="link" aria-expanded={shownChanges === offer.kind} onClick={() => setShownChanges((k) => (k === offer.kind ? null : offer.kind))}>
                    Show the changes
                  </button>
                  {shownChanges === offer.kind && (
                    <ol className="ready-made-steps" data-testid="ready-made-steps">
                      {offer.steps.map((step, i) => (
                        <li key={i}>{describeStep(step, labels, units, offer.steps)}</li>
                      ))}
                    </ol>
                  )}
                </>
              )}
            </li>
          ))}
        </ul>
      )}

      {earlier.length > 0 && (
        <details className="earlier-alternatives" data-testid="alternatives-earlier">
          <summary>Earlier alternatives</summary>
          <ol className="alternative-list">
            {earlier.map((a) => (
              <Entry key={a.alternative_id} entry={a} projectId={projectId} labelOf={labelOf} sequenceOf={sequenceOf}>
                {a.status === "out_of_date" && (
                  <>
                    <button type="button" disabled={disabled || limited} onClick={() => void recreate(a)}>
                      Recreate on the current design
                    </button>{" "}
                    <button type="button" disabled={disabled} onClick={() => setConfirmDiscard(a)}>
                      Discard
                    </button>
                  </>
                )}
              </Entry>
            ))}
          </ol>
          {alternatives.nextBefore && (
            <button type="button" className="link" onClick={() => void alternatives.showEarlier()}>
              Show earlier
            </button>
          )}
        </details>
      )}
      {alternatives.nextBefore && earlier.length === 0 && (
        <button type="button" className="link" onClick={() => void alternatives.showEarlier()}>
          Show earlier
        </button>
      )}
      <p className="panel-footer">
        <a href={href({ name: "readiness", projectId, revisionId: null })} target="_blank" rel="opener">
          What's missing
        </a>
      </p>
    </section>
  );
}

function Entry({
  entry,
  projectId,
  labelOf,
  sequenceOf,
  children,
}: {
  entry: AlternativeSummary;
  projectId: string;
  labelOf: (id: string) => string | undefined;
  sequenceOf: (revisionId: string) => number | undefined;
  children?: React.ReactNode;
}) {
  const sequence = entry.revision_id ? sequenceOf(entry.revision_id) : undefined;
  return (
    <li data-alternative-id={entry.alternative_id} data-status={entry.status} data-origin={entry.origin.kind} id={`alternative-${entry.alternative_id}`}>
      <span className="alternative-label">{entry.label}</span>{" "}
      <span className="hint">
        {entry.origin.kind === "proposal" && entry.origin.proposal_id ? (
          <a href={href({ name: "workspace", projectId, revisionId: null, proposalId: entry.origin.proposal_id })}>{originText(entry.origin, labelOf)}</a>
        ) : (
          originText(entry.origin, labelOf)
        )}
        {entry.status === "open" && <> · {changesText(entry.step_count)}</>}
      </span>
      {entry.status !== "open" && (
        <p className="entry-status" data-testid="alternative-status">
          {entry.status === "chosen" && entry.revision_id ? (
            <a href={href({ name: "workspace", projectId, revisionId: entry.revision_id })}>{statusWords("chosen", sequence)}</a>
          ) : entry.status === "out_of_date" ? (
            OUT_OF_DATE_TEXT
          ) : (
            statusWords(entry.status, sequence)
          )}
        </p>
      )}
      {children && <div className="actions">{children}</div>}
    </li>
  );
}
