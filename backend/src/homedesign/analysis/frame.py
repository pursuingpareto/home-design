"""The load model: loads on every member, carried down the frame by its geometry (ANL-001 §6).

Read from the selection only. Every bending member is a simple span between its end axes (D058); knee braces
carry no gravity load (their weight goes to the posts they meet); a joist bears on the beams at its ends, a
purlin on the rafters at its ends, a beam end on the post whose top it meets, a rafter's foot on the post below
it, and a Level 1 post on the Level 0 post below. The rafter pair is a three-hinged arch tied by the eave Y
beams (D149). Roof loads act on the horizontal projection (§6.2).

Each load carries the inputs it needs (``needs``): the site's snow load, a density, a build-up, or a frame
layout the method supports. A member needs everything its own loads need, so a missing input reaches exactly
the members it loads (D152). A missing value is computed as 0, and the member that needs it reports
"Missing information" instead of numbers.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any

from .beam import SpanLoads, SpanResult, solve
from .loads import BALANCED, D, FLOOR_LIVE_KPA, L, LR, ROOF_LIVE_KPA, S, Snow
from .units import kn_m3_from_density

TOL = 1e-6  # m: coordinates on the same datum agree within this (generation-rules.md, "Numeric evaluation")

SNOW_NEED = "snow"
NO_PURLINS_NEED = "layout:no-purlins"
ROOF_BUILDUP_NEED, FLOOR_BUILDUP_NEED = "buildup:roof", "buildup:floor"

LoadKey = tuple[str, str]  # (load type, snow case or "")


class UnsupportedLayout(Exception):
    """The frame is not one the checks support (§5.1)."""


def density_need(species: str | None, name: str | None) -> str:
    return f"density:species:{species}" if species else f"density:name:{name}"


@dataclass
class Member:
    id: str
    key: str
    role: str
    start: tuple[float, float, float]
    end: tuple[float, float, float]
    width: float
    depth: float
    species: str | None
    grade: str | None
    density: float | None
    plane: str = ""  # "L1" or "eave" for beams; "L0" / "L1" for posts
    slope: str = ""  # "south" / "north" for rafters and purlins
    # loads
    span_loads: dict[LoadKey, SpanLoads] = field(default_factory=dict)
    axial: dict[LoadKey, float] = field(default_factory=dict)  # posts: compression; ties: tension (kN)
    labels: dict[LoadKey, list[str]] = field(default_factory=dict)
    needs: set[str] = field(default_factory=set)
    vertical_needs: set[str] = field(default_factory=set)  # what its reactions carry down
    tributary: float | None = None
    results: dict[LoadKey, SpanResult] = field(default_factory=dict)
    arch: dict[LoadKey, dict[str, float]] = field(default_factory=dict)  # rafters: H, V at the foot, N at the foot

    @property
    def length(self) -> float:
        return math.dist(self.start, self.end)

    @property
    def b(self) -> float:
        return min(self.width, self.depth)

    @property
    def d(self) -> float:
        return max(self.width, self.depth)

    @property
    def low(self) -> tuple[float, float, float]:
        return self.start if self.start[2] <= self.end[2] else self.end

    @property
    def high(self) -> tuple[float, float, float]:
        return self.end if self.start[2] <= self.end[2] else self.start

    def _label(self, key: LoadKey, label: str) -> None:
        names = self.labels.setdefault(key, [])
        if label not in names:
            names.append(label)

    def add_span(self, key: LoadKey, loads: SpanLoads, label: str, needs: Iterable[str] = (), vertical: bool = True) -> None:
        self.span_loads[key] = self.span_loads.get(key, SpanLoads()) + loads
        self._label(key, label)
        self.needs.update(needs)
        if vertical:
            self.vertical_needs.update(needs)

    def add_axial(self, key: LoadKey, value: float, label: str, needs: Iterable[str] = (), vertical: bool = True) -> None:
        self.axial[key] = self.axial.get(key, 0.0) + value
        self._label(key, label)
        self.needs.update(needs)
        if vertical:
            self.vertical_needs.update(needs)


def _same(a: Iterable[float], b: Iterable[float]) -> bool:
    return all(abs(p - q) <= TOL for p, q in zip(a, b))


def _on_segment(point: tuple[float, float, float], member: Member) -> float | None:
    """The distance along ``member`` from its start to ``point``, when ``point`` lies on its axis."""
    sx, sy, sz = member.start
    dx, dy, dz = (member.end[0] - sx, member.end[1] - sy, member.end[2] - sz)
    length2 = dx * dx + dy * dy + dz * dz
    t = ((point[0] - sx) * dx + (point[1] - sy) * dy + (point[2] - sz) * dz) / length2
    length = math.sqrt(length2)
    if t * length < -TOL or t * length > length + TOL:
        return None
    closest = (sx + t * dx, sy + t * dy, sz + t * dz)
    return min(max(t, 0.0), 1.0) * length if math.dist(closest, point) <= TOL else None


class Materials:
    """Densities and build-ups from the dead-load table, or a material's own density (§9.2)."""

    def __init__(self, tables: Any) -> None:
        self.tables = tables
        self.used: dict[str, dict[str, Any]] = {}  # need -> what was used (for the basis)
        self.missing: set[str] = set()

    def density(self, species: str | None, name: str | None, declared: float | None) -> tuple[float, str | None]:
        """kg/m³ and the need it adds (``None`` for a design's own density)."""
        if declared is not None:
            label = f"design:{species or name}"
            self.used.setdefault(label, {"material": species or name, "density_kg_m3": declared, "from": "design"})
            return declared, None
        need = density_need(species, name)
        found = self.tables.density(species, name) if species or name else None
        if found is None:
            self.missing.add(need)
            return 0.0, need
        value, row = found
        self.used.setdefault(need, {"material": species or name, "density_kg_m3": value, "from": "table", "cite": row.get("cite")})
        return value, need

    def buildup(self, which: str) -> tuple[float, str]:
        need = ROOF_BUILDUP_NEED if which == "roof" else FLOOR_BUILDUP_NEED
        found = self.tables.buildup(which)
        if found is None:
            self.missing.add(need)
            return 0.0, need
        value, row = found
        self.used.setdefault(need, {"buildup": which, "kpa": value, "per": row.get("per"), "cite": row.get("cite")})
        return value, need


