"""ANL-001 §14's hand calculations, independently of ``homedesign.analysis`` (§17 items 1–2).

Ported from the draft's ``anl001_handcalc.py`` (the script that produced §14) with three corrections found
while implementing (see the task file's implementation notes): the purlins' self-weight reaches the rafters;
a span's largest moment is taken exactly (at its point loads and where the shear is zero), not only at 101
grid points; and a total deflection is the largest of Kcr·Δ_D(x) + Δ_live(x) over the 101 points, not the sum
of the two largest. Reads the fixture's JSON directly. SI: m, kN, kPa.
"""

from __future__ import annotations

import math
from fractions import Fraction
from typing import Any

G = 9.80665
PSF = float(Fraction("4.4482216152605") / Fraction("0.09290304") / 1000)
PSI = float(Fraction("4.4482216152605") / Fraction("0.0254") ** 2 / 1000)  # kPa per psi

DV = {
    "dimension": dict(grade="No. 3", Fb=400, Ft=250, Fv=100, Fc=500, E=900000, Emin=330000),
    "beams-and-stringers": dict(grade="No. 2", Fb=700, Ft=350, Fv=100, Fc=450, E=900000, Emin=330000),
    "posts-and-timbers": dict(grade="No. 2", Fb=600, Ft=400, Fv=100, Fc=500, E=900000, Emin=330000),
}
DENS = {"eastern-white-pine": 400, "spruce-pine-fir": 450, "Straw": 100, "Lime plaster": 1600, "Clay plaster": 1500}
ROOF_DL = FLOOR_DL = 0.5
CE, CT, CS, W2 = 1.2, 1.2, 1.0, 0.65
COMBOS = [("D", 0.9, {"D": 1}), ("D + L", 1.0, {"D": 1, "L": 1}), ("D + Lr", 1.25, {"D": 1, "Lr": 1}),
          ("D + 0.7S", 1.15, {"D": 1, "S": 0.7}), ("D + 0.75L + 0.75Lr", 1.25, {"D": 1, "L": .75, "Lr": .75}),
          ("D + 0.75L + 0.75(0.7S)", 1.15, {"D": 1, "L": .75, "S": .525})]


def size_class(b: float, d: float) -> str:
    bi, di = b / 0.0254, d / 0.0254
    if bi < 4.5:
        return "dimension"
    return "beams-and-stringers" if di - bi > 2 + 1e-6 else "posts-and-timbers"


class Beam:
    """A simple span with uniform load ``w`` over it all and point loads ``pts``."""

    def __init__(self, span: float, w: float, pts: list[tuple[float, float]]) -> None:
        self.L, self.w, self.pts = span, w, pts
        self.RB = (w * span * span / 2 + sum(p * x for x, p in pts)) / span
        self.RA = w * span + sum(p for _, p in pts) - self.RB

    def M(self, x: float) -> float:
        return self.RA * x - self.w * x * x / 2 - sum(p * (x - xp) for xp, p in self.pts if xp < x)

    def Mmax(self) -> float:
        xs = [self.L * i / 100 for i in range(101)] + [x for x, _ in self.pts]
        if self.w:
            cuts = sorted([0.0, self.L, *(x for x, _ in self.pts)])
            for lo, hi in zip(cuts, cuts[1:]):
                v = self.RA - sum(p for xp, p in self.pts if xp <= lo)
                x0 = v / self.w
                if lo < x0 < hi:
                    xs.append(x0)
        return max(self.M(x) for x in xs)

    def defl(self, x: float, ei: float) -> float:
        L, w = self.L, self.w
        v = w * x * (L ** 3 - 2 * L * x * x + x ** 3) / (24 * ei)
        for xp, p in self.pts:
            b = L - xp
            if x <= xp:
                v += p * b * x * (L * L - b * b - x * x) / (6 * L * ei)
            else:
                a, xx = xp, L - x
                v += p * a * xx * (L * L - a * a - xx * xx) / (6 * L * ei)
        return v


def grid(span: float) -> list[float]:
    return [span * i / 100 for i in range(101)]


