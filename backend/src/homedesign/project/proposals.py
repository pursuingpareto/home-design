"""Where ``ApplyProposal`` reads a proposal's steps (D099, MODEL-007 §4, §9).

The service reads a proposal through a ``ProposalSource`` inside the same transaction as the head
(preview) or the locked project row (commit), as it loads an undo target. ``API-002`` adds the
store-backed source over its proposal records (D093). Until then no source is configured, and every
``ApplyProposal`` names an unknown proposal (``DANGLING_REFERENCE`` at ``args.proposal_id``).
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Protocol

from homedesign.model.commands import ProposalInput


class ProposalSource(Protocol):
    def get(self, tx: Any, project_id: str, proposal_id: str) -> ProposalInput | None:
        """The proposal ``proposal_id`` of project ``project_id`` as of ``tx``, or ``None``.

        ``is_open`` is true when the record's outcome is ``proposal`` and no ``applied``,
        ``rejected``, or follow-up ``superseded`` event exists (D093). Another project's proposal
        is ``None``, like a missing one (D050).
        """
        ...


class MemoryProposalSource:
    """An in-memory source for tests. It ignores ``tx``: its records are not part of any store."""

    def __init__(self) -> None:
        self._records: dict[str, ProposalInput] = {}

    def add(self, proposal_id: str, project_id: str, base_revision_id: str, steps: Sequence[Any], *, is_open: bool = True) -> ProposalInput:
        record = ProposalInput(proposal_id, project_id, base_revision_id, is_open, list(steps))
        self._records[proposal_id] = record
        return record

    def close(self, proposal_id: str) -> None:
        """Mark the proposal applied, rejected, or superseded (D093)."""
        record = self._records[proposal_id]
        self._records[proposal_id] = ProposalInput(record.proposal_id, record.project_id, record.base_revision_id, False, record.steps)

    def get(self, tx: Any, project_id: str, proposal_id: str) -> ProposalInput | None:
        record = self._records.get(proposal_id)
        return record if record is not None and record.project_id == project_id else None
