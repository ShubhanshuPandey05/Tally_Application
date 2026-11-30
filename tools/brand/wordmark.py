"""The name, as outlines: "Bizector" in Sora at weight 600.

Only the lockups use it -- the B beside the name, for the website, documents
and anything printed. The square marks (favicon, launcher, the app's
`BrandMark`) are the B alone, from `mark.py`.

Drawn from outlines rather than set in a font, because a lockup handed to a
printer or dropped into a slide must not depend on Sora being installed. The
font is read here, once, at build time. Sora is under the SIL Open Font
License; the licence sits beside the font in `fonts/`.
"""

from __future__ import annotations

from functools import cache
from pathlib import Path

from fontTools.pens.basePen import BasePen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

from mark import Segment

FONT = Path(__file__).with_name("fonts") / "Sora[wght].ttf"

NAME = "Bizector"
WEIGHT = 600
#: Letter-spacing, in thousandths of the font size. Slightly tight, as display
#: sizes want; the approved lockup was drawn at this value.
TRACKING = -6


class _Collect(BasePen):
    def __init__(self, glyphs, transform) -> None:
        super().__init__(glyphs)
        self.out: list[Segment] = []
        self._t = transform

    def _moveTo(self, p):
        self.out.append(Segment("M", (self._t(p),)))

    def _lineTo(self, p):
        self.out.append(Segment("L", (self._t(p),)))

    def _qCurveToOne(self, p1, p2):
        # Raised to a cubic so every outline in the brand speaks M, L, C and Z.
        start = self._t(self._getCurrentPoint())
        q1, end = self._t(p1), self._t(p2)
        c1 = (start[0] + 2 / 3 * (q1[0] - start[0]), start[1] + 2 / 3 * (q1[1] - start[1]))
        c2 = (end[0] + 2 / 3 * (q1[0] - end[0]), end[1] + 2 / 3 * (q1[1] - end[1]))
        self.out.append(Segment("C", (c1, c2, end)))

    def _curveToOne(self, p1, p2, p3):
        self.out.append(Segment("C", (self._t(p1), self._t(p2), self._t(p3))))

    def _closePath(self):
        self.out.append(Segment("Z", ()))


@cache
def _font() -> TTFont:
    return instantiateVariableFont(TTFont(FONT), {"wght": WEIGHT})


def cap_height(size: float) -> float:
    """Height of a capital at this size: the B the mark stands beside."""
    font = _font()
    glyph = font.getBestCmap()[ord("B")]
    return font["glyf"][glyph].yMax * size / font["head"].unitsPerEm


def outline(size: float, left: float = 0.0, baseline: float = 0.0) -> list[Segment]:
    """The name at a font size, its first letter starting at `left`, y pointing down."""
    font = _font()
    upm = font["head"].unitsPerEm
    cmap = font.getBestCmap()
    glyphs = font.getGlyphSet()
    k = size / upm
    out: list[Segment] = []
    cursor = 0.0
    for ch in NAME:
        name = cmap[ord(ch)]

        def place(p, x0=cursor):
            return (round(left + (x0 + p[0]) * k, 2), round(baseline - p[1] * k, 2))

        pen = _Collect(glyphs, place)
        glyphs[name].draw(pen)
        out.extend(pen.out)
        cursor += font["hmtx"][name][0] + TRACKING / 1000 * upm
    return out


def bounds(segments: list[Segment]) -> tuple[float, float, float, float]:
    xs = [x for seg in segments for x, _ in seg.points]
    ys = [y for seg in segments for _, y in seg.points]
    return min(xs), min(ys), max(xs), max(ys)
