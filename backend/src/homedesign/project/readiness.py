"""The data readiness list (ALT-001 §10; D142, D172): what a revision's figures still lack, from what the artifacts name.

The items are the estimate's ``missing`` list, the carbon artifact's ``missing`` list, and the checks' "Missing
information" texts with how many members each affects. A line priced, or a factor given, by the owner's override is
not in an artifact's ``missing`` list, so the list is what nobody has supplied. ``tables`` says which tables hold test
values; ``site`` whether a site is set and its results' status, never its coordinates or values (D131).
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any

from .errors import NotFound
from homedesign.model.paths import is_canonical_uuid

if TYPE_CHECKING:
    from .service import ProjectService

SOURCES = (("preliminary_estimate", "cost"), ("embodied_carbon", "carbon"), ("structural_checks", "checks"))


def _site(lookup: dict[str, Any] | None) -> dict[str, Any]:
    if lookup is None:
        return {"set": False, "snow": None, "elevation": None}

    def result(entry: dict[str, Any]) -> dict[str, Any]:
        source = entry["source"]
        return {"status": entry["status"], "reason": entry["reason"], "provider": source["provider"], "test_values": source["test_values"]}

    return {"set": True, "snow": result(lookup["snow"]), "elevation": result(lookup["elevation"])}


def readiness(envelopes: dict[str, dict[str, Any]], site_lookup: dict[str, Any] | None) -> dict[str, Any]:
    """The list from the three artifacts' envelopes (§10). Pure."""
    tables: list[dict[str, Any]] = []
    items: list[dict[str, Any]] = []
    for kind, source in SOURCES:
        envelope = envelopes[kind]
        payload = envelope.get("payload") if envelope["status"] in ("CURRENT", "UNAVAILABLE") else None
        if payload is None:
            items.append({"source": source, "text": f"The {kind} artifact could not be derived ({envelope['status']}).", "status": envelope["status"]})
            continue
        if kind == "preliminary_estimate":
            table = payload["price_table"]
            tables.append({"kind": "prices", "table": table["table"], "version": table["version"], "test_values": table["test_values"]})
            items += [{"source": "cost", "key": m["key"], "part": m["part"], "category": m["category"], "text": m["text"]} for m in payload["missing"]]
        elif kind == "embodied_carbon":
            table = payload["carbon_table"]
            tables.append({"kind": "carbon", "table": table["table"], "version": table["version"], "test_values": table["test_values"]})
            items += [{"source": "carbon", "key": m["key"], "part": m["part"], "text": m["text"]} for m in payload["missing"]]
        else:
            for index, table in enumerate(payload["basis"]["tables"]):  # design values, then dead loads (ANL-001 §9)
                tables.append({"kind": ("design_values", "dead_loads")[index] if index < 2 else "analysis", "table": table["table"],
                               "version": table["version"], "test_values": table["test_values"]})
            counts: dict[str, int] = {}
            for member in payload["members"]:
                if member["result"] == "missing_information":
                    for text in dict.fromkeys(member.get("missing") or []):  # each distinct text once per member
                        counts[text] = counts.get(text, 0) + 1
            items += [{"source": "checks", "text": text, "members": n} for text, n in counts.items()]  # in order of first appearance
    return {"tables": tables, "site": _site(site_lookup), "items": items}


class ReadinessService:
    def __init__(self, projects: ProjectService) -> None:
        self.projects = projects
        self.store = projects.store

    def get(self, project_id: str, revision_id: str | None = None, *, now: datetime) -> dict[str, Any]:
        """The list for ``revision_id`` (the head when omitted), reading the artifacts as their routes do."""
        if revision_id is not None and not is_canonical_uuid(revision_id):
            raise NotFound("Revision not found.")
        with self.store.transaction() as tx:
            project = tx.get_project(project_id) if is_canonical_uuid(project_id) else None
            if project is None:
                raise NotFound("Project not found.")
            lookup = tx.get_site_lookup(project_id)
        target = revision_id or project.head_revision_id
        envelopes = {kind: self.projects.artifacts.get_artifact(project_id, kind, target, now=now) for kind, _ in SOURCES}
        return {"project_id": project_id, "revision_id": envelopes["preliminary_estimate"]["source_revision_id"], **readiness(envelopes, lookup)}
