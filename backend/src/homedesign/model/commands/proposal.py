"""``ApplyProposal``: a stored proposal's steps applied as one command (MODEL-007 §5; D092, D099–D101).

``run_steps`` is the one validation function for a list of steps: ``ApplyProposal`` runs it on the
proposal's base, and ``AI-001`` runs it on the head to decide whether a proposal may be offered
(MODEL-007 §5.2). Each step is ``propose()`` unchanged on the previous step's candidate, so it is
validated exactly as if it were sent alone. Pure, like ``propose``.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, replace
from typing import Any

from .. import codes
from ..codes import Stage
from ..limits import PROPOSAL_MAX_STEPS
from ..schema import Snapshot
from ..validation import ValidationResult, _Collector
from .envelope import CREATING_STEPS, REFERENCE_ARGS, AlternativeInput, ProposalInput, StepReference, parse_step, reject
from .mint import mint

AI_GENERATED_WARNING = {
    "code": "AI_GENERATED_UNVERIFIED",
    "message": "This proposal was written by an AI. Its explanation has not been checked; the listed changes are what the server computed.",
}  # vs-03.md item 12, MODEL-007 §6


@dataclass(frozen=True)
class StepResult:
    """One step as the preview lists it (MODEL-007 §6): ``args`` as stored, step references unresolved."""

    type: str
    args: dict[str, Any]
    classification: str
    is_noop: bool

    def to_dict(self) -> dict[str, Any]:
        return {"type": self.type, "args": copy.deepcopy(self.args), "classification": self.classification, "is_noop": self.is_noop}


@dataclass(frozen=True)
class StepsResult:
    """``candidate`` is the last step's candidate ``C(n)``, with that step's own revision metadata."""

    candidate: Snapshot | None
    steps: tuple[StepResult, ...]
    rejection: ValidationResult | None = None
    last: Any = None  # the last step's own CandidateChange (ALT-001 §5.2: a step previewed on an alternative's candidate)

    @property
    def accepted(self) -> bool:
        return self.rejection is None


def step_command_id(project_id: str, actor_id: str, apply_command_id: str, k: int) -> str:
    """Step ``k``'s command ID, minted from the composite command (MODEL-007 §5.3, D041)."""
    return mint("proposal-step", project_id, actor_id, apply_command_id, str(k))


def run_steps(base: Snapshot, steps: Any, *, apply_command_id: str, actor_id: str, at: str) -> StepsResult:
    """Check and run a proposal's steps on ``base`` (MODEL-007 §5.3, §5.4 checks 4–6). Never raises."""
    from .propose import propose

    # Check 4: 1 to 20 steps (D092).
    if not isinstance(steps, (list, tuple)):
        return StepsResult(None, (), reject("steps", codes.WRONG_TYPE, "steps must be a list."))
    n = len(steps)
    if not 1 <= n <= PROPOSAL_MAX_STEPS:
        return StepsResult(None, (), reject("steps", codes.PROPOSAL_STEP_COUNT, f"A proposal has 1 to {PROPOSAL_MAX_STEPS} steps (D092).", n))

    # Check 5: every step parses, and every step reference names an earlier step that creates a record.
    parsed: list[Any] = []
    references: list[int | None] = []
    for k, raw in enumerate(steps):
        step, error = parse_step(raw, k)
        if error is not None:
            return StepsResult(None, (), error)
        field = REFERENCE_ARGS.get(step.type)
        value = getattr(step.args, field) if field else None
        j = value.created_by_step if isinstance(value, StepReference) else None
        if j is not None and not (j < k and parsed[j].type in CREATING_STEPS):
            out = _Collector()
            out.add(
                f"steps[{k}].args.{field}",
                codes.INVALID_STEP_REFERENCE,
                "A step reference must name an earlier AddSection or AddOpening step (D101).",
                j,
                [f"steps[{j}]"] if j < n else [],
            )
            return StepsResult(None, (), out.result(Stage.REFERENTIAL))
        parsed.append(step)
        references.append(j)

    # Check 6: each step in order, on the previous step's candidate.
    project_id = base.project_id
    command_ids = [step_command_id(project_id, actor_id, apply_command_id, k) for k in range(n)]
    candidate = base
    done: list[StepResult] = []
    last = None
    for k, (raw, step, j) in enumerate(zip(steps, parsed, references)):
        args = copy.deepcopy(raw["args"])
        if j is not None:  # D101: the ID step j minted for the record it created
            args[REFERENCE_ARGS[step.type]] = mint("entity", project_id, actor_id, command_ids[j], CREATING_STEPS[parsed[j].type])
        envelope = {"command_id": command_ids[k], "project_id": project_id, "base_revision_id": candidate.revision_id, "type": step.type, "args": args}
        result = propose(candidate, envelope, actor_id=actor_id, at=at)
        if not result.accepted:
            return StepsResult(None, tuple(done), name_step(result.rejection, k))
        done.append(StepResult(step.type, copy.deepcopy(raw["args"]), result.change.classification, result.change.is_noop))
        candidate, last = result.change.candidate, result.change
    return StepsResult(candidate, tuple(done), last=last)


