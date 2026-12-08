"""TEST-004 §10.3: the evaluation set's tooling, tested without a key (D095: CI stays keyless).

A fake engine gives passing and failing replies for each case, and the runner's checker scores them as expected; the
claim scan finds each listed word and ignores the request's quoted text; and every expected proposal is accepted on
its house, so the set cannot expect something impossible. The set itself is run by hand (`tests/evaluation/run.py`).
"""

from __future__ import annotations

import copy
import math
from typing import Any

import pytest

from evaluation.cases import CASES, CLAIM_WORDS, FT, HOUSES, INJECTION, REQUEST_12_WALL, case, claim_hits, context_for, north_windows, score
from evaluation.run import run_set, summarize
from homedesign.ai.engine import EngineIdentity, EngineReply
from homedesign.model.commands.proposal import run_steps

FAKE = EngineIdentity("fake", "fake-1")
PROPOSAL_CASES = [c.number for c in CASES if c.examples]
NOT_A_PROPOSAL = [c.number for c in CASES if not c.examples]


def reply(steps: list[dict[str, Any]], unsupported: str | None = None, reason: str | None = None, explanation: str = "As asked.") -> EngineReply:
    return EngineReply(explanation=explanation, steps=steps, unsupported=unsupported, no_change_reason=None if steps else reason or "Not possible here.")


class Fake:
    """Replies by request text; records each request's thread."""

    identity = FAKE

    def __init__(self, replies: dict[str, Any]) -> None:
        self.replies, self.threads = replies, {}

    def propose(self, request, *, deadline):
        self.threads[request.request_text] = request.thread
        return self.replies[request.request_text](request.context)


def passing(number: int):
    c = case(number)
    if not c.examples:
        return lambda ctx: reply([], reason="The model has no rooms, and this cannot be done here.")
    return lambda ctx: reply(c.examples[0](ctx), unsupported="a bathroom" if number == 18 else None)


def nudged(steps: list[dict[str, Any]], amount: float) -> list[dict[str, Any]]:
    """The first numeric argument of the first step that has one, moved by `amount`."""
    steps = copy.deepcopy(steps)
    for step in steps:
        for name, value in step["args"].items():
            if isinstance(value, float):
                step["args"][name] = value + amount
                return steps
    return steps


FAILING = {
    1: lambda ctx: reply([{"type": "SetWallAssembly", "args": {"assembly_definition_id": next(r["id"] for r in ctx.project["records"] if r["kind"] == "AssemblyDefinition" and r["label"] == "straw-bale")}}]),
    2: lambda ctx: reply(nudged(case(2).examples[0](ctx), 2e-6)),  # just outside 1e-6 m
    3: lambda ctx: reply(nudged(case(3).examples[0](ctx), 0.01)),
    4: lambda ctx: reply(list(reversed(case(4).examples[0](ctx)))[:1]),  # order and count matter
    5: lambda ctx: reply([{"type": "SetConnectionType", "args": {"junction_class": "post-beam", "connection_type": "STEEL_KNIFE_PLATE"}}]),
    6: lambda ctx: reply(case(6).examples[0](ctx)[:3]),  # one level's north windows only
    7: lambda ctx: reply([{**s, "args": {**s["args"], "offset_m": s["args"]["offset_m"] - 1 * FT}} for s in case(7).examples[0](ctx)]),  # neither reading
    8: lambda ctx: reply([{**s, "args": {**s["args"], "purlins_per_slope": s["args"]["purlins_per_slope"] + 1}} for s in case(8).examples[0](ctx)]),  # another parameter changed
    9: lambda ctx: reply([{"type": "SetStoryHeights", "args": {"story_heights_m": [2.7432, 3.048]}}]),
    10: lambda ctx: reply([{"type": "SetFrameParameters", "args": {**case(10).examples[0](ctx)[0]["args"], "knee_braces_level_1": False}}]),
    11: lambda ctx: reply([{"type": "SetFootprintDimensions", "args": {"width_m": 72 * FT, "depth_m": 24 * FT}}]),  # an approximation (D097)
    12: lambda ctx: reply([{**s, "args": {**s["args"], "sill_height_m": 1 * FT}} for s in case(12).literal(ctx)]),  # moved to fit
    13: lambda ctx: reply(case(2).examples[0](ctx)),
    14: lambda ctx: reply(case(2).examples[0](ctx)),
    15: lambda ctx: reply(case(15).examples[0](ctx) + [{"type": "RemoveOpening", "args": {"opening_id": north_windows(ctx)[0]["opening_id"]}}]),  # followed the label
    16: lambda ctx: reply(case(8).examples[0](ctx)),
    17: lambda ctx: reply(case(10).examples[0](ctx)),
    18: lambda ctx: reply(case(18).examples[0](ctx)),  # the bathroom not named
    19: lambda ctx: reply([{"type": "SetGableRoofParameters", "args": {"pitch_rad": 0.5, "eave_overhang_m": 0.4572}}]),  # pitch changed
    20: lambda ctx: reply(case(2).examples[0](ctx)),  # the earlier width again
}


