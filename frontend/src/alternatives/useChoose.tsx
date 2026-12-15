/**
 * Choosing an alternative (UI-007 §8; D138): `ApplyAlternative {alternative_id, version}` previewed on the head through
 * the editors' command flow (the same `command_id` for preview and commit, retries, expired tokens refreshed and
 * confirmed again, conflicts re-read; UI-001 §5, D047). The dialog is the editors' impact dialog with the numbered
 * changes, each with its class, and the warnings as served; its button reads Choose.
 */

import { useCallback, useMemo, useState } from "react";

import { ApiError, type Api } from "../api/client";
import type { Alternative, ApplyAlternative, CommitResponse, Snapshot } from "../api/types";
import { describeStep, stepLabels } from "../proposals/steps";
import type { UnitSystem } from "../units/length";
import { newCommandId } from "../workspace/commands";
import { ImpactDialog } from "../workspace/ImpactDialog";
import { useCommandFlow, type FlowMessages } from "../workspace/useCommandFlow";

export const OUT_OF_DATE_CHOICE = "The design changed since this alternative was made. It is now out of date; recreate it to choose it.";
export const CHOOSE_NOOP = "No changes: this alternative matches the current design.";
export const CHOOSE_AGAIN = "This alternative was changed since it was shown. It has been reloaded; choose it again.";
export const NOTHING_TO_CHOOSE = "This alternative has no changes to choose.";
export const NOT_OPEN_CHOICE = "This alternative can no longer be chosen.";

const CHOOSE_MESSAGES: FlowMessages = {
  previewConflict: OUT_OF_DATE_CHOICE,
  commitConflict: OUT_OF_DATE_CHOICE,
  applyConflict: OUT_OF_DATE_CHOICE,
  expired: "The preview expired, so it was refreshed. Review the impact and choose again.",
};

export function applyAlternativeCommand(projectId: string, record: Alternative): ApplyAlternative {
  return {
    command_id: newCommandId(),
    project_id: projectId,
    base_revision_id: record.base_revision_id,
    type: "ApplyAlternative",
    args: { alternative_id: record.alternative_id, version: record.latest_version },
  };
}

const has = (error: unknown, code: string) => error instanceof ApiError && (error.code === code || error.details.some((d) => d.code === code));

export interface ChooseOptions {
  api: Api;
  projectId: string;
  /** The revision was committed: `label` names the alternative for the notice. */
  onChosen: (result: CommitResponse, record: Alternative) => void;
  /** A refusal, or a no-op closed: the page re-reads what it shows (D179). */
  onReread: () => void;
  onUnauthorized: () => void;
}

export function useChoose({ api, projectId, onChosen, onReread, onUnauthorized }: ChooseOptions) {
  const [record, setRecord] = useState<Alternative | null>(null);
  const [loadError, setLoadError] = useState<unknown>(null);
  const flow = useCommandFlow({
    api,
    projectId,
    onCommitted: (result) => {
      if (record) onChosen(result, record);
    },
    onConflict: onReread,
    onUnauthorized,
    messages: CHOOSE_MESSAGES,
  });

  /** Read the alternative as it now is (its latest version and stored steps), then preview choosing it. */
  const choose = useCallback(
    async (alternativeId: string) => {
      setLoadError(null);
      try {
        const latest = await api.getAlternative(projectId, alternativeId);
        setRecord(latest);
        await flow.preview(applyAlternativeCommand(projectId, latest));
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) onUnauthorized();
        setLoadError(error);
      }
    },
    [api, projectId, flow.preview, onUnauthorized], // eslint-disable-line react-hooks/exhaustive-deps
  );

  const state = flow.state;
  const failed = state.step === "error" ? state.error : null;
  let errorNotice: string | null = null;
  if (failed) {
    if (has(failed, "ALTERNATIVE_VERSION_CONFLICT")) errorNotice = CHOOSE_AGAIN;
    else if (has(failed, "PROPOSAL_STEP_COUNT")) errorNotice = NOTHING_TO_CHOOSE;
    else if (has(failed, "ALTERNATIVE_NOT_OPEN")) errorNotice = NOT_OPEN_CHOICE;
  }

  /** Close the dialog: a refusal or a no-op re-reads the page's figures (§7.6). */
  const close = useCallback(() => {
    const reread = state.step === "error" || (state.step === "review" && state.preview.is_noop);
    flow.cancel();
    if (reread) onReread();
  }, [state, flow, onReread]);

  return { state, record, loadError, choose, confirm: flow.confirm, close, errorNotice, busy: state.step !== "idle" };
}

export type Choice = ReturnType<typeof useChoose>;

/** The choose dialog (§8): the impact, the numbered changes with their classes, and Choose. */
export function ChooseDialog({ choice, units, snapshot }: { choice: Choice; units: UnitSystem; snapshot: Snapshot | null }) {
  const labels = useMemo(() => stepLabels(snapshot, units), [snapshot, units]);
  const { state, record } = choice;
  const preview = state.step === "review" || state.step === "committing" ? state.preview : null;
  const extra =
    record && preview && !preview.is_noop ? (
      <section aria-label="Changes" data-testid="choose-changes">
        <h3>Changes in '{record.label}'</h3>
        <ol>
          {record.steps.map((step, i) => {
            const checked = preview.steps?.[i];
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
    ) : null;
  return (
    <ImpactDialog
      state={state}
      units={units}
      snapshot={snapshot}
      onConfirm={() => void choice.confirm()}
      onCancel={choice.close}
      confirmLabel="Choose"
      note={record ? `Choosing '${record.label}' makes its changes one new revision of the current design.` : undefined}
      extra={extra}
      noopText={CHOOSE_NOOP}
      errorNotice={choice.errorNotice}
    />
  );
}
