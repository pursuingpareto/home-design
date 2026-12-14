"""The comparison of the current design and its open alternatives, and the owner's targets (ALT-001 §8, §9; D139, D141).

A comparison is derived on request and never stored (D094, D139). Column 0 is the head, read as the artifact routes
read it; each further column is an open alternative's candidate at its latest version, derived with the current
tables, overrides, and site values, reusing a stored row with the same fingerprint (DEP-001 §7) and writing
nothing. Because the candidate's records carry the IDs the chosen revision will have (§5.3), each payload equals,
byte for byte, the payload of the revision that ``ApplyAlternative`` of that version creates (§8.4).

The rows use D134's words: no "pass", "adequate", "safe", or "compliant"; and D139's rules: "lowest" only when every
figure is complete and the ranges do not overlap, the over-capacity flag beside it, no score, no "balanced", and no
difference or "saves" figure. Targets are compared, never enforced, and no artifact reads them (D141).
"""

from __future__ import annotations

import math
import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from homedesign.model import codes
from homedesign.model.codes import Stage
from homedesign.model.commands import mint, propose
from homedesign.model.commands.envelope import reject
from homedesign.model.commands.propose import WARNINGS
from homedesign.model.paths import is_canonical_uuid, render
from homedesign.model.validation import _Collector

from .alternatives import OPEN_LIMIT, StoreAlternativeSource, derive_status
from .errors import CommandRejected, NotFound
from .loading import load_snapshot
from .timefmt import format_timestamp

if TYPE_CHECKING:
    from .alternatives import AlternativeService
    from .service import ProjectService

# §8.2: what each column reads, in the registry's order.
COMPARED = ("timber_schedule", "assembly_schedule", "preliminary_estimate", "structural_checks", "embodied_carbon")
TEST_VALUES = {"code": "TEST_VALUES", "message": "Test values, not real data: these results say nothing about a real building."}
SAFE_MAX = 2**53 - 1
U_MAX = 10.0
TARGET_WORDS = {"within": "Within target", "over": "Over target", "straddles": "Range straddles target", "missing": "Missing information"}


def _rejected(path: str, code: str, message: str, value: Any = None) -> CommandRejected:
    return CommandRejected(reject(path, code, message, value))


def _project(tx, project_id: str, *, lock: bool):
    row = tx.get_project(project_id, lock=lock) if is_canonical_uuid(project_id) else None
    if row is None:
        raise NotFound("Project not found.")
    return row


# --- rows (§8.5) ---------------------------------------------------------------------------------------------------


def _available(envelope: dict[str, Any]) -> bool:
    return envelope["status"] in ("CURRENT", "UNAVAILABLE") and envelope.get("payload") is not None


def cost_row(envelope: dict[str, Any]) -> dict[str, Any]:
    if not _available(envelope):
        return {"status": "not_available", "totals": None, "missing": []}
    payload = envelope["payload"]
    totals = payload["totals"]
    return {
        "status": payload["coverage"],  # complete | partial | none (D161: no partial sum)
        "totals": None if totals is None else {"low_minor": totals["low_minor"], "high_minor": totals["high_minor"], "currency": payload["currency"]},
        "missing": [m["text"] for m in payload["missing"]],
    }


def carbon_row(envelope: dict[str, Any]) -> dict[str, Any]:
    if not _available(envelope):
        return {"status": "not_available", "totals": None, "stored": None, "missing": []}
    payload = envelope["payload"]
    totals = payload["totals"]
    return {
        "status": payload["coverage"],
        "totals": None if totals is None else {"low_kg": totals["low_kg"], "high_kg": totals["high_kg"]},  # fossil A1–A3
        "stored": payload["stored"],  # beside it, never subtracted (D137)
        "missing": [m["text"] for m in payload["missing"]],
    }


SUMMARY_COUNTS = ("checked", "within_estimated_loads", "over_capacity", "not_checked", "missing_information", "connections_not_checked")


def structure_row(envelope: dict[str, Any]) -> dict[str, Any]:
    if not _available(envelope):
        return {"status": "not_available", **{k: None for k in SUMMARY_COUNTS}, "text": None, "over_capacity_flag": False}
    summary = envelope["payload"]["summary"]
    return {"status": "available", **{k: summary[k] for k in SUMMARY_COUNTS}, "text": summary["text"],
            "over_capacity_flag": summary["over_capacity"] > 0}


