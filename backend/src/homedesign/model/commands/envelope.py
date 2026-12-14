"""Typed command envelopes and arguments (D043, D044; interfaces.md §2, §2.1).

Arguments are strict: every listed key is required, unknown keys are rejected, and
values are canonical units (meters, radians; D026).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Annotated, Any, Literal, Union

from pydantic import BaseModel, ConfigDict, Discriminator, Field, Tag, TypeAdapter, ValidationError, create_model, model_validator
from pydantic.json_schema import SkipJsonSchema
from pydantic_core import PydanticCustomError

from .. import codes
from ..connections import ConnectionType, JunctionClass
from ..paths import render
from ..schema import MemberRole, OpeningKind, SafeInt, Uuid
from ..validation import Issue, ValidationResult, _Collector, code_for_pydantic_error, message_for


class _Strict(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", allow_inf_nan=False, frozen=True)


# --- arguments ---------------------------------------------------------------


class NoArgs(_Strict):
    pass


class FootprintArgs(_Strict):
    width_m: float
    depth_m: float


class StoryHeightsArgs(_Strict):
    story_heights_m: Annotated[list[float], Field(min_length=2, max_length=2)]


class GableRoofArgs(_Strict):
    pitch_rad: float
    eave_overhang_m: float


def _drop_default(schema: dict[str, Any]) -> None:
    schema.pop("default", None)


class GridLineArg(_Strict):
    """Either ``{"id", "fraction"}`` (keep an existing line) or ``{"fraction"}`` (new line)."""

    # Optional and never null in the published schema, matching the validator below (UI-002).
    id: Annotated[str | SkipJsonSchema[None], Field(default=None, json_schema_extra=_drop_default)]
    fraction: float

    @model_validator(mode="before")
    @classmethod
    def _no_explicit_null_id(cls, data: Any) -> Any:
        if isinstance(data, dict) and "id" in data and data["id"] is None:
            raise PydanticCustomError("id_null", "Omit `id` for a new line instead of sending null.")
        return data


class TimberGridArgs(_Strict):
    x_lines: list[GridLineArg]
    y_lines: list[GridLineArg]


class MemberSectionArgs(_Strict):
    role: MemberRole
    section_id: Uuid


class ConnectionTypeArgs(_Strict):
    """D054, D059: a type per junction class, never per connection (CONN-001 §8.1)."""

    junction_class: JunctionClass
    connection_type: ConnectionType


class FrameParametersArgs(_Strict):
    """D057: every frame parameter, all required (MODEL-005 §7.1)."""

    joist_spacing_m: float
    purlins_per_slope: SafeInt
    knee_brace_leg_m: float
    knee_braces_level_1: bool
    knee_braces_eave: bool


class AddSectionArgs(_Strict):
    nominal_label: str
    actual_width_m: float
    actual_depth_m: float


class UndoArgs(_Strict):
    target_revision_id: Uuid


class WallAssemblyArgs(_Strict):
    """D068: one project-wide wall assembly (MODEL-006 §8.1)."""

    assembly_definition_id: Uuid


class AddOpeningArgs(_Strict):
    """D069: a rough opening in one wall (MODEL-006 §8.2); all required."""

    wall_id: Uuid
    opening_kind: OpeningKind
    width_m: float
    height_m: float
    sill_height_m: float
    offset_m: float


class SetOpeningArgs(_Strict):
    """Replaces one opening's dimensions and position in its own wall; its kind and wall do not change."""

    opening_id: Uuid
    width_m: float
    height_m: float
    sill_height_m: float
    offset_m: float


class RemoveOpeningArgs(_Strict):
    opening_id: Uuid


class ApplyProposalArgs(_Strict):
    """D092: the proposal whose stored steps are applied (MODEL-007 §5.1)."""

    proposal_id: Uuid


class ApplyAlternativeArgs(_Strict):
    """ALT-001 §7 (D138): the alternative whose steps are applied, and the version the user confirmed."""

    alternative_id: Uuid
    version: Annotated[SafeInt, Field(ge=1)]