class House:
    def __init__(self, fixture: dict[str, Any], rise_per_12: float | None = None) -> None:
        self.s = fixture
        self.E = {e["id"]: e for e in fixture["entities"]}
        kind = lambda k: [e for e in fixture["entities"] if e["kind"] == k]  # noqa: E731
        self.kind = kind
        fp, roof = kind("Footprint")[0], kind("GableRoof")[0]
        fs = kind("FrameSystem")[0]
        self.theta = roof["pitch_rad"] if rise_per_12 is None else math.atan(rise_per_12 / 12)
        self.c, self.sn, t = math.cos(self.theta), math.sin(self.theta), math.tan(self.theta)
        self.R = fp["depth_m"] / 2
        self.h = self.R * t
        self.Ls = self.R / self.c
        self.ov = roof["eave_overhang_m"]
        self.n = fs["parameters"]["purlins_per_slope"]
        self.sp = fs["parameters"]["joist_spacing_m"]
        self.bay = fp["width_m"] / 3
        self.pg = 50 * PSF
        self.ps = CS * 0.7 * CE * CT * self.pg
        self.qD = ROOF_DL / self.c
        self.Lfloor, self.Lr = 40 * PSF, 20 * PSF
        self.a = [self.R * i / (self.n + 1) for i in range(1, self.n + 1)]
        self.bounds = [self.a[0] / 2] + [(self.a[i] + self.a[i + 1]) / 2 for i in range(self.n - 1)] + [self.R]
        self.trib = [self.bounds[i + 1] - self.bounds[i] for i in range(self.n)]
        self.eave_strip = self.ov + self.a[0] / 2
        deg = math.degrees(self.theta)
        self.unbalanced = 0.5 / 12 <= t <= 7 / 12 + 1e-12
        self.pm = min(self.pg, 30 * PSF) if deg < 15 else None
        if self.unbalanced:
            pg_psf = 50.0
            gamma_pcf = min(0.13 * pg_psf + 14, 30)
            self.gamma = gamma_pcf * PSF / 0.3048
            self.hd = 1.5 * math.sqrt(pg_psf ** 0.74 * (self.R / 0.3048) ** 0.7 * W2 ** 1.7 / gamma_pcf) * 0.3048
            slope = 1 / t
            self.sur = self.hd * self.gamma / math.sqrt(slope)
            self.ext = 8 * self.hd * math.sqrt(slope) / 3

    # --- records -----------------------------------------------------------------------------

    def member(self, key: str) -> dict[str, Any]:
        return next(m for m in self.kind("TimberMember") if m["generation_key"] == key)

    def sec(self, m: dict[str, Any]) -> tuple[float, float]:
        se = self.E[m["section_id"]]
        return se["actual_width_m"], se["actual_depth_m"]

    def length(self, m: dict[str, Any]) -> float:
        if m["member_role"] == "PRINCIPAL_RAFTER":
            return self.Ls
        return math.dist(m["start_m"], m["end_m"])

    @staticmethod
    def gamma_of(key: str) -> float:
        return DENS[key] * G / 1000

    def selfw(self, m: dict[str, Any]) -> float:
        b, d = self.sec(m)
        return b * d * self.gamma_of("eastern-white-pine")

    def wall_line(self, key: str) -> float:
        wall = next(w for w in self.kind("Wall") if w["generation_key"] == key)
        ad = self.E[wall["assembly_definition_id"]]
        lw, hw = math.dist(wall["start_m"][:2], wall["end_m"][:2]), wall["height_m"]
        per_area = sum(layer["thickness_m"] * DENS[self.E[layer["material_id"]]["name"]] * G / 1000 for layer in ad["layers"])
        pieces = sum(self.E[p["section_id"]]["actual_width_m"] * self.E[p["section_id"]]["actual_depth_m"] * math.dist(p["start_m"], p["end_m"])
                     * self.gamma_of("spruce-pine-fir") for p in (self.E[i] for i in wall["framing_ids"]))
        return (per_area * lw * hw + pieces) / lw

    # --- bending members -----------------------------------------------------------------------------

    def bending(self, m: dict[str, Any], loads: dict[str, tuple[float, list]], roof: bool, kcr: float) -> dict[str, Any]:
        """``loads``: {type: (w, pts)} with types D, L, Lr, S. The largest ratio per kind of check."""
        b, d = self.sec(m)
        dv = DV[size_class(b, d)]
        L = self.length(m)
        S_, ei = b * d * d / 6, dv["E"] * PSI * b * d ** 3 / 12
        out: dict[str, Any] = {}

        def offer(kind: str, ratio: float, **info: Any) -> None:
            if kind not in out or ratio > out[kind]["ratio"]:
                out[kind] = {"ratio": ratio, **info}

        for name, cd, fac in COMBOS:
            if any(t not in loads for t in fac):
                continue
            w = sum(loads[t][0] * f for t, f in fac.items())
            pts = [(x, p * f) for t, f in fac.items() for x, p in loads[t][1]]
            beam = Beam(L, w, pts)
            M = beam.Mmax()
            fb_adj = dv["Fb"] * PSI * cd
            offer("bending", (M / S_) / fb_adj, combination=name, M=M, fb=M / S_, Fb_adj=fb_adj)
            V = max(abs(beam.RA), abs(beam.RB))
            offer("shear", V / (2 * dv["Fv"] * PSI * cd * b * d / 3), combination=name, V=V)
        live_lim, tot_lim = (240, 180) if roof else (360, 240)
        dead = Beam(L, *loads["D"])
        for t in ("L", "Lr", "S"):
            if t not in loads:
                continue
            f = 0.7 if t == "S" else 1.0
            live = Beam(L, loads[t][0] * f, [(x, p * f) for x, p in loads[t][1]])
            dl = max(live.defl(x, ei) for x in grid(L))
            offer("deflection_live", dl / (L / live_lim), deflection=dl)
            tot = max(kcr * dead.defl(x, ei) + live.defl(x, ei) for x in grid(L))
            offer("deflection_total", tot / (L / tot_lim), deflection=tot)
        return out

    # --- the reference members -------------------------------------------------------------------------

    def joist(self) -> tuple[dict, dict]:
        j = self.member("frame/axis-y/x0-x1/j1/y0-y1/plane-L1/joist")
        loads = {"D": (FLOOR_DL * self.sp + self.selfw(j), []), "L": (self.Lfloor * self.sp, [])}
        return loads, self.bending(j, loads, False, 1.5)

    def joist_reactions(self) -> tuple[float, float]:
        loads, _ = self.joist()
        L = self.length(self.member("frame/axis-y/x0-x1/j1/y0-y1/plane-L1/joist"))
        return loads["D"][0] * L / 2, loads["L"][0] * L / 2

    def l1_x_beam(self, y: str, bay: str = "x0-x1") -> tuple[dict, dict]:
        m = self.member(f"frame/axis-x/{y}/{bay}/plane-L1/beam")
        rd, rl = self.joist_reactions()
        sides = 2 if y == "y1" else 1
        w = self.selfw(m) + (0 if y == "y1" else self.wall_line(f"wall/axis-x/{y}/{bay}/level-1"))
        loads = {"D": (w, [(k * self.sp, sides * rd) for k in range(1, 6)]), "L": (0.0, [(k * self.sp, sides * rl) for k in range(1, 6)])}
        return loads, self.bending(m, loads, False, 2.0)

    def l1_y_beam(self, x: str) -> tuple[dict, dict]:
        m = self.member(f"frame/axis-y/{x}/y0-y1/plane-L1/beam")
        edge = x in ("x0", "x3")
        strip = self.sp / 2 if edge else self.sp
        w = self.selfw(m) + FLOOR_DL * strip + (self.wall_line(f"wall/axis-y/{x}/y0-y1/level-1") if edge else 0)
        loads = {"D": (w, []), "L": (self.Lfloor * strip, [])}
        return loads, self.bending(m, loads, False, 2.0)

    def purlin(self, i: int, slope: str = "south", snow: float | None = None) -> tuple[dict, dict]:
        m = self.member(f"frame/roof/x0-x1/{slope}/p{i}/purlin")
        tw = self.trib[i - 1]
        loads = {"D": (self.qD * tw + self.selfw(m), []), "Lr": (self.Lr * tw, []), "S": (self.ps * tw if snow is None else snow, [])}
        return loads, self.bending(m, loads, True, 2.0)

    def eave_beam(self) -> tuple[dict, dict]:
        m = self.member("frame/axis-x/y0/x0-x1/plane-eave/beam")
        e = self.eave_strip
        loads = {"D": (self.selfw(m) + self.qD * e, []), "Lr": (self.Lr * e, []), "S": (self.ps * e, [])}
        return loads, self.bending(m, loads, True, 2.0)

    # --- rafters: interior pair on x1 ---------------------------------------------------------------

    def rafter_points(self, q: float, with_purlin_weight: bool) -> list[tuple[float, float]]:
        pw = self.selfw(self.member("frame/roof/x0-x1/south/p1/purlin")) * self.bay if with_purlin_weight else 0.0
        return [(self.a[i], q * self.trib[i] * self.bay + pw) for i in range(self.n)]

    def leeward_lines(self) -> list[float]:
        out = []
        for i in range(self.n):
            lo, hi = self.bounds[i], self.bounds[i + 1]
            start = max(lo, self.R - self.ext)
            out.append(self.ps * (hi - lo) + self.sur * max(0.0, hi - start))
        return out

    def rafter(self, case: str = "balanced") -> dict[str, Any]:
        """The x1 south rafter (and, for an unbalanced case, the north one), as a tied three-hinged arch."""
        raf = self.member("frame/roof/x1/south/principal-rafter")
        b, d = self.sec(raf)
        dv = DV[size_class(b, d)]
        A, S_, ei = b * d, b * d * d / 6, dv["E"] * PSI * b * d ** 3 / 12
        wself = self.selfw(raf) / self.c
        sides: dict[str, dict[str, tuple[float, list]]] = {"south": {}, "north": {}}
        for side in sides:
            sides[side]["D"] = (wself, self.rafter_points(self.qD, True))
            sides[side]["Lr"] = (0.0, self.rafter_points(self.Lr, False))
            if case == "balanced":
                sides[side]["S"] = (0.0, self.rafter_points(self.ps, False))
        if case == "wind-from-south":
            lee = self.leeward_lines()
            sides["south"]["S"] = (0.0, [(self.a[i], 0.3 * self.ps * self.trib[i] * self.bay) for i in range(self.n)])
            sides["north"]["S"] = (0.0, [(self.a[i], lee[i] * self.bay) for i in range(self.n)])
        R, h = self.R, self.h
        per: dict[str, dict[str, dict[str, float]]] = {"south": {}, "north": {}}
        for t in ("D", "Lr", "S"):
            ws, ps_ = sides["south"][t]
            wn, pn = sides["north"][t]
            all_pts = [(x, p) for x, p in ps_] + [(2 * R - x, p) for x, p in pn]
            total = ws * R + wn * R + sum(p for _, p in all_pts)
            m_about_north = ws * R * (2 * R - R / 2) + wn * R * (R / 2) + sum(p * (2 * R - X) for X, p in all_pts)
            VA = m_about_north / (2 * R)
            VB = total - VA
            H = (VA * R - (ws * R * (R - R / 2) + sum(p * (R - x) for x, p in ps_))) / h
            per["south"][t] = {"H": H, "V": VA, "N": H * self.c + VA * self.sn}
            per["north"][t] = {"H": H, "V": VB, "N": H * self.c + VB * self.sn}
        out: dict[str, Any] = {"per": per}
        le1, le2 = self.Ls, (self.R / (self.n + 1)) / self.c
        emin = dv["Emin"] * PSI
        fce1, fce2 = 0.822 * emin / (le1 / d) ** 2, 0.822 * emin / (le2 / b) ** 2
        for side in ("south", "north"):
            best: dict[str, Any] = {}
            for name, cd, fac in COMBOS:
                if any(t not in sides[side] for t in fac):
                    continue
                w = sum(sides[side][t][0] * f for t, f in fac.items())
                pts = [(x, p * f) for t, f in fac.items() for x, p in sides[side][t][1]]
                beam = Beam(R, w, pts)
                M = beam.Mmax()
                N = sum(per[side][t]["N"] * f for t, f in fac.items())
                fb_adj, fcs = dv["Fb"] * PSI * cd, dv["Fc"] * PSI * cd
                fce = min(fce1, fce2)
                r_ = fce / fcs
                cp = (1 + r_) / 1.6 - math.sqrt(((1 + r_) / 1.6) ** 2 - r_ / 0.8)
                fc, fb = N / A, M / S_
                ratio = (fc / (fcs * cp)) ** 2 + fb / (fb_adj * (1 - fc / fce1))
                if "combined" not in best or ratio > best["combined"]["ratio"]:
                    best["combined"] = {"ratio": ratio, "combination": name, "M": M, "N": N, "fc": fc, "fb": fb, "CP": cp, "FcE1": fce1}
                bend = fb / fb_adj
                if "bending" not in best or bend > best["bending"]["ratio"]:
                    best["bending"] = {"ratio": bend, "combination": name, "M": M}
            # deflection, perpendicular, over the rafter's length
            def sloped(w: float, pts: list) -> Beam:
                return Beam(self.Ls, w * self.c * self.c, [(x / self.c, p * self.c) for x, p in pts])

            dead = sloped(*sides[side]["D"])
            for t in ("Lr", "S"):
                f = 0.7 if t == "S" else 1.0
                live = sloped(sides[side][t][0] * f, [(x, p * f) for x, p in sides[side][t][1]])
                tot = max(2.0 * dead.defl(x, ei) + live.defl(x, ei) for x in grid(self.Ls))
                ratio = tot / (self.Ls / 180)
                if "deflection_total" not in best or ratio > best["deflection_total"]["ratio"]:
                    best["deflection_total"] = {"ratio": ratio, "deflection": tot, "dead": max(dead.defl(x, ei) for x in grid(self.Ls)),
                                                "live": max(live.defl(x, ei) for x in grid(self.Ls))}
            out[side] = best
        return out

    def tie(self) -> dict[str, Any]:
        tie = self.member("frame/axis-y/x1/y0-y1/plane-eave/beam")
        b, d = self.sec(tie)
        dv = DV[size_class(b, d)]
        L = self.length(tie)
        A, S_ = b * d, b * d * d / 6
        M = self.selfw(tie) * L * L / 8
        per = self.rafter()["per"]["south"]
        best = None
        for name, cd, fac in COMBOS:
            if any(t not in per for t in fac):
                continue
            T = sum(per[t]["H"] * f for t, f in fac.items())
            ratio = T / A / (dv["Ft"] * PSI * cd) + (M / S_) / (dv["Fb"] * PSI * cd)
            if best is None or ratio > best["ratio"]:
                best = {"ratio": ratio, "combination": name, "T": T, "ft": T / A, "fb": M / S_}
        return best  # type: ignore[return-value]

    # --- posts at x1, y0 ------------------------------------------------------------------------------

    def post_check(self, m: dict[str, Any], loads: dict[str, float]) -> dict[str, Any]:
        b, d = self.sec(m)
        dv = DV[size_class(b, d)]
        le, A = self.length(m), b * d
        emin = dv["Emin"] * PSI
        best = None
        for name, cd, fac in COMBOS:
            if any(t not in loads for t in fac):
                continue
            P = sum(loads[t] * f for t, f in fac.items())
            fcs = dv["Fc"] * PSI * cd
            fce = 0.822 * emin / (le / min(b, d)) ** 2
            r_ = fce / fcs
            cp = (1 + r_) / 1.6 - math.sqrt(((1 + r_) / 1.6) ** 2 - r_ / 0.8)
            ratio = P / A / (fcs * cp)
            if best is None or ratio > best["ratio"]:
                best = {"ratio": ratio, "combination": name, "P": P, "fc": P / A, "CP": cp, "le_d": le / min(b, d)}
        return {"loads": loads, **best}  # type: ignore[dict-item]

    def posts(self) -> tuple[dict[str, Any], dict[str, Any]]:
        p1, p0 = self.member("frame/x1/y0/level-1/post"), self.member("frame/x1/y0/level-0/post")
        brace = self.member("frame/axis-x/y0/x0-x1/plane-eave/brace/x1")
        br = self.selfw(brace) * self.length(brace)
        eave = self.member("frame/axis-x/y0/x0-x1/plane-eave/beam")
        eave_loads, _ = self.eave_beam()
        le = self.length(eave)
        tie = self.member("frame/axis-y/x1/y0-y1/plane-eave/beam")
        raf = self.rafter()["per"]["south"]
        loads1 = {
            "D": 2 * eave_loads["D"][0] * le / 2 + self.selfw(tie) * self.length(tie) / 2 + raf["D"]["V"] + self.selfw(p1) * self.length(p1) + 3 * br,
            "Lr": 2 * eave_loads["Lr"][0] * le / 2 + raf["Lr"]["V"],
            "S": 2 * eave_loads["S"][0] * le / 2 + raf["S"]["V"],
        }
        upper = self.post_check(p1, loads1)
        loads0 = dict(loads1)
        for bay in ("x0-x1", "x1-x2"):
            lx, _ = self.l1_x_beam("y0", bay)
            bx = Beam(self.length(self.member(f"frame/axis-x/y0/{bay}/plane-L1/beam")), *lx["D"])
            loads0["D"] += bx.RB if bay == "x0-x1" else bx.RA
            bl = Beam(self.length(self.member(f"frame/axis-x/y0/{bay}/plane-L1/beam")), *lx["L"])
            loads0["L"] = loads0.get("L", 0.0) + (bl.RB if bay == "x0-x1" else bl.RA)
        ly, _ = self.l1_y_beam("x1")
        by = self.member("frame/axis-y/x1/y0-y1/plane-L1/beam")
        loads0["D"] += Beam(self.length(by), *ly["D"]).RA
        loads0["L"] += Beam(self.length(by), *ly["L"]).RA
        loads0["D"] += self.selfw(p0) * self.length(p0) + 3 * br
        lower = self.post_check(p0, loads0)
        return upper, lower

    def unbalanced_purlin(self) -> dict[str, Any]:
        lee = self.leeward_lines()
        m = self.member(f"frame/roof/x0-x1/north/p{self.n}/purlin")
        loads = {"D": (self.qD * self.trib[-1] + self.selfw(m), []), "Lr": (self.Lr * self.trib[-1], []), "S": (lee[-1], [])}
        return self.bending(m, loads, True, 2.0)
