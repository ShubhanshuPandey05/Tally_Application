"""Write the Bizector icon into every place a platform looks for one.

    python tools/brand/generate.py

Needs `pip install -r tools/brand/requirements.txt` and a Chrome on the machine.
Deliberately not wired into `run.py check`: this runs when the logo changes,
which is roughly never, and it should not put a browser launch in the path of
every build.

Which colourway goes where is the decision worth remembering. The **app** wears
the black tile -- on a home screen full of colour a black square is the one that
reads as a piece of software rather than a sticker. The **website favicon**
wears the white one, because a browser tab strip is already white and a black
square there reads as a hole.
"""

from __future__ import annotations

import json
from pathlib import Path

import icon
import mark
import raster
import wordmark
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
MOBILE = ROOT / "apps/mobile"
WEBSITE = ROOT / "apps/website"
PORTAL = ROOT / "apps/portal"
ANDROID = MOBILE / "android/app/src/main/res"
IOS = MOBILE / "ios/Runner/Assets.xcassets/AppIcon.appiconset"
IOS_LAUNCH = MOBILE / "ios/Runner/Assets.xcassets/LaunchImage.imageset"
#: The connector's window, which is a Windows target of the mobile package.
WINDOWS_ICON = MOBILE / "windows/runner/resources/app_icon.ico"
#: The outlines `BrandMark` paints, so the app draws the launcher icon's B.
DART_OUTLINES = MOBILE / "lib/src/core/widgets/brand_outlines.dart"
#: The lockups (the B beside the name) for documents, slides and print.
KIT = ROOT / "marketing/bizector-brand"
#: The small icon Android puts in the status bar and on a notification.
NOTIFICATION_ICON = ANDROID / "drawable/ic_stat_bizector.xml"

#: Opcodes for the Dart outline lists. Numbers rather than strings so the file
#: is one flat `List<double>` per line of the name.
NL = chr(10)

_OPS = {"M": 0, "L": 1, "Q": 2, "C": 3, "Z": 4}

#: What Windows asks an .ico for. Explorer, the taskbar and Alt-Tab each pick a
#: different one, so a file carrying only a large image is resampled by the
#: shell at exactly the sizes where the mark has least room.
WINDOWS_SIZES = (16, 24, 32, 48, 64, 128, 256)

# Android density buckets, as multiples of the baseline. Legacy launcher icons
# are 48dp; the adaptive-icon layers are 108dp.
DENSITIES = {"mdpi": 1, "hdpi": 1.5, "xhdpi": 2, "xxhdpi": 3, "xxxhdpi": 4}

#: The tile's side on the launch screen, in dp / points / CSS pixels. The
#: in-app splash (`_SplashScreen` in `router.dart`) paints `BrandMark` at the
#: same size, so the native screen hands over to Flutter without the logo
#: jumping. Change both together.
SPLASH = 96


def _splash_jobs(app: str) -> list[tuple[str, Path, int]]:
    """The tile the launch screens show before Flutter draws its first frame.

    Pixels per density rather than one large image: Android's `<bitmap>` and
    iOS's centred image view draw at the file's own size, so each screen gets
    the tile at exactly `SPLASH` points and nothing is resampled at launch.
    Android 12 and later ignore these and mask the launcher icon instead.
    """
    jobs = [
        (app, ANDROID / f"drawable-{bucket}/splash_logo.png", round(SPLASH * factor))
        for bucket, factor in DENSITIES.items()
    ]
    for scale, suffix in ((1, ""), (2, "@2x"), (3, "@3x")):
        jobs.append((app, IOS_LAUNCH / f"LaunchImage{suffix}.png", SPLASH * scale))
    return jobs


def _ios_jobs(square: str) -> list[tuple[str, Path, int]]:
    """Every size Xcode's own asset catalogue asks for, read from the catalogue."""
    contents = json.loads((IOS / "Contents.json").read_text(encoding="utf-8"))
    jobs = []
    for image in contents["images"]:
        if "filename" not in image:
            continue
        side = float(image["size"].split("x")[0]) * float(image["scale"].rstrip("x"))
        jobs.append((square, IOS / image["filename"], round(side)))
    return jobs