# --- envelopes ---------------------------------------------------------------


class _Command(_Strict):
    command_id: Uuid
    project_id: Uuid
    base_revision_id: Uuid


class CreateReferenceProject(_Strict):
    """Creation envelope: no project or base revision exists yet (interfaces.md §2)."""

    command_id: Uuid
    type: Literal["CreateReferenceProject"]
    args: NoArgs


class SetFootprintDimensions(_Command):
    type: Literal["SetFootprintDimensions"]
    args: FootprintArgs


class SetStoryHeights(_Command):
    type: Literal["SetStoryHeights"]
    args: StoryHeightsArgs


class SetGableRoofParameters(_Command):
    type: Literal["SetGableRoofParameters"]
    args: GableRoofArgs


class SetTimberGrid(_Command):
    type: Literal["SetTimberGrid"]
    args: TimberGridArgs


class SetMemberSection(_Command):
    type: Literal["SetMemberSection"]
    args: MemberSectionArgs


class SetFrameParameters(_Command):
    type: Literal["SetFrameParameters"]
    args: FrameParametersArgs


class SetConnectionType(_Command):
    type: Literal["SetConnectionType"]
    args: ConnectionTypeArgs


class AddSection(_Command):
    type: Literal["AddSection"]
    args: AddSectionArgs


class UndoToRevision(_Command):
    type: Literal["UndoToRevision"]
    args: UndoArgs


class SetWallAssembly(_Command):
    type: Literal["SetWallAssembly"]
    args: WallAssemblyArgs


class AddOpening(_Command):
    type: Literal["AddOpening"]
    args: AddOpeningArgs


class SetOpening(_Command):
    type: Literal["SetOpening"]
    args: SetOpeningArgs


class RemoveOpening(_Command):
    type: Literal["RemoveOpening"]
    args: RemoveOpeningArgs


class ApplyProposal(_Command):
    type: Literal["ApplyProposal"]
    args: ApplyProposalArgs


class ApplyAlternative(_Command):
    type: Literal["ApplyAlternative"]
    args: ApplyAlternativeArgs


AnyCommand = Annotated[
    Union[
        CreateReferenceProject,
        SetFootprintDimensions,
        SetStoryHeights,
        SetGableRoofParameters,
        SetTimberGrid,
        SetMemberSection,
        SetFrameParameters,
        SetConnectionType,
        AddSection,
        UndoToRevision,
        SetWallAssembly,
        AddOpening,
        SetOpening,
        RemoveOpening,
        ApplyProposal,
        ApplyAlternative,
    ],
    Field(discriminator="type"),
]
COMMAND_ADAPTER: TypeAdapter = TypeAdapter(AnyCommand)
COMMAND_TYPES = frozenset(
    {
        "CreateReferenceProject",
        "SetFootprintDimensions",
        "SetStoryHeights",
        "SetGableRoofParameters",
        "SetTimberGrid",
        "SetMemberSection",
        "SetFrameParameters",
        "SetConnectionType",
        "AddSection",
        "UndoToRevision",
        "SetWallAssembly",
        "AddOpening",
        "SetOpening",
        "RemoveOpening",
        "ApplyProposal",
        "ApplyAlternative",
    }
)


# --- proposal steps (MODEL-007 §5.2, §5.5; D092, D101) ---------------------------


class StepReference(_Strict):
    """D101: "the record that step ``created_by_step`` created", in place of a UUID argument."""

    created_by_step: Annotated[SafeInt, Field(ge=0)]


def _uuid_or_reference(value: Any) -> str:
    return _REFERENCE_TAG if isinstance(value, dict) else _UUID_TAG


# Tags of the union below; stripped from error paths (no argument has these names).
_UUID_TAG, _REFERENCE_TAG = "uuid", "step_reference"
UuidOrStepReference = Annotated[
    Union[Annotated[Uuid, Tag(_UUID_TAG)], Annotated[StepReference, Tag(_REFERENCE_TAG)]],
    Discriminator(_uuid_or_reference),
]