def alternative_steps_id(project_id: str, actor_id: str, alternative_id: str) -> str:
    """ALT-001 §5.3: the composite command ID an alternative's steps run under, in every version, view, comparison,
    and in the revision ``ApplyAlternative`` creates, so a record the alternative creates has one ID everywhere."""
    return mint("alternative-steps", project_id, actor_id, alternative_id, None)


def created_ids(project_id: str, actor_id: str, apply_command_id: str, steps: Any) -> dict[str, int]:
    """The ID each creating step (D101) of ``steps`` minted for its record, mapped to the step's index."""
    out: dict[str, int] = {}
    for j, raw in enumerate(steps):
        kind = raw.get("type") if isinstance(raw, dict) else None
        if kind in CREATING_STEPS:
            out[mint("entity", project_id, actor_id, step_command_id(project_id, actor_id, apply_command_id, j), CREATING_STEPS[kind])] = j
    return out


def with_references(step: Any, earlier: dict[str, int]) -> Any:
    """ALT-001 §5.3: a step whose reference argument names a record an earlier step created, stored as
    ``{"created_by_step": j}``, so stored steps never hold IDs that exist only on a candidate (D101)."""
    if not (isinstance(step, dict) and isinstance(step.get("args"), dict)):
        return step
    field = REFERENCE_ARGS.get(step.get("type"))
    value = step["args"].get(field) if field else None
    if not (isinstance(value, str) and value in earlier):
        return step
    return {**step, "args": {**step["args"], field: {"created_by_step": earlier[value]}}}


def _utf16(text: str) -> bytes:
    return text.encode("utf-16-be", errors="surrogatepass")


def _is_envelope_path(path: str) -> bool:
    return path in ("type", "args") or path.startswith(("type.", "type[", "args.", "args["))


def name_step(result: ValidationResult, k: int) -> ValidationResult:
    """D100: root step ``k``'s envelope paths at ``steps[k]``; every detail names the step."""
    root = f"steps[{k}]"

    def rooted(path: str) -> str:
        return f"{root}.{path}" if _is_envelope_path(path) else path

    issues = []
    for issue in result.issues:
        path = rooted(issue.path)
        related = {rooted(p) for p in issue.related_paths}
        if not (path == root or path.startswith((root + ".", root + "["))):
            related.add(root)
        related.discard(path)
        issues.append(replace(issue, path=path, related_paths=tuple(sorted(related, key=_utf16))))
    issues.sort(key=lambda i: (_utf16(i.path), i.code, i.message, [_utf16(p) for p in i.related_paths]))
    return replace(result, issues=tuple(issues))


def apply_alternative(base: Snapshot, command: Any, *, actor_id: str, at: str, alternative: AlternativeInput | None):
    """``propose`` for a parsed ``ApplyAlternative`` whose base matches (ALT-001 §7)."""
    from .propose import WARNINGS

    alternative_id = command.args.alternative_id
    # Check 1: another project's alternative looks like a missing one (D050).
    if alternative is None or alternative.alternative_id != alternative_id or alternative.project_id != base.project_id:
        return _rejected(reject("args.alternative_id", codes.DANGLING_REFERENCE, "Alternative does not exist.", alternative_id))
    # Check 2: a chosen or discarded alternative.
    if not alternative.is_open:
        return _rejected(reject("args.alternative_id", codes.ALTERNATIVE_NOT_OPEN, "The alternative was chosen or discarded.", alternative_id))
    # Check 3: an alternative is never applied to another base (D138); interfaces.md §7.1 gives a stale command no details.
    if alternative.base_revision_id != command.base_revision_id:
        return _rejected(ValidationResult(False, "REVISION_CONFLICT", ()))
    # Check 4: the version the user confirmed must be the latest (another tab may have changed it).
    if command.args.version != alternative.latest_version or alternative.version_steps is None:
        return _rejected(version_conflict("args.version", alternative.latest_version))
    # Check 5: MODEL-007's checks, with the alternative's own step IDs (§5.3).
    apply_id = alternative_steps_id(base.project_id, alternative.actor_id, alternative_id)
    ran = run_steps(base, alternative.version_steps, apply_command_id=apply_id, actor_id=alternative.actor_id, at=at)
    if not ran.accepted:
        return _rejected(ran.rejection)
    warnings = (*WARNINGS, AI_GENERATED_WARNING) if alternative.from_proposal else WARNINGS
    return _finish_composite(base, command, actor_id, at, ran, warnings)