def windows_icon(app: str) -> None:
    """Pack the app tile into the .ico the connector's window is built with.

    Every size is drawn rather than downsampled from one large image. Letting
    the shell resample a 256px tile down to 16px softens the straight edge
    between the two halves into a grey seam -- and 16px is the size the taskbar
    and Alt-Tab actually use.

    The **app** colourway, not the favicon's: this is a program on a taskbar
    beside other programs, the same place the phone app's black tile earns its
    keep, and a white square there reads as a missing image.
    """
    scratch = WINDOWS_ICON.parent / "_ico"
    scratch.mkdir(parents=True, exist_ok=True)
    try:
        frames = [(app, scratch / f"{size}.png", size) for size in WINDOWS_SIZES]
        raster.render(frames)

        images = [Image.open(path).convert("RGBA") for _, path, _ in frames]
        try:
            # Largest first: Pillow writes the base image plus append_images,
            # and a reader that ignores the directory order takes the first.
            images[-1].save(
                WINDOWS_ICON,
                format="ICO",
                sizes=[(size, size) for size in WINDOWS_SIZES],
                append_images=images[:-1],
            )
        finally:
            for image in images:
                image.close()
        print(f"  {len(WINDOWS_SIZES):>4} sz  {WINDOWS_ICON.relative_to(ROOT)}")
    finally:
        for leftover in scratch.glob("*.png"):
            leftover.unlink()
        scratch.rmdir()


def dart_outlines() -> None:
    """Write the B's three shapes as Dart, for `BrandMark` to paint.

    Generated rather than hand-copied: the launcher icon and the logo inside
    the app must be the same drawing, and a copy is how they stop being.
    """

    def flat(segments) -> str:
        values: list[str] = []
        for seg in segments:
            values.append(str(_OPS[seg.op]))
            for x, y in seg.points:
                values += [f"{x:g}", f"{y:g}"]
        lines, row = [], []
        for value in values:
            row.append(value)
            if len(row) == 12:
                lines.append("  " + ", ".join(row) + ",")
                row = []
        if row:
            lines.append("  " + ", ".join(row) + ",")
        return NL.join(lines)

    names = ("brandBottom", "brandTop", "brandOverlap")
    text = [
        "// GENERATED by tools/brand/generate.py from tools/brand/mark.py.",
        "// Do not edit by hand: change the generator and run it again.",
        "//",
        "// The B, as outlines in the 512-unit square the launcher icon is drawn in,",
        "// in paint order. Opcodes: 0 move, 1 line, 2 quadratic, 3 cubic, 4 close.",
        "",
    ]
    for name, (colour, segments) in zip(names, mark.shapes()):
        text += [
            f"const List<double> {name} = <double>[",
            flat(segments),
            "];",
            f"const int {name}Colour = 0xFF{colour.lstrip('#').upper()};",
            "",
        ]
    DART_OUTLINES.write_text(NL.join(text), encoding="utf-8", newline=NL)
    print(f"  dart    {DART_OUTLINES.relative_to(ROOT)}")


def notification_icon() -> None:
    """The B as one white shape, for the status bar.

    Android draws a notification's small icon from its alpha alone, so the
    launcher icon there -- a black tile -- comes out as a plain white square.
    This is the two bowls in one colour; the blue comes from
    `default_notification_color` in the manifest. The overlap is not cut out:
    tried at 24 pixels, the cut reads as a striped D rather than a B.

    A vector, so one file serves every density. 20dp of B in a 24dp icon is
    the live area Android's own icons keep.
    """
    bottom, top = (mark.svg_path(segments) for _, segments in mark.shapes()[:2])
    left, top_edge, right, bottom_edge = mark.bounds()
    side = (bottom_edge - top_edge) * 24 / 20
    x0 = (left + right) / 2 - side / 2
    y0 = (top_edge + bottom_edge) / 2 - side / 2
    xml = NL.join([
        '<?xml version="1.0" encoding="utf-8"?>',
        "<!-- GENERATED by tools/brand/generate.py from tools/brand/mark.py.",
        "     Do not edit by hand: change the generator and run it again. -->",
        '<vector xmlns:android="http://schemas.android.com/apk/res/android"',
        '    android:width="24dp"',
        '    android:height="24dp"',
        f'    android:viewportWidth="{side:.2f}"',
        f'    android:viewportHeight="{side:.2f}">',
        f'    <group android:translateX="{-x0:.2f}" android:translateY="{-y0:.2f}">',
        f'        <path android:fillColor="#FFFFFFFF" android:pathData="{bottom}" />',
        f'        <path android:fillColor="#FFFFFFFF" android:pathData="{top}" />',
        "    </group>",
        "</vector>",
        "",
    ])
    NOTIFICATION_ICON.parent.mkdir(parents=True, exist_ok=True)
    NOTIFICATION_ICON.write_text(xml, encoding="utf-8", newline=NL)
    print(f"  vector  {NOTIFICATION_ICON.relative_to(ROOT)}")


def symbol_svg() -> str:
    """The B alone, cropped to itself: for a nav bar or a header beside the name."""
    left, top, right, bottom = mark.bounds()
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{left:g} {top:g} {right - left:g} {bottom - top:g}">'
        f"<title>Bizector</title>{mark.svg_body()}</svg>"
    )


