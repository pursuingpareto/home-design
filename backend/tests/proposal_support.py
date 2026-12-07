"""Shared helpers for the API-002 tests: stored proposal records and events written straight to a store."""

from __future__ import annotations

import uuid
from typing import Any

from homedesign.project.store import ProposalEventRow, ProposalRow
from test_project import ACTOR, T0


def insert_record(
    store,
    project_id: str,
    base_revision_id: str,
    steps: list[Any],
    *,
    proposal_id: str | None = None,
    outcome: str = "proposal",
    actor_id: str = ACTOR,
    follows: ProposalRow | None = None,
    request_text: str = "r",
) -> ProposalRow:
    """A record as the create route stores it, without an engine (for store and step-source tests)."""
    proposal_id = proposal_id or str(uuid.uuid4())
    row = ProposalRow(
        proposal_id=proposal_id,
        project_id=project_id,
        actor_id=actor_id,
        request_key=str(uuid.uuid4()),
        request_hash="sha256:" + "0" * 64,
        base_revision_id=base_revision_id,
        request_text=request_text,
        thread_id=follows.thread_id if follows else proposal_id,
        follows_proposal_id=follows.proposal_id if follows else None,
        thread_position=follows.thread_position + 1 if follows else 1,
        engine="test",
        engine_version="test-1",
        context_format="ai-context-1",
        outcome=outcome,
        explanation="x",
        steps=steps if outcome == "proposal" else [],
        unsupported=None,
        no_change_reason="none" if outcome == "no_change" else None,
        attempts=[],
        requested_at=T0,
        created_at=T0,
    )
    with store.transaction() as tx:
        tx.insert_proposal(row)
        return tx.get_proposal(project_id, proposal_id)


def insert_event(store, row: ProposalRow, kind: str = "rejected", *, superseded_by: str | None = None) -> ProposalEventRow:
    event = ProposalEventRow(str(uuid.uuid4()), row.proposal_id, row.project_id, kind, ACTOR, None, None, superseded_by, T0)
    with store.transaction() as tx:
        tx.insert_proposal_event(event)
    return event


class StoreSource:
    """``StoreProposalSource`` with ``MemoryProposalSource``'s test interface (``add``, ``close``), for
    running MODEL-007's ``ApplyProposal`` tests with either source (API-002 §14 item 18)."""

    def __init__(self, store) -> None:
        from homedesign.project import StoreProposalSource

        self.store = store
        self.inner = StoreProposalSource()
        self.records_in_store = True

    def add(self, proposal_id, project_id, base_revision_id, steps, *, is_open=True):
        row = insert_record(self.store, project_id, base_revision_id, list(steps), proposal_id=proposal_id)
        if not is_open:
            insert_event(self.store, row)
        return row

    def close(self, proposal_id):
        with self.store.transaction() as tx:
            if tx.get_proposal_event(proposal_id) is not None:
                return  # already closed (an applied event)
            project_id = next(p for p in _projects(tx) if tx.get_proposal(p, proposal_id) is not None)
            row = tx.get_proposal(project_id, proposal_id)
        insert_event(self.store, row)

    def get(self, tx, project_id, proposal_id):
        return self.inner.get(tx, project_id, proposal_id)


def _projects(tx) -> list[str]:
    return [p.project_id for p in tx.list_projects(ACTOR)]
