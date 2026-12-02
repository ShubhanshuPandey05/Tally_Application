# The mark

A B made of two flat colours: a sun-yellow upper bowl (`#FEC131`) laid over the
app's blue lower bowl (`#2D5BFF`), butter (`#FFE3A0`) where they cross. One
drawing, generated into every size and format the platforms ask for, plus the
lockups (the B beside "Bizector" in Sora 600) in `marketing/bizector-brand`.

```powershell
./.venv/Scripts/python.exe -m pip install -r tools/brand/requirements.txt
./.venv/Scripts/python.exe tools/brand/generate.py
```

Chrome must be installed; `raster.py` drives a headless one to turn the SVG into
PNGs. Nothing here is part of `run.py check` — the logo changes roughly never,
and a browser launch does not belong in the path of every build.

## What comes out

| Where | Files | Colourway |
|---|---|---|
| Website, portal | `public/favicon.svg` | the B on a white tile |
| Website | `public/mark.svg` | the B alone, beside the name in the nav |
| Website | `public/apple-touch-icon.png` | the app's black, square |
| Android | `mipmap-*/ic_launcher.png`, `mipmap-*/ic_launcher_foreground.png` | the B on the black tile |
| iOS | `AppIcon.appiconset/*` | black, full-bleed square |
| Flutter web | `web/favicon.png`, `web/icons/*` | black tile |
| Connector window | `windows/runner/resources/app_icon.ico` | black tile |
| Android notifications | `drawable/ic_stat_bizector.xml` | the B in white, one shape; Android tints it |
| App (`BrandMark`) | `lib/src/core/widgets/brand_outlines.dart` | outlines, painted in the app |
| Documents, print | `marketing/bizector-brand/*.svg` | the B, the app icon, and the lockup for light and dark |

The two colourways are not interchangeable. The **app** wears the black tile: on
a home screen full of colour, a black square reads as a piece of software rather
than a sticker. The **website favicon** wears the white one, because a browser
tab strip is already white and a black square there reads as a hole punched in
it.

## Constraints

**Outlines, never live text.** A favicon cannot load a font, and the app is
built to keep working when the shop's connection is down. `mark.py` draws the B
from straight lines and circular arcs, written out as cubic Béziers so every
consumer draws the same curve. `wordmark.py` reads `fonts/Sora[wght].ttf` (SIL
Open Font License, `fonts/OFL.txt`) at build time for the lockups. Nothing
downstream needs the font.

**Flat colours, not a blend.** The butter band is a shape of its own with its
own fill, because a favicon, a launcher and Flutter's canvas only agree on a
flat fill.

**The icons a launcher crops are the size the tile shows.** The Android
adaptive foreground and the maskable web icon draw the B as large, relative to
what the launcher shows, as it is on the app tile, and shrink it further only if
the corners of its box would leave the circle every mask keeps.

**It is not TallyPrime's mark.** The site says plainly that Bizector is not
affiliated with Tally Solutions. If
somebody asks for the logo to be brought closer to Tally's, that is the thing
they are asking for and the answer is no.

**The app draws the same shapes.** `BrandMark` in
`apps/mobile/lib/src/core/widgets/primitives.dart` paints the generated
`brand_outlines.dart`. Regenerate; never edit that file by hand.

## Files

- `mark.py` — the B: its three shapes, colours and place on the tile
- `wordmark.py` — the name as outlines, for the lockups
- `icon.py` — the tile and the five colourway/geometry variants
- `raster.py` — SVG to PNG at an exact size, via headless Chrome
- `generate.py` — writes every output into place