def lockup(name_fill: str) -> str:
    """The B beside the name, the way the approved lockup was drawn.

    The B stands 1.32 times the name's cap height, centred on the capitals, a
    quarter of an em before the name. Height 256 with 40 of clear space round it.
    """
    size = 1000.0
    cap = wordmark.cap_height(size)
    left, top, right, bottom = mark.bounds()
    s = 1.32 * cap / (bottom - top)
    tx, ty = -left * s, -cap / 2 - (top + bottom) / 2 * s
    shift = (right - left) * s + 0.24 * size
    name = wordmark.outline(size, left=shift)
    nx0, ny0, nx1, ny1 = wordmark.bounds(name)
    box = (0.0, min(ty + top * s, ny0), nx1, max(ty + bottom * s, ny1))
    k = 176 / (box[3] - box[1])
    width = (box[2] - box[0]) * k + 80
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width:.0f} 256" width="{width:.0f}" height="256">'
        f"<title>Bizector</title>"
        f'<g transform="matrix({k:.5f} 0 0 {k:.5f} {40 - box[0] * k:.2f} {40 - box[1] * k:.2f})">'
        f'<g transform="matrix({s:.5f} 0 0 {s:.5f} {tx:.2f} {ty:.2f})">{mark.svg_body()}</g>'
        f'<path fill="{name_fill}" d="{mark.svg_path(name)}"/></g></svg>'
    )


def kit() -> None:
    """The files a person reaches for outside the code: symbol and both lockups."""
    KIT.mkdir(parents=True, exist_ok=True)
    files = {
        "bizector-symbol.svg": symbol_svg(),
        "bizector-icon.svg": icon.build("app"),
        "bizector-lockup.svg": lockup(icon.INK),         # on white and light surfaces
        "bizector-lockup-dark.svg": lockup("#F3EEE4"),   # cream, on dark surfaces
    }
    for filename, body in files.items():
        (KIT / filename).write_text(body, encoding="utf-8")
        print(f"  vector  {(KIT / filename).relative_to(ROOT)}")


def _flatten(paths) -> None:
    """Drop the alpha channel.

    Apple rejects an app icon that has one, and these are fully opaque already
    -- the channel is there only because the renderer always writes RGBA. A
    build that fails at submission over this is a slow way to find out.
    """
    for path in paths:
        with Image.open(path) as image:
            image.convert("RGB").save(path)


def main() -> None:
    favicon = icon.build("favicon")
    app = icon.build("app")
    square = icon.build("app-square")
    maskable = icon.build("app-maskable")
    foreground = icon.build("adaptive-fg")

    # The website's favicon stays vector: it is served over HTTP to a browser
    # that renders SVG, so there is no reason to ship it a bitmap of a drawing.
    (WEBSITE / "public/favicon.svg").write_text(favicon, encoding="utf-8")
    # The portal is a browser tab too, and it once wore a mark of its own -- a
    # teal tile nobody would connect to the app the customer had just shown
    # them. Same file, so the two cannot drift apart again.
    (PORTAL / "public/favicon.svg").write_text(favicon, encoding="utf-8")
    # The B on its own, which the site's nav sets beside the name. (The portal
    # sets its favicon there instead: a tile reads better on its grey sidebar.)
    (WEBSITE / "public/mark.svg").write_text(symbol_svg(), encoding="utf-8")

    jobs: list[tuple[str, Path, int]] = [
        # Safari ignores an SVG favicon, and this is also the tile somebody gets
        # if they add the site to an iOS home screen -- so it is the app's black.
        # Square, because iOS rounds the corners itself and fills transparency
        # with black anyway, which would leave a rounded tile inside a square.
        (square, WEBSITE / "public/apple-touch-icon.png", 180),
        (app, MOBILE / "web/favicon.png", 32),
        (app, MOBILE / "web/icons/Icon-192.png", 192),
        (app, MOBILE / "web/icons/Icon-512.png", 512),
        (maskable, MOBILE / "web/icons/Icon-maskable-192.png", 192),
        (maskable, MOBILE / "web/icons/Icon-maskable-512.png", 512),
    ]
    for bucket, factor in DENSITIES.items():
        jobs.append((app, ANDROID / f"mipmap-{bucket}/ic_launcher.png", round(48 * factor)))
        jobs.append(
            (foreground, ANDROID / f"mipmap-{bucket}/ic_launcher_foreground.png",
             round(108 * factor))
        )
    jobs += _ios_jobs(square)
    jobs += _splash_jobs(app)

    raster.render(jobs)
    _flatten(dest for _, dest, _ in _ios_jobs(square))
    _flatten([WEBSITE / "public/apple-touch-icon.png"])
    windows_icon(app)
    dart_outlines()
    notification_icon()
    kit()

    for _, dest, size in jobs:
        print(f"  {size:>4}px  {dest.relative_to(ROOT)}")
    print(f"  vector  {(WEBSITE / 'public/favicon.svg').relative_to(ROOT)}")
    print(f"  vector  {(PORTAL / 'public/favicon.svg').relative_to(ROOT)}")


if __name__ == "__main__":
    main()
