"""The Bizector icon, in every shape the products need.

The mark is the B from `mark.py`: a yellow bowl over a blue one, butter where
they cross. One drawing, five jobs:

  * the website favicon    -- the B on white, with a hairline, because a white
                              tile on a white tab strip is not visible
  * the app launcher icon  -- the B on the app's black tile
  * an iOS square          -- iOS rounds the corners itself and rejects an alpha
                              channel, so that one is full-bleed
  * a maskable web icon    -- checked to sit inside the circle a crop keeps
  * an Android foreground  -- the B on nothing, the size it is on the tile, and
                              inside the area every adaptive-icon mask leaves

The B keeps its three colours on both tiles: they are the mark, and the blue
and yellow hold against black and white alike.
"""

from __future__ import annotations

import math

import mark

BOX = mark.BOX

# Radius carried over from the marks before this one, so the tile's silhouette
# on a home screen is the shape people already know.
RADIUS = BOX * 0.2656

# Android reserves the outer ring of an adaptive icon for the launcher's mask:
# a launcher shows the middle 72 of 108 units, and only the middle 66 is
# guaranteed to survive every OEM shape.
VISIBLE = 72 / 108
SAFE = 66 / 108

# A maskable web icon's guaranteed area is a circle 80% of the icon across.
MASKABLE_SAFE = 0.8

INK = "#0e0f11"


def _fit(visible_share: float, safe_share: float) -> str:
    """A transform for the icons a launcher crops.

    The B is drawn at the size it has on the app tile, relative to the part of
    the icon a launcher shows (`visible_share` of it), so it is the same size on
    every home screen. It is shrunk further only if the corners of its box
    would leave the circle every mask keeps (`safe_share` across).
    """
    left, top, right, bottom = mark.bounds()
    cx, cy = (left + right) / 2, (top + bottom) / 2
    half_diagonal = math.hypot((right - left) / 2, (bottom - top) / 2)
    scale = min(visible_share, (BOX * safe_share / 2) / half_diagonal)
    tx = BOX / 2 - cx * scale
    ty = BOX / 2 - cy * scale - mark.OPTICAL_LIFT * scale
    return f"translate({tx:.2f} {ty:.2f}) scale({scale:.5f})"


def svg(
    *, tile: str | None, rounded: bool, hairline: str | None, fit: tuple[float, float] | None
) -> str:
    body = mark.svg_body()
    if fit is not None:
        body = f'<g transform="{_fit(*fit)}">{body}</g>'

    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {BOX:.0f} {BOX:.0f}">']
    if tile:
        radius = f' rx="{RADIUS:.1f}"' if rounded else ""
        parts.append(f'<rect width="{BOX:.0f}" height="{BOX:.0f}"{radius} fill="{tile}"/>')
        if hairline:
            inset = 5.0
            parts.append(
                f'<rect x="{inset:.0f}" y="{inset:.0f}" width="{BOX - 2 * inset:.0f}"'
                f' height="{BOX - 2 * inset:.0f}" rx="{RADIUS - inset:.1f}" fill="none"'
                f' stroke="{hairline}" stroke-width="10"/>'
            )
    parts.append(f"{body}</svg>")
    return "".join(parts)


VARIANTS: dict[str, dict] = {
    "favicon": dict(tile="#ffffff", rounded=True, hairline="#dcdde3", fit=None),
    "app": dict(tile=INK, rounded=True, hairline=None, fit=None),
    "app-square": dict(tile=INK, rounded=False, hairline=None, fit=None),
    "app-maskable": dict(tile=INK, rounded=False, hairline=None, fit=(1.0, MASKABLE_SAFE)),
    "adaptive-fg": dict(tile=None, rounded=False, hairline=None, fit=(VISIBLE, SAFE)),
}


def build(name: str) -> str:
    return svg(**VARIANTS[name])