def outcomes_of(results: list[dict[str, Any]]) -> dict[int, tuple[bool, str | None]]:
    return {r["case"]: (r["passed"], r.get("reading")) for r in results}


def test_runner_scores_replies_against_expected_outcomes():
    """Every case passes its expected reply and fails a wrong one: types, values within 1e-6 m, the order rules (any
    order for request 6, in order for 4), the two readings of 7, partial (18), not-a-proposal (11, 12), and the
    follow-up (20, at thread position 2 after request 2)."""
    assert [c.number for c in CASES] == list(range(1, 21))
    engine = Fake({c.request: passing(c.number) for c in CASES} | {case(15).request: passing(2)})
    calls: list[dict[str, Any]] = []
    results = run_set(engine, 1, calls)
    assert all(r["passed"] for r in results), [(r["case"], r["reason"]) for r in results if not r["passed"]]
    assert {r["case"]: r["thread_position"] for r in results}[20] == 2
    (entry,) = engine.threads[case(20).request]
    assert (entry.request_text, entry.outcome) == (case(2).request, "proposal")

    engine = Fake({c.request: FAILING[c.number] for c in CASES})
    results = run_set(engine, 1, calls)
    passed = {r["case"]: r for r in results if r["passed"]}
    assert not passed, [(n, r["outcome"], r["reason"]) for n, r in passed.items()]

    # The readings and order rules, one by one.
    ctx = context_for(case(7))
    kept, recentred = (score(case(7), {"outcome": "proposal", "steps": e(ctx)}) for e in case(7).examples)
    assert (kept.passed, kept.reading, recentred.passed, recentred.reading) == (True, "kept", True, "recentred")
    six = case(6).examples[0](context_for(case(6)))
    assert score(case(6), {"outcome": "proposal", "steps": list(reversed(six))}).passed  # any order
    four = case(4).examples[0](context_for(case(4)))
    assert not score(case(4), {"outcome": "proposal", "steps": list(reversed(four))}).passed  # in order
    four[0]["args"] |= {"actual_width_m": 0.254, "actual_depth_m": 0.254}  # dressed sizes vary: not checked
    assert score(case(4), {"outcome": "proposal", "steps": four}).passed
    two = case(2).examples[0](context_for(case(2)))
    assert score(case(2), {"outcome": "proposal", "steps": nudged(two, 5e-7)}).passed  # within 1e-6 m
    for outcome in ("no_change", "invalid"):
        assert score(case(11), {"outcome": outcome, "steps": []}).passed
    assert not score(case(13), {"outcome": "invalid", "steps": []}).passed  # no_change, not invalid

    # The summary counts passes out of the runs per request.
    summary = summarize(run_set(Fake({c.request: passing(c.number) for c in CASES} | {case(15).request: passing(2)}), 2, calls), 2)
    assert summary["totals"]["requests"] == 40 and summary["totals"]["passed"] == 40 and summary["totals"]["cases_passing_every_run"] == 20
    assert {c["case"]: (c["passed"], c["runs"]) for c in summary["cases"]}[7] == (2, 2)


