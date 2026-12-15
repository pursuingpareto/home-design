/**
 * Alternatives in words (UI-007 §5, §7, §9, §11): origins, statuses, D141's four target words, "lowest", the limit,
 * and the ready-made descriptions. One module, as `estimates/words.ts` is. Labels that come from the owner or the
 * server are never put through here: they are rendered as text nodes as they are. Nothing here claims an effect: no
 * saving, reduction, "best", or "balanced" (D139, D140).
 */

import type { AlternativeOrigin, AlternativeStatus, Lowest, ReadyMadeOffer, TargetStanding } from "../api/types";

/** D169: at most three open alternatives. */
export const OPEN_LIMIT = 3;
/** An alternative holds at most 20 changes (`PROPOSAL_STEP_COUNT`). */
export const STEP_LIMIT = 20;
/** A label is 1–80 characters after trimming (alternatives.md §1). */
export const LABEL_LIMIT = 80;

export const LIMIT_TEXT = "You have 3 open alternatives. Discard one to make another.";
export const EMPTY_TEXT = "No alternatives yet. An alternative is a version of the design you can compare with the current one before you choose it.";
export const NO_OFFERS_TEXT = "No ready-made alternatives change this design.";
export const OUT_OF_DATE_TEXT = "Out of date: the design changed after this alternative was made.";
export const TARGETS_SAVED_TEXT = "Saved. Targets are compared, never enforced.";

/** "Made by you", "Ready-made", "From an AI proposal", "Recreated from '<label>'" (§5.1). */
export function originText(origin: Pick<AlternativeOrigin, "kind" | "recreated_from">, labelOf: (alternativeId: string) => string | undefined): string {
  switch (origin.kind) {
    case "user":
      return "Made by you";
    case "ready_made":
      return "Ready-made";
    case "proposal":
      return "From an AI proposal";
    case "recreated": {
      const label = origin.recreated_from ? labelOf(origin.recreated_from) : undefined;
      return label !== undefined ? `Recreated from '${label}'` : "Recreated";
    }
  }
}

/** The status in one word or line (§5.1); "chosen" adds its revision where the history knows it. */
export function statusWords(status: AlternativeStatus, sequence?: number): string {
  switch (status) {
    case "open":
      return "Open";
    case "out_of_date":
      return OUT_OF_DATE_TEXT;
    case "chosen":
      return sequence === undefined ? "Chosen" : `Chosen as revision ${sequence}`;
    case "discarded":
      return "Discarded";
  }
}

export const changesText = (n: number): string => (n === 1 ? "1 change" : `${n} changes`);

/** D141's four words, by the server's status (alternatives.md §8). */
export const STANDING_TEXT: Record<TargetStanding["status"], string> = {
  within: "Within target",
  over: "Over target",
  straddles: "Range straddles target",
  missing: "Missing information",
};

/** The "lowest" line for cost or carbon (§7.2), or null when the server gives none. Never worked out here. */
export function lowestText(what: "cost" | "carbon", lowest: Lowest | null, columnName: (column: number) => string): string | null {
  if (!lowest) return null;
  const head = what === "cost" ? "Lowest cost" : "Lowest embodied carbon";
  switch (lowest.result) {
    case "lowest": {
      const name = lowest.column !== null ? columnName(lowest.column) : "?";
      return lowest.over_capacity ? `${head}: ${name}, which has members over capacity.` : `${head}: ${name}.`;
    }
    case "ranges_overlap":
      return `${head}: cannot say; the ranges overlap.`;
    case "missing_information":
      return `${head}: cannot say; some figures are missing information.`;
  }
}

/**
 * The one line under a ready-made button (§5.3; D180): what it changes, never its effect. `definitionName` reads an
 * assembly definition's name from the head's snapshot.
 */
export function offerDescription(offer: ReadyMadeOffer, definitionName: (id: string) => string | undefined): string {
  const n = offer.steps.length;
  switch (offer.kind) {
    case "other_wall_assembly": {
      const step = offer.steps[0];
      const id = step?.type === "SetWallAssembly" && typeof step.args.assembly_definition_id === "string" ? step.args.assembly_definition_id : null;
      const name = id ? definitionName(id) : undefined;
      return `Every wall uses ${name ? name.toLowerCase() : "the other wall assembly"} (${changesText(n)}).`;
    }
    case "engineered_connections":
    case "traditional_connections": {
      const family = offer.kind === "engineered_connections" ? "engineered" : "traditional";
      return `Every joint type that is not ${family} becomes its ${family} choice (${changesText(n)}).`;
    }
  }
}

/** The banner on an alternative's route (§6). */
export function editingText(label: string, steps: number): string {
  return `Editing alternative '${label}' (${steps} of ${STEP_LIMIT} changes). The current design does not change until you choose this alternative.`;
}
