/**
 * Proposals in words (UI-005 §6.2–§6.4): the status line, each stored step, and the server's details with
 * their step numbers. Pure functions over the record and the base revision's snapshot; display only
 * (nothing is added or rounded beyond display formatting, and nothing is checked here: D028).
 */

import type { ErrorDetail, ProposalRecord, ProposalStep, ProposalSummary, Snapshot } from "../api/types";
import { familyLabel, junctionLabel, openingKindLabel, roleLabel, typeLabel } from "../display/labels";
import { formatLength, formatPitch, type UnitSystem } from "../units/length";
import { namedText } from "../workspace/DetailLine";
import { entitiesOf, offsetOrigin } from "../workspace/editors/model";
import { snapshotLabels, type SnapshotLabels } from "../workspace/wallLabels";

/** D105: a request is at most 2,000 characters, counted as the server counts them (code points). Written once here. */
export const REQUEST_TEXT_LIMIT = 2000;
/** The counter appears from this many code points on (UI-005 §5.1). */
export const REQUEST_COUNTER_FROM = 1800;

/** Characters as the server counts them: Unicode code points, not UTF-16 units. */
export const codePoints = (text: string): number => [...text].length;

// --- status (§6.2) ------------------------------------------------------------------------------------

type Status = Pick<ProposalSummary, "outcome" | "status" | "superseded_reason" | "revision_id">;

/** The status line's words; the list uses the same words. `sequenceOf` reads the history. */
export function statusText(record: Status, sequenceOf: (revisionId: string) => number | undefined): string {
  if (record.outcome === "no_change") return "No change";
  if (record.outcome === "invalid") return "Could not make a valid change";
  switch (record.status) {
    case "open":
      return "Open: waiting for your decision";
    case "applied": {
      const sequence = record.revision_id ? sequenceOf(record.revision_id) : undefined;
      return sequence === undefined ? "Applied" : `Applied as revision ${sequence}`;
    }
    case "rejected":
      return "Rejected";
    case "kept":
      return "Kept"; // UI-007 §5.4: the `kept` event closes the proposal (D093)
    case "superseded":
      return record.superseded_reason === "follow_up" ? "Replaced by a follow-up" : "Out of date: the project changed after this proposal was made";
    default:
      return "";
  }
}

/** "applied", "rejected", or "replaced", for "This proposal was already …" (§7.4). */
export function closedWord(status: ProposalRecord["status"]): string {
  return status === "applied" ? "applied" : status === "rejected" ? "rejected" : "replaced";
}

// --- labels from the base revision's snapshot (§6.4) ---------------------------------------------------

export interface StepLabels extends SnapshotLabels {
  section: (id: string) => string | undefined;
  /** "west" for a wall along X, "south" for one along Y (UI-004 §8.2's offset origin). */
  wallOrigin: (id: string) => "west" | "south" | undefined;
  openingWall: (id: string) => string | undefined;
  /** "Footprint", "Timber grid": an entity's kind in words, for paths into records without a label. */
  kind: (id: string) => string | undefined;
}

const kindWords = (kind: string) => kind.replace(/([a-z])([A-Z])/g, "$1 $2").replace(/^(\S+) (.*)$/, (_, a: string, b: string) => `${a} ${b.toLowerCase()}`);

export function stepLabels(snapshot: Snapshot | null, units: UnitSystem): StepLabels {
  const base = snapshotLabels(snapshot, units);
  if (!snapshot) return { ...base, section: () => undefined, wallOrigin: () => undefined, openingWall: () => undefined, kind: () => undefined };
  const sections = new Map(entitiesOf(snapshot, "Section").map((s) => [s.id, s.nominal_label]));
  const wallKeys = new Map(entitiesOf(snapshot, "Wall").map((w) => [w.id, w.generation_key]));
  const openingWalls = new Map(entitiesOf(snapshot, "Opening").map((o) => [o.id, o.wall_id]));
  const kinds = new Map(snapshot.entities.map((e) => [e.id, kindWords(e.kind)]));
  return {
    ...base,
    section: (id) => sections.get(id),
    wallOrigin: (id) => {
      const key = wallKeys.get(id);
      return key ? offsetOrigin(key) : undefined;
    },
    openingWall: (id) => openingWalls.get(id),
    kind: (id) => kinds.get(id),
  };
}

