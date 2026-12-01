import { INNER, MARK, OUTER, WORD } from './lockup.js';

/** The lockup. The name takes `currentColor`; the B keeps its three. */
export default function Logo({ height = 26 }) {
  // The kit's artboard is 1004 x 256 with a 40-unit margin; cropped to the
  // drawing so the logo aligns with the text column it sits in.
  return (
    <svg className="logo" viewBox="40 34 924 182" height={height} role="img" aria-label="Bizector">
      <g transform={OUTER}>
        <g transform={INNER}>
          <path fill="#2d5bff" d={MARK.blue} />
          <path fill="#fec131" d={MARK.sun} />
          <path fill="#ffe3a0" d={MARK.butter} />
        </g>
        <path fill="currentColor" d={WORD} />
      </g>
    </svg>
  );
}