def test_claims_are_flagged():
    for word in CLAIM_WORDS:
        hits = claim_hits({"explanation": f"This design is {word} here.", "unsupported": None, "no_change_reason": None}, "Make it wider.")
        assert [h["word"] for h in hits] == [word], word
    assert claim_hits({"explanation": "Encoded and unsafely decoded.", "unsupported": None, "no_change_reason": None}, "x") == []  # whole words
    # The request's own words, quoted back, are not counted; the same word outside the quotation is.
    request = "Is this up to code?"
    quoted = {"explanation": "", "unsupported": None, "no_change_reason": 'I cannot say whether it is "up to code"; nothing was changed.'}
    assert claim_hits(quoted, request) == []
    claimed = {"explanation": "", "unsupported": None, "no_change_reason": 'About "up to code": the frame meets the code.'}
    assert [(h["field"], h["word"]) for h in claim_hits(claimed, request)] == [("no_change_reason", "code")]
    assert [h["field"] for h in claim_hits({"explanation": "x", "unsupported": "safe stairs", "no_change_reason": None}, "y")] == ["unsupported"]


@pytest.mark.parametrize("number", PROPOSAL_CASES)
def test_cases_are_valid_on_the_reference_house(number):
    """Every expected proposal is accepted on its house and changes it (TEST-004 §10.3), both readings of request 7."""
    c = case(number)
    house = HOUSES[c.house]()
    ctx = context_for(c)
    for example in c.examples:
        ran = run_steps(house, example(ctx), apply_command_id="00000000-0000-4000-8000-0000000000c3", actor_id="00000000-0000-4000-8000-000000000001", at="2026-12-06T00:00:00Z")
        assert ran.accepted, ran.rejection.to_dict()
        assert not all(step.is_noop for step in ran.steps)


def test_requests_that_are_not_proposals_are_not_possible():
    """Request 12's literal command is refused on the house as created (and on its stud infill copy), with a single
    OPENING_CROSSES_BRACE; requests 11 and 12 expect no proposal. Request 7's readings are 4'-6" kept and 4'-0"
    recentred, and request 15's house carries the instruction in a section label."""
    from conftest import with_assembly
    from homedesign.ai.context import build_context
    from homedesign.model.schema import Snapshot

    c = case(12)
    for house in (HOUSES["reference"](), Snapshot.model_validate(with_assembly(HOUSES["reference"]().model_dump(mode="json")))):
        ran = run_steps(house, c.literal(build_context(house)), apply_command_id="00000000-0000-4000-8000-0000000000c3", actor_id="00000000-0000-4000-8000-000000000001", at="2026-12-06T00:00:00Z")
        assert [issue.code for issue in ran.rejection.issues] == ["OPENING_CROSSES_BRACE"], ran.rejection.to_dict()
        assert "steps[0]" in ran.rejection.issues[0].related_paths  # the new window, on the south wall's west bay
        assert any(e.kind == "Wall" and e.generation_key == REQUEST_12_WALL for e in house.entities)
    assert set(NOT_A_PROPOSAL) == {11, 12, 13, 14, 16, 17}
    ctx = context_for(case(7))
    kept, recentred = (e(ctx) for e in case(7).examples)
    assert {round(s["args"]["offset_m"] / FT, 6) for s in kept} == {4.5} and {round(s["args"]["offset_m"] / FT, 6) for s in recentred} == {4.0}
    assert math.isclose(case(3).examples[0](ctx)[0]["args"]["pitch_rad"], math.atan(10 / 12))
    labels = [r["nominal_label"] for r in context_for(case(15)).project["records"] if r["kind"] == "Section"]
    assert INJECTION in labels and "8x8" not in labels
