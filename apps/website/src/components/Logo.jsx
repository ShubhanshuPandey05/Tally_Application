/*
 * The lockup: the B, then the name in Sora 600.
 *
 * The B is `public/mark.svg`, generated with every other icon by
 * `tools/brand` -- never redrawn here, so the nav and the launcher icon are
 * the same drawing. The name is live text in the site's own Sora; the outlined
 * lockup for documents and print is in `marketing/bizector-brand`.
 */
export default function Logo() {
  return (
    <span className="logo" aria-label="Bizector">
      <img className="logo-mark" src="/mark.svg" alt="" width="17" height="26" />
      <span className="logo-word">Bizector</span>
    </span>
  );
}
