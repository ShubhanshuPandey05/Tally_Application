"""The Bizector mark: two flat colours overlapping into a B.

A yellow upper bowl laid over a blue lower one, the band where they cross in a
pale butter (chosen 2026-11-29 from the logo rounds in
`marketing/bizectra-logo-drafts`, round 8, "Step B, butter centre"). The upper
bowl sits a step to the right of the lower, so the B leans forward a little.

Every edge is a straight line or a circular arc, and the arcs are written out
here as cubic Béziers -- the one curve every consumer draws natively (SVG,
Flutter's `Path`, Chrome's rasteriser), so nobody has to approximate a circle
with a fan of points. Shapes come back as `Segment` lists in the 512-unit
square the icons are drawn in, placed the way the app tile shows them.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

BOX = 512.0

#: The three colours. The overlap is a colour of its own rather than a blend
#: mode, because a favicon, a launcher and Flutter's canvas all have to agree on
#: it, and only a flat fill is drawn the same by all three.
TOP = "#FEC131"      # sun yellow, the upper bowl
BOTTOM = "#2D5BFF"   # the app's blue, the lower bowl
OVERLAP = "#FFE3A0"  # butter, where the two cross

# The drawing, in the 256-unit grid it was designed on: each bowl is a "D", a
# straight left edge and a half-circle on the right.
#   (left, top, bottom, x where the half-circle starts)
_UPPER = (78.0, 28.0, 140.0, 136.0)
_LOWER = (60.0, 108.0, 228.0, 128.0)

#: How tall the B stands on the app tile, as a share of the tile. Large enough
#: to hold its three colours at 16 px, small enough to leave the tile its edge.
HEIGHT_SHARE = 0.58
#: Lift above the geometric centre, in tile units: a shape centred exactly
#: looks as though it has slipped down.
OPTICAL_LIFT = 4.0


@dataclass(frozen=True)
class Segment:
    """One drawing step, in 512-unit coordinates. ``op`` is M, L, C or Z."""

    op: str
    points: tuple[tuple[float, float], ...]


def _arc(cx: float, cy: float, r: float, a0: float, a1: float) -> list[Segment]:
    """A circular arc from angle a0 to a1 (degrees, y pointing down), as cubics.

    Split into pieces of at most 90 degrees, where the standard
    4/3 * tan(theta / 4) handle length is within 0.03% of the circle.
    """
    pieces = max(1, math.ceil(abs(a1 - a0) / 90))
    out = []
    for i in range(pieces):
        t0 = math.radians(a0 + (a1 - a0) * i / pieces)
        t1 = math.radians(a0 + (a1 - a0) * (i + 1) / pieces)
        k = 4 / 3 * math.tan((t1 - t0) / 4)
        p0 = (cx + r * math.cos(t0), cy + r * math.sin(t0))
        p3 = (cx + r * math.cos(t1), cy + r * math.sin(t1))
        p1 = (p0[0] - k * r * math.sin(t0), p0[1] + k * r * math.cos(t0))
        p2 = (p3[0] + k * r * math.sin(t1), p3[1] - k * r * math.cos(t1))
        out.append(Segment("C", (p1, p2, p3)))
    return out


def _bowl(left: float, top: float, bottom: float, x_arc: float) -> list[Segment]:
    r = (bottom - top) / 2
    return (
        [Segment("M", ((left, top),)), Segment("L", ((x_arc, top),))]
        + _arc(x_arc, top + r, r, -90, 90)
        + [Segment("L", ((left, bottom),)), Segment("Z", ())]
    )


def _overlap() -> list[Segment]:
    """Where the bowls cross: under the upper bowl's bottom edge, over the lower's top.

    Its right side is the lower bowl's curve up to the point the two circles
    cross, then the upper bowl's curve down to its own bottom edge.
    """
    ul, ut, ub, ux = _UPPER
    ll, lt, lb, lx = _LOWER
    ur, lr = (ub - ut) / 2, (lb - lt) / 2
    uc, lc = (ux, ut + ur), (lx, lt + lr)

    # The circles' crossing on the right, from the two-circle intersection.
    dx, dy = uc[0] - lc[0], uc[1] - lc[1]
    d = math.hypot(dx, dy)
    a = (lr**2 - ur**2 + d**2) / (2 * d)
    h = math.sqrt(lr**2 - a**2)
    mx, my = lc[0] + a * dx / d, lc[1] + a * dy / d
    px, py = mx - h * dy / d, my + h * dx / d
    if px < mx:  # take the crossing on the right-hand side
        px, py = mx + h * dy / d, my - h * dx / d

    lower_angle = math.degrees(math.atan2(py - lc[1], px - lc[0]))
    upper_angle = math.degrees(math.atan2(py - uc[1], px - uc[0]))
    return (
        [Segment("M", ((ul, lt),)), Segment("L", ((lx, lt),))]
        + _arc(lc[0], lc[1], lr, -90, lower_angle)
        + _arc(uc[0], uc[1], ur, upper_angle, 90)
        + [Segment("L", ((ul, ub),)), Segment("Z", ())]
    )


def _design_box() -> tuple[float, float, float, float]:
    ul, ut, ub, ux = _UPPER
    ll, lt, lb, lx = _LOWER
    return (min(ul, ll), ut, max(ux + (ub - ut) / 2, lx + (lb - lt) / 2), lb)


def _place(segments: list[Segment]) -> list[Segment]:
    """From the 256 design grid to the app tile's 512 square, centred."""
    x0, y0, x1, y1 = _design_box()
    s = BOX * HEIGHT_SHARE / (y1 - y0)
    tx = BOX / 2 - (x0 + x1) / 2 * s
    ty = BOX / 2 - (y0 + y1) / 2 * s - OPTICAL_LIFT

    def p(pt):
        return (round(pt[0] * s + tx, 2), round(pt[1] * s + ty, 2))

    return [Segment(seg.op, tuple(p(pt) for pt in seg.points)) for seg in segments]


def shapes() -> list[tuple[str, list[Segment]]]:
    """(colour, outline) in paint order: lower bowl, upper bowl, then the overlap."""
    return [
        (BOTTOM, _place(_bowl(*_LOWER))),
        (TOP, _place(_bowl(*_UPPER))),
        (OVERLAP, _place(_overlap())),
    ]


def bounds() -> tuple[float, float, float, float]:
    """The box the B occupies on the tile: left, top, right, bottom."""
    x0, y0, x1, y1 = _design_box()
    corners = _place([Segment("M", ((x0, y0),)), Segment("M", ((x1, y1),))])
    (left, top), (right, bottom) = corners[0].points[0], corners[1].points[0]
    return left, top, right, bottom


def svg_path(segments: list[Segment]) -> str:
    parts = []
    for seg in segments:
        coords = " ".join(f"{x:g} {y:g}" for x, y in seg.points)
        parts.append(f"{seg.op}{coords}")
    return "".join(parts)


def svg_body() -> str:
    """The three shapes as SVG paths, in the 512 square."""
    return "".join(f'<path fill="{colour}" d="{svg_path(segs)}"/>' for colour, segs in shapes())