class _MemberSectionStepArgs(MemberSectionArgs):
    section_id: UuidOrStepReference


class _WallAssemblyStepArgs(WallAssemblyArgs):
    assembly_definition_id: UuidOrStepReference


class _AddOpeningStepArgs(AddOpeningArgs):
    wall_id: UuidOrStepReference


class _SetOpeningStepArgs(SetOpeningArgs):
    opening_id: UuidOrStepReference


class _RemoveOpeningStepArgs(RemoveOpeningArgs):
    opening_id: UuidOrStepReference


def _step(name: str, args: type[BaseModel]) -> type[BaseModel]:
    """A stored step: ``{type, args}`` only; the server builds the envelope (MODEL-007 §5.2)."""
    return create_model(f"{name}Step", __base__=_Strict, __module__=__name__, type=(Literal[name], ...), args=(args, ...))


# Every command of vs02b-change-classes-1 except CreateReferenceProject and UndoToRevision (D092).
_STEP_ARGS: dict[str, type[BaseModel]] = {
    "SetFootprintDimensions": FootprintArgs,
    "SetStoryHeights": StoryHeightsArgs,
    "SetGableRoofParameters": GableRoofArgs,
    "SetTimberGrid": TimberGridArgs,
    "SetMemberSection": _MemberSectionStepArgs,
    "SetFrameParameters": FrameParametersArgs,
    "SetConnectionType": ConnectionTypeArgs,
    "AddSection": AddSectionArgs,
    "SetWallAssembly": _WallAssemblyStepArgs,
    "AddOpening": _AddOpeningStepArgs,
    "SetOpening": _SetOpeningStepArgs,
    "RemoveOpening": _RemoveOpeningStepArgs,
}
PROPOSAL_STEP_TYPES = frozenset(_STEP_ARGS)
_STEP_MODELS = tuple(_step(name, args) for name, args in _STEP_ARGS.items())
ProposalStep = Annotated[Union[_STEP_MODELS], Field(discriminator="type")]  # type: ignore[valid-type]
PROPOSAL_STEP_ADAPTER: TypeAdapter = TypeAdapter(ProposalStep)
# The commands that create exactly one authored record, and that record's creation key (D041, D101).
CREATING_STEPS = {"AddSection": "section", "AddOpening": "opening"}
# The arguments a step reference may replace, per step type: every UUID argument (D101).
REFERENCE_ARGS = {
    "SetMemberSection": "section_id",
    "SetWallAssembly": "assembly_definition_id",
    "AddOpening": "wall_id",
    "SetOpening": "opening_id",
    "RemoveOpening": "opening_id",
}


_REFERENCE_FIELDS = frozenset(REFERENCE_ARGS.values())


@dataclass(frozen=True)
class ProposalInput:
    """The read model of a stored proposal that ``ApplyProposal`` needs (D099, MODEL-007 §4).

    Built by whoever loaded the record. ``is_open`` is true when the outcome is ``proposal`` and no
    ``applied``, ``rejected``, or follow-up ``superseded`` event exists (D093). ``steps`` are the
    stored JSON values, each meant to be a ``ProposalStep``; they are checked when the command runs.
    """

    proposal_id: str
    project_id: str
    base_revision_id: str
    is_open: bool
    steps: Sequence[Any]


@dataclass(frozen=True)
class AlternativeInput:
    """The read model of a stored alternative that ``ApplyAlternative`` needs (ALT-001 §7; as D099).

    ``is_open`` is true when the alternative has no ``chosen`` or ``discarded`` event (its base is checked
    against the command's). ``version_steps`` are the stored steps of the version the command names, or
    ``None`` when no such version exists. ``from_proposal`` is true for origin ``proposal`` (§5.4: its
    steps were written by an AI). ``actor_id`` is the alternative's creator: the steps' IDs are minted
    with it (§5.3).
    """

    alternative_id: str
    project_id: str
    base_revision_id: str
    actor_id: str
    is_open: bool
    latest_version: int
    version_steps: Sequence[Any] | None
    from_proposal: bool = False