// --- steps (§6.4) --------------------------------------------------------------------------------------

type Reference = { created_by_step: number };
const isReference = (value: unknown): value is Reference =>
  typeof value === "object" && value !== null && typeof (value as Reference).created_by_step === "number";

/** "the section added in step 2", by the referenced step's type (D101). */
function referenceText(ref: Reference, steps: readonly { type: string }[]): string {
  const type = steps[ref.created_by_step]?.type;
  const what = type === "AddSection" ? "section" : type === "AddOpening" ? "opening" : "record";
  return `the ${what} added in step ${ref.created_by_step + 1}`;
}

const lower = (text: string) => `${text.charAt(0).toLowerCase()}${text.slice(1)}`;
const onOff = (on: boolean) => (on ? "on" : "off");
const percent = (fraction: number) => `${Number((fraction * 100).toFixed(1))}%`;

/** An ID the base snapshot does not know: never guessed (§6.4). */
class Unresolved extends Error {}

/**
 * One line for a stored step: values in the units switch's system, records by their labels in the
 * proposal's base revision, a step reference as "the … added in step {j+1}". A type this browser does
 * not know, or an ID the base does not have, shows the type and its arguments as JSON.
 */
export function describeStep(step: ProposalStep | { type: string; args: unknown }, labels: StepLabels, units: UnitSystem, steps: readonly { type: string; args?: unknown }[]): string {
  const len = (m: number) => formatLength(m, units);
  const name = <T>(value: string | Reference, label: (id: string) => T | undefined): T | string => {
    if (isReference(value)) return referenceText(value, steps);
    const found = label(value);
    if (found === undefined) throw new Unresolved();
    return found;
  };
  // The wall an opening (or a referenced new opening) sits on, for the offset's origin.
  const originOfOpening = (value: string | Reference): string => {
    if (isReference(value)) {
      const added = steps[value.created_by_step];
      const wall = added?.type === "AddOpening" ? (added.args as { wall_id?: unknown } | undefined)?.wall_id : undefined;
      return (typeof wall === "string" && labels.wallOrigin(wall)) || "west";
    }
    const wall = labels.openingWall(value);
    return (wall && labels.wallOrigin(wall)) || "west";
  };
  try {
    const s = step as ProposalStep;
    switch (s.type) {
      case "SetFootprintDimensions":
        return `Set the footprint to ${len(s.args.width_m)} × ${len(s.args.depth_m)}`;
      case "SetStoryHeights": {
        const parts = s.args.story_heights_m.map((h, i) => `${len(h)} (Level ${i})`);
        const joined = parts.length > 1 ? `${parts.slice(0, -1).join(", ")} and ${parts[parts.length - 1]}` : (parts[0] ?? "");
        return `Set the story heights to ${joined}`;
      }
      case "SetGableRoofParameters":
        return `Set the roof pitch to ${formatPitch(s.args.pitch_rad)} and the eave overhang to ${len(s.args.eave_overhang_m)}`;
      case "SetFrameParameters": {
        const a = s.args;
        return (
          `Set the frame: joists at ${len(a.joist_spacing_m)}, ${a.purlins_per_slope} purlins per slope, knee brace legs ${len(a.knee_brace_leg_m)}, ` +
          `knee braces at Level 1 ${onOff(a.knee_braces_level_1)}, at the eaves ${onOff(a.knee_braces_eave)}`
        );
      }
      case "SetMemberSection":
        return `Use ${name(s.args.section_id, labels.section)} for every ${lower(roleLabel(s.args.role))}`;
      case "SetTimberGrid": {
        const lines = (list: { fraction: number }[]) => list.map((l) => percent(l.fraction)).join(", ");
        return `Set the grid lines: across the width at ${lines(s.args.x_lines)}; across the depth at ${lines(s.args.y_lines)}`;
      }
      case "SetConnectionType":
        return `Use ${typeLabel(s.args.connection_type)} for ${junctionLabel(s.args.junction_class)}`;
      case "AddSection":
        return `Add a section ${s.args.nominal_label}, ${len(s.args.actual_width_m)} × ${len(s.args.actual_depth_m)}`;
      case "SetWallAssembly":
        return `Switch every wall to ${name(s.args.assembly_definition_id, labels.definition)}`;
      case "AddOpening": {
        const a = s.args;
        const wall = isReference(a.wall_id) ? referenceText(a.wall_id, steps) : `the ${lower(String(name(a.wall_id, labels.wall)))}`;
        const origin = isReference(a.wall_id) ? "west" : (labels.wallOrigin(a.wall_id) ?? "west");
        return `Add a ${lower(openingKindLabel(a.opening_kind))} ${len(a.width_m)} × ${len(a.height_m)} to ${wall}, sill ${len(a.sill_height_m)}, ${len(a.offset_m)} from the ${origin} post`;
      }
      case "SetOpening": {
        const a = s.args;
        const opening = isReference(a.opening_id) ? referenceText(a.opening_id, steps) : `the ${lower(String(name(a.opening_id, labels.opening)))}`;
        return `Change ${opening} to ${len(a.width_m)} × ${len(a.height_m)}, sill ${len(a.sill_height_m)}, ${len(a.offset_m)} from the ${originOfOpening(a.opening_id)} post`;
      }
      case "RemoveOpening": {
        const id = s.args.opening_id;
        return `Remove ${isReference(id) ? referenceText(id, steps) : `the ${lower(String(name(id, labels.opening)))}`}`;
      }
      default:
        return rawStep(step);
    }
  } catch (error) {
    if (error instanceof Unresolved) return rawStep(step);
    throw error;
  }
}

