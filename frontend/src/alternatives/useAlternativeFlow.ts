/**
 * The editors' `Flow` on an alternative (UI-007 §6, §14; D178): `preview` previews the step on the alternative's
 * candidate, and `apply` and the impact dialog's confirm append it, with the version shown and a fresh request key.
 * The editors themselves do not change: they send commands, and this turns a command into a step. Nothing here
 * touches the commit route, so the head never changes.
 */

import { useCallback, useState } from "react";

import { ApiError, withKeyRetry, type Api } from "../api/client";
import type { Alternative, AlternativeStep, Command } from "../api/types";
import type { FlowState } from "../workspace/useCommandFlow";

export const NOOP_TEXT = "That makes no difference to this alternative.";
export const STEP_COUNT_TEXT = "An alternative holds at most 20 changes.";
export const VERSION_CONFLICT_TEXT = "This alternative was changed in another tab. It has been reloaded; make your change again.";
export const NOT_OPEN_TEXT = "This alternative can no longer be changed.";

/** A command's type and arguments as a step (interfaces.md §2's twelve step types). */
export const stepOf = (command: Command): AlternativeStep => ({ type: command.type, args: command.args }) as AlternativeStep;

/**
 * The paths of an append or a step preview name the step (`steps[n].args.…`, `step.args.…`); the editors place details
 * by the command's own paths (`args.…`), so the prefix is mapped back (§6, errors). Other paths are kept as served.
 */
export function mapStepPaths(error: unknown): unknown {
  if (!(error instanceof ApiError) || error.details.length === 0) return error;
  const map = (path: string) => path.replace(/^steps\[\d+\]\.args(?=\.|$)/, "args").replace(/^step\.args(?=\.|$)/, "args");
  const details = error.details.map((d) => ({ ...d, path: map(d.path), ...(d.related_paths ? { related_paths: d.related_paths.map(map) } : {}) }));
  const mapped = new ApiError(error.status, { code: error.code, message: error.message, details, request_id: error.requestId ?? undefined }, error.message, error.retryAfterSeconds);
  return mapped;
}

const has = (error: unknown, code: string) => error instanceof ApiError && (error.code === code || error.details.some((d) => d.code === code));

export interface AlternativeFlowOptions {
  api: Api;
  projectId: string;
  /** The alternative as shown: its ID and the version the editors read. */
  record: Alternative | null;
  /** A step was appended (or the version conflicted, or the alternative closed): re-read the route. */
  onAppended: (record: Alternative, command: Command) => void;
  onReread: () => void;
  onUnauthorized: () => void;
}

export function useAlternativeFlow({ api, projectId, record, onAppended, onReread, onUnauthorized }: AlternativeFlowOptions) {
  const [state, setState] = useState<FlowState>({ step: "idle" });

  const fail = useCallback(
    (command: Command, error: unknown) => {
      if (error instanceof ApiError && error.status === 401) onUnauthorized();
      let notice: string | undefined;
      if (has(error, "ALTERNATIVE_VERSION_CONFLICT")) notice = VERSION_CONFLICT_TEXT;
      else if (has(error, "ALTERNATIVE_STEP_NOOP")) notice = NOOP_TEXT;
      else if (has(error, "PROPOSAL_STEP_COUNT")) notice = STEP_COUNT_TEXT;
      else if (has(error, "ALTERNATIVE_NOT_OPEN")) notice = NOT_OPEN_TEXT;
      if (has(error, "ALTERNATIVE_VERSION_CONFLICT") || has(error, "ALTERNATIVE_NOT_OPEN")) onReread();
      setState({ step: "error", command, error: mapStepPaths(error), notice });
    },
    [onReread, onUnauthorized],
  );

  const append = useCallback(
    async (command: Command): Promise<Alternative> => {
      if (!record) throw new Error("No alternative");
      const body = { request_key: crypto.randomUUID(), version: record.latest_version, step: stepOf(command) };
      return withKeyRetry(() => api.appendAlternativeStep(projectId, record.alternative_id, body));
    },
    [api, projectId, record],
  );

  const preview = useCallback(
    async (command: Command) => {
      if (!record) return;
      setState({ step: "previewing", command });
      try {
        const result = await api.previewAlternativeStep(projectId, record.alternative_id, { version: record.latest_version, step: stepOf(command) });
        setState({ step: "review", command, preview: result });
      } catch (error) {
        fail(command, error);
      }
    },
    [api, projectId, record, fail],
  );

  const confirm = useCallback(async () => {
    if (state.step !== "review" || state.preview.is_noop) return;
    const { command, preview: current } = state;
    setState({ step: "committing", command, preview: current });
    try {
      const next = await append(command);
      setState({ step: "idle" });
      onAppended(next, command);
    } catch (error) {
      fail(command, error);
    }
  }, [state, append, onAppended, fail]);

  /** A routine command, appended at once with no preview (§6; UI-002 §5). Resolves with the new version, or null. */
  const apply = useCallback(
    async (command: Command): Promise<Alternative | null> => {
      setState({ step: "applying", command });
      try {
        const next = await append(command);
        setState({ step: "idle" });
        onAppended(next, command);
        return next;
      } catch (error) {
        fail(command, error);
        return null;
      }
    },
    [append, onAppended, fail],
  );

  const cancel = useCallback(() => setState((s) => (s.step === "error" ? { step: "idle", failed: { command: s.command, error: s.error } } : { step: "idle" })), []);

  return { state, preview, confirm, apply, cancel };
}
