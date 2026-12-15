/**
 * Preview → impact dialog → confirm, for consequential commands (dependencies.md §5; UI-001 §5).
 *
 * - The same command (same `command_id`) is previewed and committed; in-transit failures retry it.
 * - An expired or invalid preview is never confirmed silently: the command is previewed again and the
 *   user confirms again.
 * - A revision conflict reloads the head and asks for a fresh preview.
 * - Routine commands may be applied directly, without a preview (UI-002 §5).
 */

import { useCallback, useState } from "react";

import { ApiError, commitWithRetry, type Api } from "../api/client";
import type { AlternativeStepPreview, Command, CommitResponse, PreviewResponse } from "../api/types";

/** A command's preview, or an alternative step's (UI-007 §6: no token, since nothing it previews changes the head). */
export type AnyPreview = PreviewResponse | AlternativeStepPreview;

export type FlowState =
  | { step: "idle"; failed?: { command: Command; error: unknown } } // a closed error stays on its fields
  | { step: "previewing"; command: Command }
  | { step: "review"; command: Command; preview: AnyPreview; notice?: string }
  | { step: "committing"; command: Command; preview: AnyPreview }
  | { step: "applying"; command: Command }
  | { step: "error"; command: Command; error: ApiError | unknown; notice?: string };

/** The notices the flow shows; the proposal review words them for a proposal (UI-005 §7.4). */
export interface FlowMessages {
  previewConflict: string;
  commitConflict: string;
  applyConflict: string;
  expired: string;
}

const EDITOR_MESSAGES: FlowMessages = {
  previewConflict: "The project changed since you started. It has been reloaded; preview your change again.",
  commitConflict: "Someone else changed the project first. It has been reloaded; preview your change again.",
  applyConflict: "Someone else changed the project first. It has been reloaded; apply your change again.",
  expired: "The preview expired or no longer matched, so it was refreshed. Review the impact and confirm again.",
};

export interface CommandFlowOptions {
  api: Api;
  projectId: string;
  onCommitted: (result: CommitResponse, command: Command) => void;
  onConflict: () => void;
  onUnauthorized: () => void;
  messages?: FlowMessages;
}

export function useCommandFlow({ api, projectId, onCommitted, onConflict, onUnauthorized, messages = EDITOR_MESSAGES }: CommandFlowOptions) {
  const [state, setState] = useState<FlowState>({ step: "idle" });

  const fail = useCallback(
    (command: Command, error: unknown, notice?: string) => {
      if (error instanceof ApiError && error.status === 401) onUnauthorized();
      setState({ step: "error", command, error, notice });
    },
    [onUnauthorized],
  );

  const preview = useCallback(
    async (command: Command, notice?: string) => {
      setState({ step: "previewing", command });
      try {
        const result = await api.preview(projectId, command);
        setState({ step: "review", command, preview: result, notice });
      } catch (error) {
        if (error instanceof ApiError && error.code === "REVISION_CONFLICT") {
          onConflict();
          fail(command, error, messages.previewConflict);
        } else {
          fail(command, error);
        }
      }
    },
    [api, projectId, fail, onConflict, messages],
  );

  const confirm = useCallback(async () => {
    if (state.step !== "review" || state.preview.is_noop) return;
    const { command, preview: current } = state;
    setState({ step: "committing", command, preview: current });
    try {
      const { body } = await commitWithRetry(api, projectId, command, "preview_token" in current ? current.preview_token : null);
      setState({ step: "idle" });
      onCommitted(body, command);
    } catch (error) {
      if (error instanceof ApiError && (error.code === "PREVIEW_EXPIRED" || error.code === "PREVIEW_INVALID")) {
        await preview(command, messages.expired);
      } else if (error instanceof ApiError && error.code === "REVISION_CONFLICT") {
        onConflict();
        fail(command, error, messages.commitConflict);
      } else {
        fail(command, error);
      }
    }
  }, [state, api, projectId, onCommitted, onConflict, preview, fail, messages]);

  /**
   * Commit a routine command without a preview (dependencies.md §4.1; UI-002 §5). The commit still
   * validates fully. Resolves with the result, or null when it failed (the state then holds the error).
   */
  const apply = useCallback(
    async (command: Command): Promise<CommitResponse | null> => {
      setState({ step: "applying", command });
      try {
        const { body } = await commitWithRetry(api, projectId, command, null);
        setState({ step: "idle" });
        onCommitted(body, command);
        return body;
      } catch (error) {
        if (error instanceof ApiError && error.code === "REVISION_CONFLICT") {
          onConflict();
          fail(command, error, messages.applyConflict);
        } else {
          fail(command, error);
        }
        return null;
      }
    },
    [api, projectId, onCommitted, onConflict, fail, messages],
  );

  const cancel = useCallback(() => setState((s) => (s.step === "error" ? { step: "idle", failed: { command: s.command, error: s.error } } : { step: "idle" })), []);

  return { state, preview, confirm, apply, cancel };
}