def heat_loss_row(envelope: dict[str, Any]) -> dict[str, Any]:
    if not _available(envelope):
        return {"status": "not_available", "u_value_w_m2_k": None, "missing_values": None}
    walls = envelope["payload"]["thermal"]["all_walls"]
    if walls["u_value_w_m2_k"] is not None:
        return {"status": "known", "u_value_w_m2_k": walls["u_value_w_m2_k"], "missing_values": 0}
    # D071, D072: "Missing information", with how many layer values are missing
    return {"status": "missing_information", "u_value_w_m2_k": None, "missing_values": sum(len(m["fields"]) for m in walls["missing_inputs"])}


def quantities_row(timber: dict[str, Any], assembly: dict[str, Any]) -> dict[str, Any]:
    volume = connections = area = None
    if _available(timber):
        volume = 0.0
        for aggregate in timber["payload"]["aggregates"]:  # D165: the schedule's volumes, summed in its order
            volume += aggregate["volume_m3"]
        by_type: dict[str, int] = {}
        for aggregate in timber["payload"]["connection_aggregates"]:
            by_type[aggregate["connection_type"]] = by_type.get(aggregate["connection_type"], 0) + aggregate["count"]
        connections = [{"connection_type": t, "count": by_type[t]} for t in sorted(by_type)]
    if _available(assembly):
        area = assembly["payload"]["totals"]["net_area_m2"]
    return {"frame_timber_volume_m3": volume, "net_wall_area_m2": area, "connections_by_type": connections}


def changes_row(change: Any, step_count: int) -> dict[str, Any]:
    """What the confirmation dialog shows: ``is_noop``, the field changes, and the generated records' counts."""
    def counts(diff: Any) -> dict[str, int]:
        return {"added": len(diff.added), "removed": len(diff.removed), "updated": len(diff.updated)}

    if change is None:  # an alternative with no step: nothing to choose (PROPOSAL_STEP_COUNT)
        zero = {"added": 0, "removed": 0, "updated": 0}
        return {"is_noop": True, "step_count": 0, "changes": 0, "members": zero, "connections": zero, "walls": zero, "wall_framing": zero}
    return {"is_noop": change.is_noop, "step_count": step_count, "changes": len(change.changes), "members": counts(change.members),
            "connections": counts(change.connections), "walls": counts(change.walls), "wall_framing": counts(change.wall_framing)}


# --- "lowest" (§8.6) --------------------------------------------------------------------------------------------------


def lowest(ranges: list[tuple[int, int] | None], flags: list[bool]) -> dict[str, Any] | None:
    """``ranges[i]`` is column ``i``'s complete (low, high), or ``None`` when its figure is not complete."""
    if len(ranges) < 2:
        return None
    if any(r is None for r in ranges):
        return {"result": "missing_information", "column": None, "over_capacity": None}
    for i, (low, high) in enumerate(ranges):  # type: ignore[misc]
        if all(high < other[0] for j, other in enumerate(ranges) if j != i):  # type: ignore[index]
            return {"result": "lowest", "column": i, "over_capacity": flags[i]}
    return {"result": "ranges_overlap", "column": None, "over_capacity": None}


# --- targets (§9) ---------------------------------------------------------------------------------------------------------