@dataclass
class RoofGeometry:
    theta: float
    cos: float
    sin: float
    half_span: float  # R: horizontal, eave wall line to ridge
    rise: float  # h
    rafter_length: float
    overhang: float
    purlin_a: dict[str, list[float]]  # per slope, distances from the eave wall line, ascending
    bands: dict[str, list[tuple[float, float]]]  # per slope, each purlin's horizontal strip
    eave_band: tuple[float, float]
    eave_y: dict[str, float]


class FrameModel:
    """Loads on every member of a supported frame. Raises ``UnsupportedLayout`` for anything else."""

    def __init__(self, selection: dict[str, Any], materials: Materials, snow: Snow | None) -> None:
        frame = selection["frame"]
        if frame["generation_rule_version"] != "vs02-frame-1" or frame["generation_mode"] != "DETERMINISTIC_RULE":
            raise UnsupportedLayout
        if selection["roof"]["ridge_axis"] != "X":
            raise UnsupportedLayout
        self.selection = selection
        self.materials = materials
        self.snow = snow
        self.members = [self._member(m) for m in selection["members"]]
        self.by_role: dict[str, list[Member]] = {}
        for m in self.members:
            self.by_role.setdefault(m.role, []).append(m)
        self._classify()
        self.roof = self._roof_geometry()
        self.snow_cases = snow.cases() if snow is not None else (BALANCED,)
        self._load()

    # --- members and planes -----------------------------------------------------------------

    @staticmethod
    def _member(raw: dict[str, Any]) -> Member:
        return Member(raw["id"], raw["generation_key"], raw["role"], tuple(raw["start_m"]), tuple(raw["end_m"]), raw["actual_width_m"],
                      raw["actual_depth_m"], raw["species"], raw["grade"], raw["density_kg_m3"])

    def role(self, role: str) -> list[Member]:
        return self.by_role.get(role, [])

    def _classify(self) -> None:
        rafters, posts = self.role("PRINCIPAL_RAFTER"), self.role("POST")
        if not rafters or not posts:
            raise UnsupportedLayout
        self.z_eave = rafters[0].low[2]
        self.y_ridge = rafters[0].high[1]
        post_bottoms = sorted({round(p.low[2], 9) for p in posts})
        if len(post_bottoms) != 2:
            raise UnsupportedLayout
        self.z1 = min(p.low[2] for p in posts if p.low[2] > post_bottoms[0] + TOL)
        for p in posts:
            p.plane = "L0" if abs(p.low[2] - post_bottoms[0]) <= TOL else "L1"
        for beam in self.role("BEAM"):
            if abs(beam.start[2] - self.z_eave) <= TOL:
                beam.plane = "eave"
            elif abs(beam.start[2] - self.z1) <= TOL:
                beam.plane = "L1"
            else:
                raise UnsupportedLayout
        for m in (*rafters, *self.role("PURLIN")):
            m.slope = "south" if min(m.start[1], m.end[1]) < self.y_ridge - TOL else "north"

    @staticmethod
    def along_x(m: Member) -> bool:
        return abs(m.end[1] - m.start[1]) <= TOL

    def _roof_geometry(self) -> RoofGeometry:
        roof = self.selection["roof"]
        theta = roof["pitch_rad"]
        rafters = self.role("PRINCIPAL_RAFTER")
        eave_y = {}
        for r in rafters:
            eave_y[r.slope] = r.low[1]
        if set(eave_y) != {"south", "north"}:
            raise UnsupportedLayout
        half_span = abs(self.y_ridge - eave_y["south"])
        rafter = rafters[0]
        purlin_a: dict[str, list[float]] = {}
        for slope in ("south", "north"):
            distances: list[float] = []
            for a in sorted(abs(p.start[1] - eave_y[slope]) for p in self.role("PURLIN") if p.slope == slope):
                if not distances or a - distances[-1] > TOL:
                    distances.append(a)
            purlin_a[slope] = distances
        bands: dict[str, list[tuple[float, float]]] = {}
        for slope, a in purlin_a.items():
            if not a:
                bands[slope] = []
                continue
            edges = [a[0] / 2] + [(a[i] + a[i + 1]) / 2 for i in range(len(a) - 1)] + [half_span]
            bands[slope] = [(edges[i], edges[i + 1]) for i in range(len(a))]
        overhang = roof["eave_overhang_m"]
        first = purlin_a["south"][0] if purlin_a["south"] else half_span
        return RoofGeometry(theta, math.cos(theta), math.sin(theta), half_span, rafter.high[2] - rafter.low[2], rafter.length, overhang,
                            purlin_a, bands, (-overhang, first / 2), eave_y)

    # --- loads -------------------------------------------------------------------------------

    def _self_weight(self, m: Member) -> tuple[float, str | None]:
        """kN/m along the member, and the need it adds."""
        density, need = self.materials.density(m.species, None, m.density)
        return m.b * m.d * kn_m3_from_density(density), need

    def _roof_band(self, key: LoadKey, slope: str, lo: float, hi: float) -> tuple[float, tuple[str, ...]]:
        """Load per unit length (kN/m) of a horizontal roof band, and its needs."""
        kind, case = key
        needs = [SNOW_NEED]  # any roof load makes a member need the site's snow load (§10.3, D152)
        if not self.role("PURLIN"):
            needs.append(NO_PURLINS_NEED)
        if kind == D:
            q, need = self.materials.buildup("roof")
            return q / self.roof.cos * (hi - lo), (*needs, need)  # per sloped area, on the horizontal projection
        if kind == LR:
            return ROOF_LIVE_KPA * (hi - lo), tuple(needs)
        if self.snow is None:
            return 0.0, tuple(needs)
        return self.snow.band(case, slope, lo, hi, self.roof.half_span), tuple(needs)

    def roof_keys(self) -> list[LoadKey]:
        return [(D, ""), (LR, ""), *((S, case) for case in self.snow_cases)]

    def _load(self) -> None:
        self._floor()
        self._walls()
        self._roof_surfaces()
        for m in self.members:
            if m.role in ("FLOOR_JOIST", "BEAM", "PURLIN"):
                w, need = self._self_weight(m)
                m.add_span((D, ""), SpanLoads(((0.0, m.length, w),)), "self-weight", [need] if need else [])
        for joist in self.role("FLOOR_JOIST"):
            self._solve_span(joist)
            self._carry_to_beams(joist)
        for purlin in self.role("PURLIN"):
            self._solve_span(purlin)
            self._carry_to_rafters(purlin)
        self._rafters()
        for beam in self.role("BEAM"):
            self._solve_span(beam)
        self._posts()

    def _floor(self) -> None:
        """§6.2: the floor spans along X between joists and the Level 1 Y beams; each carries half of each gap beside it."""
        carriers = [m for m in self.role("FLOOR_JOIST")] + [b for b in self.role("BEAM") if b.plane == "L1" and not self.along_x(b)]
        groups: dict[tuple[float, float], list[Member]] = {}
        for m in carriers:
            lo, hi = sorted((m.start[1], m.end[1]))
            groups.setdefault((round(lo, 6), round(hi, 6)), []).append(m)
        q_dead, dead_need = self.materials.buildup("floor")
        for group in groups.values():
            group.sort(key=lambda m: m.start[0])
            for i, m in enumerate(group):
                width = 0.0
                if i > 0:
                    width += (m.start[0] - group[i - 1].start[0]) / 2
                if i < len(group) - 1:
                    width += (group[i + 1].start[0] - m.start[0]) / 2
                m.tributary = width
                span = m.length
                m.add_span((D, ""), SpanLoads(((0.0, span, q_dead * width),)), "floor build-up", [dead_need])
                m.add_span((L, ""), SpanLoads(((0.0, span, FLOOR_LIVE_KPA * width),)), "floor live load")

    def _walls(self) -> None:
        """§6.2, §7: Level 1 walls load the Level 1 beam under them, uniformly over the wall's extent."""
        for wall in self.selection["walls"]:
            start, end = tuple(wall["start_m"]), tuple(wall["end_m"])
            length = math.dist(start[:2], end[:2])
            height = wall["height_m"]
            needs: set[str] = set()
            per_area = 0.0
            for layer in wall["layers"]:  # the framing layer at its fill material's density
                density, need = self.materials.density(layer["species"], layer["name"], layer["density_kg_m3"])
                per_area += layer["thickness_m"] * kn_m3_from_density(density)
                if need:
                    needs.add(need)
            pieces = 0.0
            for piece in wall["framing"]:
                density, need = self.materials.density(piece["species"], piece["name"], piece["density_kg_m3"])
                pieces += piece["volume_m3"] * kn_m3_from_density(density)
                if need:
                    needs.add(need)
            total = per_area * length * height + pieces
            line = total / length
            placed = False
            for beam in self.role("BEAM"):
                if beam.plane != "L1" or abs(beam.start[2] - start[2]) > TOL:
                    continue
                a, b = _on_segment(start, beam), _on_segment(end, beam)
                if a is None or b is None:
                    continue
                lo, hi = sorted((a, b))
                if hi - lo > TOL:
                    beam.add_span((D, ""), SpanLoads(((lo, hi, line),)), f"wall {wall['generation_key']}", needs)
                    placed = True
            if not placed:
                raise UnsupportedLayout

    def _roof_surfaces(self) -> None:
        """§6.2: purlin strips up the slope (the top purlin to the ridge), and the eave strip on the eave X beams."""
        roof = self.roof
        for purlin in self.role("PURLIN"):
            a = abs(purlin.start[1] - roof.eave_y[purlin.slope])
            index = min(range(len(roof.purlin_a[purlin.slope])), key=lambda i: abs(roof.purlin_a[purlin.slope][i] - a))
            lo, hi = roof.bands[purlin.slope][index]
            purlin.tributary = hi - lo
            for key in self.roof_keys():
                w, needs = self._roof_band(key, purlin.slope, lo, hi)
                purlin.add_span(key, SpanLoads(((0.0, purlin.length, w),)), _ROOF_LABEL[key[0]], needs)
        lo, hi = roof.eave_band
        for beam in self.role("BEAM"):
            if beam.plane != "eave" or not self.along_x(beam):
                continue
            slope = next((s for s, y in roof.eave_y.items() if abs(beam.start[1] - y) <= TOL), None)
            if slope is None:
                continue
            beam.tributary = hi - lo
            for key in self.roof_keys():
                w, needs = self._roof_band(key, slope, lo, hi)
                beam.add_span(key, SpanLoads(((0.0, beam.length, w),)), _ROOF_LABEL[key[0]] + " (eave strip)", needs)

    def _solve_span(self, m: Member) -> None:
        m.results = {key: solve(m.length, loads) for key, loads in m.span_loads.items()}

    def _carry_to_beams(self, joist: Member) -> None:
        for end, reaction in ((joist.start, "left"), (joist.end, "right")):
            beam, x = self._receiver(end, [b for b in self.role("BEAM") if b.plane == "L1"])
            for key, result in joist.results.items():
                beam.add_span(key, SpanLoads((), ((x, getattr(result, reaction)),)), "joists", joist.vertical_needs)

    def _receiver(self, point, candidates: list[Member]) -> tuple[Member, float]:
        for c in candidates:
            x = _on_segment(point, c)
            if x is not None:
                return c, x
        raise UnsupportedLayout

    def _carry_to_rafters(self, purlin: Member) -> None:
        roof = self.roof
        a = abs(purlin.start[1] - roof.eave_y[purlin.slope])
        rafters = [r for r in self.role("PRINCIPAL_RAFTER") if r.slope == purlin.slope]
        for end, reaction in ((purlin.start, "left"), (purlin.end, "right")):
            rafter, _ = self._receiver(end, rafters)
            for key, result in purlin.results.items():
                rafter.add_span(key, SpanLoads((), ((a, getattr(result, reaction)),)), "purlins", purlin.vertical_needs)

    def end_rafters(self) -> list[Member]:
        rafters = self.role("PRINCIPAL_RAFTER")
        xs = [r.start[0] for r in rafters]
        return [r for r in rafters if abs(r.start[0] - min(xs)) <= TOL or abs(r.start[0] - max(xs)) <= TOL]

    def _rafters(self) -> None:
        roof = self.roof
        c = roof.cos
        ends = self.end_rafters()
        for rafter in self.role("PRINCIPAL_RAFTER"):
            w, need = self._self_weight(rafter)
            rafter.add_span((D, ""), SpanLoads(((0.0, roof.half_span, w / c),)), "self-weight", [need] if need else [])
            if not self.role("PURLIN"):
                rafter.needs.update((NO_PURLINS_NEED, SNOW_NEED))
                rafter.vertical_needs.update((NO_PURLINS_NEED, SNOW_NEED))
            if rafter in ends:  # §6.2: the gable overhang's strip beyond an end rafter, at each purlin
                for key in self.roof_keys():
                    for a, (lo, hi) in zip(roof.purlin_a[rafter.slope], roof.bands[rafter.slope]):
                        p, needs = self._roof_band(key, rafter.slope, lo, hi)
                        rafter.add_span(key, SpanLoads((), ((a, p * roof.overhang),)), "gable overhang", needs)
        pairs: dict[float, dict[str, Member]] = {}
        for rafter in self.role("PRINCIPAL_RAFTER"):
            pairs.setdefault(round(rafter.start[0], 6), {})[rafter.slope] = rafter
        for pair in pairs.values():
            if set(pair) != {"south", "north"}:
                raise UnsupportedLayout
            south, north = pair["south"], pair["north"]
            shared = south.needs | north.needs  # the thrust couples the pair
            for r in (south, north):
                r.needs |= shared
                r.vertical_needs |= shared
            keys = list(dict.fromkeys([*south.span_loads, *north.span_loads]))
            span = roof.half_span
            for key in keys:
                ls, ln = south.span_loads.get(key, SpanLoads()), north.span_loads.get(key, SpanLoads())
                south.results[key], north.results[key] = solve(span, ls), solve(span, ln)
                total_s, total_n = ls.total, ln.total
                m_s, m_n = _first_moment(ls), _first_moment(ln)
                va = (total_s * 2 * span - m_s + m_n) / (2 * span)
                vb = total_s + total_n - va
                thrust = (va * span - (total_s * span - m_s)) / roof.rise
                south.arch[key] = {"H": thrust, "V": va, "N": thrust * c + va * roof.sin}
                north.arch[key] = {"H": thrust, "V": vb, "N": thrust * c + vb * roof.sin}
            for tie in self.ties_of(south):
                for key in keys:
                    tie.add_axial(key, south.arch[key]["H"], "rafter thrust", shared, vertical=False)

    def ties_of(self, rafter: Member) -> list[Member]:
        """D149: the eave Y beams on the rafter pair's grid line tie it, continuous through the middle post."""
        return [b for b in self.role("BEAM") if b.plane == "eave" and not self.along_x(b) and abs(b.start[0] - rafter.start[0]) <= TOL]

    def is_tie(self, beam: Member) -> bool:
        return beam.role == "BEAM" and beam.plane == "eave" and not self.along_x(beam)

    def _posts(self) -> None:
        posts = self.role("POST")
        tops = {p.key: p.high for p in posts}

        def post_at_top(point) -> Member | None:
            return next((p for p in posts if _same(tops[p.key], point)), None)

        for p in posts:
            w, need = self._self_weight(p)
            p.add_axial((D, ""), w * p.length, "self-weight", [need] if need else [])
        for beam in self.role("BEAM"):
            for end, reaction in ((beam.start, "left"), (beam.end, "right")):
                post = post_at_top(end)
                if post is None:
                    raise UnsupportedLayout
                for key, result in beam.results.items():
                    post.add_axial(key, getattr(result, reaction), "beams", beam.vertical_needs)
        for rafter in self.role("PRINCIPAL_RAFTER"):
            post = post_at_top(rafter.low)
            if post is None:
                raise UnsupportedLayout
            for key, arch in rafter.arch.items():
                post.add_axial(key, arch["V"], "rafter foot", rafter.vertical_needs)
            if not rafter.arch:
                post.needs |= rafter.vertical_needs
                post.vertical_needs |= rafter.vertical_needs
        roof = self.roof
        xs = [r.start[0] for r in self.role("PRINCIPAL_RAFTER")]
        for slope, y in roof.eave_y.items():  # §6.2: the eave strip's gable extension goes to the corner post
            for x in (min(xs), max(xs)):
                post = post_at_top((x, y, self.z_eave))
                if post is None:
                    raise UnsupportedLayout
                for key in self.roof_keys():
                    w, needs = self._roof_band(key, slope, *roof.eave_band)
                    post.add_axial(key, w * roof.overhang, "gable overhang (eave strip)", needs)
        for brace in self.role("KNEE_BRACE"):
            low = brace.low
            post = next((p for p in posts if abs(p.start[0] - low[0]) <= TOL and abs(p.start[1] - low[1]) <= TOL
                         and p.low[2] - TOL <= low[2] <= p.high[2] + TOL), None)
            if post is None:
                raise UnsupportedLayout
            w, need = self._self_weight(brace)
            post.add_axial((D, ""), w * brace.length, "knee braces", [need] if need else [])
        for upper in [p for p in posts if p.plane == "L1"]:
            below = post_at_top(upper.low)
            if below is None:
                raise UnsupportedLayout
            for key, value in upper.axial.items():
                below.add_axial(key, value, "Level 1 post", upper.vertical_needs)
            below.needs |= upper.vertical_needs
            below.vertical_needs |= upper.vertical_needs


def _first_moment(loads: SpanLoads) -> float:
    return sum(w * (b - a) * (a + b) / 2 for a, b, w in loads.uniform) + sum(p * x for x, p in loads.points)


_ROOF_LABEL = {D: "roof build-up", LR: "roof live load", S: "snow"}
