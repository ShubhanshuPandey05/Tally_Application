# Bizector marketing site

The public site: what the product is, how it works, where to get the two things
a customer installs, and — at `/docs` — how to set them up.

React 18 + Vite, no UI framework and no runtime dependency beyond React itself.

```powershell
cd apps\website
npm install
npm run dev      # http://localhost:5173
npm run build    # -> dist/
npm run preview  # serve the build
```

## Layout

```
src/
  App.jsx                 chrome + which page
  router.jsx              two routes, thirty lines, no dependency
  hooks.js                media queries, release manifest, live stats, formatting
  styles/base.css         tokens, type, buttons
  data/site.js            contact address, the report list
  data/ledger.js          the sample books printed on the paper (generated)
  data/downloads.js       fallback release facts + the three setup steps
  pages/Home.jsx          the pitch
  pages/Docs.jsx          the setup guide
  components/*.jsx|.css   one section per file, styles beside the component
```

`/docs` is a client-side route. Caddy serves `index.html` for any unmatched
path, so a refresh or a shared link resolves; a static host without that
fallback would 404 it.

## Everything on the page has to be true

This site was rewritten once because it was not. It claimed seventeen reports
(there were ten at the time), eighteen dashboard widgets, a dashboard that opens in 0.4
seconds, store listings that did not exist, and three price tiers nobody had
agreed to. Marketing copy that outruns the build is not optimism; it is the
first support ticket.

Two rules keep it honest:

**Release facts come from the manifest, not from a person.** `useManifest()`
fetches `/downloads/manifest.json` — the file `python run.py publish` generates
by measuring the bytes actually being served — and takes version, size and
SHA-256 from it. `PUBLISHED` in `data/downloads.js` is only the fallback for
before that resolves and for a dev server with no manifest, and it describes the
**last published build**, which is not necessarily the version in the source
tree. If a fetch fails the page still offers the download; it just stops
claiming a version.

**Live counts come from the database, and wait until they mean something.**
`useStats()` fetches `/v1/public/stats` — aggregate counts, no names, no
identifiers — and the closing section prints them once there are twenty-five
businesses. Below that the line is left out rather than rounded up, and a failed
or disabled endpoint drops it rather than falling back to zeros. In production
Caddy serves the site and the API from one hostname so the request is
same-origin; `vite.config.js` proxies `/v1` in development so that stays true
there. `BIZECTOR_PUBLIC_STATS_ENABLED=false` removes it with no rebuild.

**The paper adds up.** `data/ledger.js` is not typed by hand. It is the demo
generator's books for 17 November 2026, the day the screenshots in
`public/shots` were taken, so the rows marked on the paper sum to the figure on
the phone beside them to the paisa. Retake the screenshots and regenerate this
file together. An accountant will add up the column.

**Product claims match the shipped app.** The report list in `data/site.js` is
the app's report index. The security section states only what the code does. If
one of those stops being true, it comes off this page in the same change — a
claim that has quietly drifted is worse than no claim.

## Design

**The bill book** (decided 2026-12-01). Every shop that uses Tally has used a
multi-copy bill book: a deep blue carbon, a yellow duplicate, and the mark a pen
leaves through both. Those are the logo's colours and the product is the same
arrangement, so the page is built out of it: *Tally keeps the original, you
carry the copy.*

- **Carbon, paper, highlighter.** Carbon is the ground behind the paper. Paper
  is only ever an actual sheet, never a background tint. The highlighter marks
  the thing being answered, and the one action on a carbon ground.
- **Ruled, not boxed.** Sections are separated by rules and space. A finished
  total is ruled twice, as in a ledger. There are no icon tiles and no cards.
- **One moving thing.** The opening roll of continuous stationery stands up as
  the reader scrolls and is marked. Nothing else on the page animates on scroll
  beyond the logo closing once, and somebody who asks for reduced motion gets
  the same argument as a still page.
- **Anek Latin**, from Ek Type in Mumbai: one variable family, wide for
  headings, condensed for rows of figures, with its own rupee sign. Plex Mono
  only for checksums, paths and commands.

Screens shown on the page are the app's own, in `public/shots`. Do not draw a
screen the app does not have.

**The logo** is drawn by `tools/brand` (`mark.py`, `icon.py`, `generate.py`),
which writes `public/favicon.svg`, `public/apple-touch-icon.png` and
`public/mark.svg`. **They are generated: edit `tools/brand` and re-run it, never
the output.** The lockup in the nav is the brand kit's outlines
(`components/lockup.js`), so the name never waits for a webfont.

## Not on the page

- **Pricing.** There is no published price list and no self-service billing.
  The site states the trial and that plans are yearly, and quotes no figure.
- **An APK.** The app is installed and updated from Google Play only. The link
  appears when the manifest carries an Android entry, which is when
  `play_version` is set in `deploy/release-policy.json`; until then the page
  says it is coming. There is no iOS build.

`/privacy` and `/delete-account` are the addresses Google Play lists. Their text
is the app's own (`legal_documents.dart`), copied into `data/legal.json` by
`test/legal_test.dart`; edit it there.