def parse_targets(body: Any) -> dict[str, Any]:
    """``{format: 1, budget: {currency: "USD", amount_minor} | null, carbon_kg | null, wall_u_value_w_m2_k | null}``, in D035's stages."""
    out = _Collector()
    keys = ("format", "budget", "carbon_kg", "wall_u_value_w_m2_k")
    if not isinstance(body, dict):
        out.add("", codes.WRONG_TYPE, "The body must be an object.")
    else:
        for key in body:
            if key not in keys:
                out.add(render([key]), codes.UNKNOWN_FIELD, "Unknown field.")
        if "format" not in body:
            out.add("format", codes.MISSING_FIELD, "Field is required.")
        elif type(body["format"]) is not int:
            out.add("format", codes.WRONG_TYPE, "Expected an integer.", body["format"])
        elif body["format"] != 1:
            out.add("format", codes.INVALID_ENUM, "Only format 1.", body["format"])
        budget = body.get("budget")
        if budget is not None:
            if not isinstance(budget, dict):
                out.add("budget", codes.WRONG_TYPE, "Expected an object or null.", budget)
            else:
                for key in budget:
                    if key not in ("currency", "amount_minor"):
                        out.add(render(["budget", key]), codes.UNKNOWN_FIELD, "Unknown field.")
                for key in ("currency", "amount_minor"):
                    if key not in budget:
                        out.add(f"budget.{key}", codes.MISSING_FIELD, "Field is required.")
                if "currency" in budget and not isinstance(budget["currency"], str):
                    out.add("budget.currency", codes.WRONG_TYPE, "Expected a string.", budget["currency"])
                if "amount_minor" in budget and type(budget["amount_minor"]) is not int:
                    out.add("budget.amount_minor", codes.WRONG_TYPE, "Expected an integer.", budget["amount_minor"])
        if body.get("carbon_kg") is not None and type(body["carbon_kg"]) is not int:
            out.add("carbon_kg", codes.WRONG_TYPE, "Expected an integer or null.", body["carbon_kg"])
        u = body.get("wall_u_value_w_m2_k")
        if u is not None and type(u) not in (int, float):
            out.add("wall_u_value_w_m2_k", codes.WRONG_TYPE, "Expected a number or null.", u)
    if (result := out.result(Stage.SYNTACTIC)) is not None:
        raise CommandRejected(result)
    budget, carbon, u = body.get("budget"), body.get("carbon_kg"), body.get("wall_u_value_w_m2_k")
    for stage, checks in (
        (Stage.GEOMETRIC, [
            ("budget.amount_minor", budget is not None and not 1 <= budget["amount_minor"] <= SAFE_MAX, budget and budget["amount_minor"],
             "A budget is a safe integer of 1 cent or more."),
            ("carbon_kg", carbon is not None and not 1 <= carbon <= SAFE_MAX, carbon, "A carbon target is a safe integer of 1 kg or more."),
            ("wall_u_value_w_m2_k", u is not None and not (math.isfinite(u) and 0 < u <= U_MAX), u, "A U-value target is above 0 and at most 10."),
        ]),
        (Stage.DOMAIN, [
            ("budget.currency", budget is not None and budget["currency"] != "USD", budget and budget["currency"], "The estimate is in USD."),
        ]),
    ):
        out = _Collector()
        code = codes.OUT_OF_RANGE if stage is Stage.GEOMETRIC else codes.UNSUPPORTED_VALUE
        for path, failed, value, message in checks:
            if failed:
                out.add(path, code, message, value)
        if (result := out.result(stage)) is not None:
            raise CommandRejected(result)
    return {"format": 1, "budget": None if budget is None else {"currency": "USD", "amount_minor": budget["amount_minor"]},
            "carbon_kg": carbon, "wall_u_value_w_m2_k": u}


def _against(figure: tuple[float, float] | None, target: float) -> str:
    if figure is None:
        return "missing"
    low, high = figure
    if high <= target:
        return "within"
    if low > target:
        return "over"
    return "straddles"


def compare_targets(targets: dict[str, Any] | None, cost: dict[str, Any], carbon: dict[str, Any], heat: dict[str, Any]) -> dict[str, Any]:
    """D141's comparison per column; an unset target is absent."""
    if targets is None:
        return {}
    out: dict[str, Any] = {}
    if targets.get("budget") is not None:
        figure = (cost["totals"]["low_minor"], cost["totals"]["high_minor"]) if cost["status"] == "complete" else None
        out["budget"] = _against(figure, targets["budget"]["amount_minor"])
    if targets.get("carbon_kg") is not None:
        figure = (carbon["totals"]["low_kg"], carbon["totals"]["high_kg"]) if carbon["status"] == "complete" else None
        out["carbon"] = _against(figure, targets["carbon_kg"])
    if targets.get("wall_u_value_w_m2_k") is not None:
        u = heat["u_value_w_m2_k"]
        out["wall_heat_loss"] = _against(None if u is None else (u, u), targets["wall_u_value_w_m2_k"])
    return {k: {"status": v, "text": TARGET_WORDS[v]} for k, v in out.items()}