def version_conflict(path: str, latest: int) -> ValidationResult:
    """409 ``ALTERNATIVE_VERSION_CONFLICT`` (ALT-001 §11): one detail naming the latest version."""
    from ..validation import Issue

    return ValidationResult(False, codes.ALTERNATIVE_VERSION_CONFLICT,
                            (Issue(path, codes.ALTERNATIVE_VERSION_CONFLICT, "The alternative has a newer version.", latest),))


def _rejected(result: ValidationResult):
    from .propose import ProposeResult

    return ProposeResult(rejection=result)


def _finish_composite(base: Snapshot, command: Any, actor_id: str, at: str, ran: StepsResult, warnings: tuple) -> Any:
    """One candidate, one revision, one operation for a command of steps (MODEL-007 §5.4, ALT-001 §7)."""
    from .propose import CLASSIFICATION, CandidateChange, ProposeResult, _content, _diff, command_hash

    def mint_fn(purpose: str, key: str | None) -> str:
        return mint(purpose, base.project_id, actor_id, command.command_id, key)

    revision_id = mint_fn("revision", None)
    final = ran.candidate.model_copy(update={"revision_id": revision_id, "parent_revision_id": base.revision_id, "created_at": at})
    base_value, final_value = base.model_dump(mode="json"), final.model_dump(mode="json")
    changes, diffs = _diff(base_value, final_value)
    return ProposeResult(
        change=CandidateChange(
            candidate=final,
            command_type=command.type,
            base_revision_id=base.revision_id,
            revision_id=revision_id,
            operation_id=mint_fn("operation", None),
            command_hash=command_hash(command),
            is_noop=_content(base_value) == _content(final_value),
            classification=CLASSIFICATION[command.type],
            changes=changes,
            members=diffs["TimberMember"],
            connections=diffs["Connection"],
            walls=diffs["Wall"],
            wall_framing=diffs["WallFramingPiece"],
            warnings=warnings,
            steps=tuple(s.to_dict() for s in ran.steps),
        )
    )


def apply_proposal(base: Snapshot, command: Any, *, actor_id: str, at: str, proposal: ProposalInput | None):
    """``propose`` for a parsed ``ApplyProposal`` whose base matches (MODEL-007 §5.4, §6)."""
    from .propose import WARNINGS, ProposeResult

    def rejected(result: ValidationResult) -> ProposeResult:
        return ProposeResult(rejection=result)

    proposal_id = command.args.proposal_id
    # Check 1: another project's proposal looks like a missing one (D044, D050).
    if proposal is None or proposal.proposal_id != proposal_id or proposal.project_id != base.project_id:
        return rejected(reject("args.proposal_id", codes.DANGLING_REFERENCE, "Proposal does not exist.", proposal_id))
    # Check 2 (D093).
    if not proposal.is_open:
        return rejected(reject("args.proposal_id", codes.PROPOSAL_NOT_OPEN, "The proposal was applied, rejected, superseded, or kept, or is not a proposal.", proposal_id))
    # Check 3: a proposal is never rebased (D092); interfaces.md §7.1 gives a stale command no details.
    if proposal.base_revision_id != command.base_revision_id:
        return rejected(ValidationResult(False, "REVISION_CONFLICT", ()))

    ran = run_steps(base, proposal.steps, apply_command_id=command.command_id, actor_id=actor_id, at=at)
    if not ran.accepted:
        return rejected(ran.rejection)
    return _finish_composite(base, command, actor_id, at, ran, (*WARNINGS, AI_GENERATED_WARNING))