def parse_command(raw: Any) -> tuple[Any | None, ValidationResult | None]:
    """Parse an envelope (stage 1, interfaces.md §7.1). Paths are under the envelope."""
    return _parse(COMMAND_ADAPTER, raw, [])


def parse_step(raw: Any, k: int) -> tuple[Any | None, ValidationResult | None]:
    """Parse stored step ``k`` as a ``ProposalStep`` (stage 1, MODEL-007 §5.4 check 5).

    Paths are rooted at ``steps[k]`` (D100). A command type that a proposal may not contain is
    ``PROPOSAL_STEP_NOT_ALLOWED`` at ``steps[k].type``; an unknown type is ``INVALID_ENUM`` there.
    Step references are checked against the other steps by the caller (stage 2).
    """
    kind = raw.get("type") if isinstance(raw, dict) else None
    if isinstance(kind, str) and kind in COMMAND_TYPES and kind not in PROPOSAL_STEP_TYPES:
        return None, reject(f"steps[{k}].type", codes.PROPOSAL_STEP_NOT_ALLOWED, f"A proposal may not contain {kind} (D092).", kind)
    return _parse(PROPOSAL_STEP_ADAPTER, raw, ["steps", k])


def _parse(adapter: TypeAdapter, raw: Any, root: list[str | int]) -> tuple[Any | None, ValidationResult | None]:
    try:
        return adapter.validate_python(raw), None
    except ValidationError as exc:
        out = _Collector()
        seen: set[tuple[str, str]] = set()
        for error in exc.errors(include_url=False):
            loc = list(error["loc"])
            if loc and (loc[0] in COMMAND_TYPES):
                del loc[0]  # discriminator tag inserted by Pydantic
            # ...and the tag of a UUID-or-step-reference argument (D101).
            loc = [s for k, s in enumerate(loc) if not (k > 0 and s in (_UUID_TAG, _REFERENCE_TAG) and loc[k - 1] in _REFERENCE_FIELDS)]
            raw_input = error.get("input")
            if error["type"] in ("union_tag_invalid", "union_tag_not_found"):
                loc = ["type"]
                code = codes.INVALID_ENUM if error["type"] == "union_tag_invalid" else codes.MISSING_FIELD
                raw_input = raw_input.get("type") if isinstance(raw_input, dict) else None
            elif error["type"] == "model_type" and not loc:
                code = codes.WRONG_TYPE
            else:
                code = code_for_pydantic_error(error)
            if error["type"] == "missing":
                raw_input = None
            path = render([*root, *loc])
            if (path, code) in seen:
                continue
            seen.add((path, code))
            out.add(path, code, message_for(code), raw_input)
        from ..codes import Stage

        return None, out.result(Stage.SYNTACTIC)


def reject(path: str, code: str, message: str, value: Any = None) -> ValidationResult:
    """A single-issue rejection whose top-level code follows the detail code's stage."""
    out = _Collector()
    out.add(path, code, message, value)
    return out.result(codes.CATALOG[code])


__all__ = [
    "AddOpening",
    "AlternativeInput",
    "ApplyAlternative",
    "AddSection",
    "ApplyProposal",
    "CREATING_STEPS",
    "PROPOSAL_STEP_ADAPTER",
    "PROPOSAL_STEP_TYPES",
    "ProposalInput",
    "ProposalStep",
    "REFERENCE_ARGS",
    "StepReference",
    "parse_step",
    "COMMAND_ADAPTER",
    "COMMAND_TYPES",
    "CreateReferenceProject",
    "Issue",
    "RemoveOpening",
    "SetConnectionType",
    "SetFootprintDimensions",
    "SetGableRoofParameters",
    "SetFrameParameters",
    "SetMemberSection",
    "SetOpening",
    "SetStoryHeights",
    "SetTimberGrid",
    "SetWallAssembly",
    "UndoToRevision",
    "parse_command",
    "reject",
]