# --- the service ------------------------------------------------------------------------------------------------------------


class ComparisonService:
    """The comparison (§8) and targets (§9). Callers authorize first (D050). Writes nothing but targets."""

    def __init__(self, projects: ProjectService, alternatives: AlternativeService) -> None:
        self.projects = projects
        self.alternatives = alternatives
        self.store = projects.store

    # --- targets ---

    def set_targets(self, project_id: str, body: Any, *, actor_id: str, now: datetime) -> dict[str, Any]:
        """A new version. Not a command: no revision, operation, or stale artifact (vs-04.md item 15)."""
        targets = parse_targets(body)
        with self.store.transaction() as tx:
            _project(tx, project_id, lock=True)  # serializes version numbering
            latest = tx.get_targets(project_id)
            row = {"project_id": project_id, "version": 1 if latest is None else latest["version"] + 1,
                   "targets_id": str(uuid.uuid4()) if latest is None else latest["targets_id"], "targets": targets, "set_by": actor_id,
                   "set_at": now}
            tx.put_targets(row)
        return {"targets_id": row["targets_id"], "version": row["version"], "set_at": format_timestamp(now)}

    def get_targets(self, project_id: str) -> dict[str, Any]:
        with self.store.transaction() as tx:
            _project(tx, project_id, lock=False)
            row = tx.get_targets(project_id)
        if row is None:
            return {"targets": None}
        return {"targets": {"targets_id": row["targets_id"], "version": row["version"], "targets": row["targets"], "set_by": row["set_by"],
                            "set_at": format_timestamp(row["set_at"])}}

    # --- the comparison ---

    @staticmethod
    def _parse_ids(value: str | None) -> list[str] | None:
        if value is None:
            return None
        ids = value.split(",") if value else []
        syntax, references = _Collector(), _Collector()
        for i, item in enumerate(ids):
            if not is_canonical_uuid(item):
                syntax.add(f"alternatives[{i}]", codes.INVALID_UUID, "Expected a canonical UUID.", item)
            elif item in ids[:i]:
                references.add(f"alternatives[{i}]", codes.DUPLICATE_ID, "Named twice.", item)
        for out, stage in ((syntax, Stage.SYNTACTIC), (references, Stage.REFERENTIAL)):
            if (result := out.result(stage)) is not None:
                raise CommandRejected(result)
        if len(ids) > OPEN_LIMIT:
            raise _rejected("alternatives", codes.ALTERNATIVE_LIMIT, f"At most {OPEN_LIMIT} alternatives are compared.", OPEN_LIMIT)
        return ids

    def compare(self, project_id: str, alternatives: str | None = None, *, actor_id: str, now: datetime) -> dict[str, Any]:
        ids = self._parse_ids(alternatives)
        source = StoreAlternativeSource()
        at = format_timestamp(now)
        with self.store.transaction() as tx:
            project = _project(tx, project_id, lock=False)
            head = load_snapshot(tx, project_id, project.head_revision_id)
            if ids is None:  # every open alternative, oldest first
                rows = [row for row, _, event in reversed(tx.list_alternatives(project_id))
                        if derive_status(row, event, project.head_revision_id) == "open"]
            else:
                rows = []
                for i, alternative_id in enumerate(ids):
                    row = tx.get_alternative(project_id, alternative_id)
                    if row is None:
                        raise _rejected(f"alternatives[{i}]", codes.DANGLING_REFERENCE, "No such alternative in this project.", alternative_id)
                    status = derive_status(row, tx.get_alternative_event(alternative_id), project.head_revision_id)
                    if status != "open":  # an out-of-date one is not compared with the current design (D169)
                        raise _rejected(f"alternatives[{i}]", codes.ALTERNATIVE_NOT_OPEN, "Only open alternatives are compared.", status)
                    rows.append(row)
            inputs = [source.get(tx, project_id, row.alternative_id) for row in rows]
            versions = [tx.get_alternative_version(row.alternative_id) for row in rows]
            targets_row = tx.get_targets(project_id)
        targets = None if targets_row is None else targets_row["targets"]

        columns: list[dict[str, Any]] = []
        current = {kind: self.projects.artifacts.get_artifact(project_id, kind, head.revision_id, now=now) for kind in COMPARED}
        columns.append(self._column(0, {"kind": "current", "revision_id": head.revision_id}, current, None, targets))
        for i, (row, alternative, version) in enumerate(zip(rows, inputs, versions), start=1):
            change = None
            snapshot = head
            if version.steps:
                command = {"command_id": mint("alternative-comparison", project_id, row.actor_id, row.alternative_id, str(version.version)),
                           "project_id": project_id, "base_revision_id": head.revision_id, "type": "ApplyAlternative",
                           "args": {"alternative_id": row.alternative_id, "version": version.version}}
                proposed = propose(head, command, actor_id=actor_id, at=at, alternative=alternative)
                if not proposed.accepted:  # records and revisions are immutable; these steps were accepted on this base
                    raise CommandRejected(proposed.rejection)
                change, snapshot = proposed.change, proposed.change.candidate
            envelopes = self.projects.artifacts.candidate_envelopes(project_id, snapshot, COMPARED, now=now, reuse=True)
            src = {"kind": "alternative", "alternative_id": row.alternative_id, "version": version.version, "label": row.label,
                   "origin": row.origin, "base_revision_id": row.base_revision_id}
            columns.append(self._column(i, src, envelopes, changes_row(change, len(version.steps)), targets))

        cost = [c["cost"] for c in columns]
        carbon = [c["carbon"] for c in columns]
        flags = [c["structure"]["over_capacity_flag"] for c in columns]
        lowest_cost = lowest([(r["totals"]["low_minor"], r["totals"]["high_minor"]) if r["status"] == "complete" else None for r in cost], flags)
        lowest_carbon = lowest([(r["totals"]["low_kg"], r["totals"]["high_kg"]) if r["status"] == "complete" else None for r in carbon], flags)
        test_values = any(w["code"] == "TEST_VALUES" for c in columns for e in c["_envelopes"].values() for w in e["warnings"])
        for c in columns:
            del c["_envelopes"]
        return {
            "project_id": project_id,
            "head_revision_id": head.revision_id,
            "columns": columns,
            "lowest_cost": lowest_cost,
            "lowest_carbon": lowest_carbon,
            "targets": None if targets_row is None else {"targets_id": targets_row["targets_id"], "version": targets_row["version"],
                                                          "targets": targets},
            "warnings": [dict(w) for w in WARNINGS] + ([dict(TEST_VALUES)] if test_values else []),
        }

    @staticmethod
    def _column(index: int, source: dict[str, Any], envelopes: dict[str, dict[str, Any]], changes: dict[str, Any] | None,
                targets: dict[str, Any] | None) -> dict[str, Any]:
        cost = cost_row(envelopes["preliminary_estimate"])
        carbon = carbon_row(envelopes["embodied_carbon"])
        heat = heat_loss_row(envelopes["assembly_schedule"])
        return {
            "column": index,
            "source": source,
            "artifacts": {kind: {"generator_id": e["generator_id"], "generator_version": e["generator_version"],
                                 "input_fingerprint": e["input_fingerprint"], "status": e["status"]} for kind, e in envelopes.items()},
            "cost": cost,
            "carbon": carbon,
            "structure": structure_row(envelopes["structural_checks"]),
            "heat_loss": heat,
            "quantities": quantities_row(envelopes["timber_schedule"], envelopes["assembly_schedule"]),
            "changes": changes,
            "targets": compare_targets(targets, cost, carbon, heat),
            "_envelopes": envelopes,
        }

    def column_envelopes(self, project_id: str, alternative_id: str, *, actor_id: str, now: datetime) -> dict[str, dict[str, Any]]:
        """The five envelopes an open alternative's column reads (§8.2), for the byte-identical invariant's tests (§8.4)."""
        candidate = self.alternatives.candidate(project_id, alternative_id, None, now=now)
        return self.projects.artifacts.candidate_envelopes(project_id, candidate.snapshot, COMPARED, now=now, reuse=True)