function rawStep(step: { type: string; args?: unknown }): string {
  return `${step.type} ${JSON.stringify(step.args ?? {})}`;
}

// --- details with step numbers (§6.3, §7.4; D100) ------------------------------------------------------

/** The step a detail names, from its path or `related_paths` (`steps[k]`), or null. */
export function stepOf(detail: ErrorDetail): number | null {
  for (const path of [detail.path, ...(detail.related_paths ?? [])]) {
    const match = /^steps\[(\d+)\]/.exec(path);
    if (match) return Number(match[1]);
  }
  return null;
}

const fieldWords = (rest: string) =>
  rest
    .replace(/^\./, "")
    .replace(/_m\b/g, "")
    .replace(/_/g, " ");

/** A detail's path as a name: "Footprint · width", "width" for an argument path, the raw path otherwise. */
export function detailName(path: string, labels: StepLabels): string {
  const arg = /^steps\[\d+\]\.args\.(.+)$/.exec(path);
  if (arg) return fieldWords(arg[1]!);
  const entity = /^entities\[([0-9a-f-]{36})\](.*)$/.exec(path);
  if (entity) {
    const id = entity[1]!;
    const label = labels.opening(id) ?? labels.wall(id) ?? labels.definition(id) ?? labels.kind(id);
    if (label) {
      const field = fieldWords(entity[2]!);
      return field ? `${label} · ${field}` : label;
    }
  }
  return path || "(request)";
}

/** A detail's value for display: a length in the units switch's system when its field is in meters. */
export function detailValue(detail: ErrorDetail, units: UnitSystem): string | null {
  const value = detail.value;
  if (value === undefined || value === null) return null;
  if (typeof value === "number") return /_m\b/.test(detail.path) ? formatLength(value, units) : String(value);
  if (typeof value === "string") return value;
  return null;
}

/** "Step 1: Footprint · width: Outside the supported range (OUT_OF_SUPPORTED_RANGE), 90' 0"" as parts. */
export function detailParts(detail: ErrorDetail, labels: StepLabels, units: UnitSystem): { step: string; name: string; text: string } {
  const k = stepOf(detail);
  const value = detailValue(detail, units);
  const self = /^entities\[([0-9a-f-]{36})\]/.exec(detail.path)?.[1] ?? null;
  const text = namedText(detail, labels, self);
  return {
    step: k === null ? "" : `Step ${k + 1}: `,
    name: detailName(detail.path, labels),
    text: `${text}${value ? `, ${value}` : ""}`,
  };
}
