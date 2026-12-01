import './phone.css';

/**
 * A real screen of the app in a plain handset.
 *
 * `shots` are the app's own screenshots (the sample company, 17 November 2026)
 * and only one is showing. A shot may carry `mark`, the place on that screen,
 * in percent, where the figure being talked about is printed: the same
 * highlighter runs over it as over the rows on the paper.
 */
export default function Phone({ shots, active = 0, marked = true, className = '', eager = false }) {
  return (
    <div className={`phone ${className}`}>
      <div className="phone-glass">
        <div className={`phone-bar${shots[active].dark ? ' is-dark' : ''}`} aria-hidden="true">
          <span>9:12</span>
          <svg viewBox="0 0 54 14" fill="currentColor">
            <path d="M0 10h3v4H0zM5 7h3v7H5zM10 4h3v10h-3zM15 0h3v14h-3z" />
            <path
              d="M27 1h20a3 3 0 0 1 3 3v6a3 3 0 0 1-3 3H27a3 3 0 0 1-3-3V4a3 3 0 0 1 3-3Z"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.6"
            />
            <path d="M27 4h14v6H27zM51.5 5h2v4h-2z" />
          </svg>
        </div>
        <div className="phone-view">
          {shots.map((shot, i) => (
            <img
              key={shot.src}
              src={shot.src}
              alt={i === active ? shot.alt : ''}
              width="780"
              height="1560"
              className={i === active ? 'is-on' : ''}
              loading={eager && i === 0 ? 'eager' : 'lazy'}
              decoding="async"
            />
          ))}
          {shots.map((shot, i) =>
            shot.mark ? (
              <span
                key={`${shot.src}-mark`}
                aria-hidden="true"
                className={`phone-mark${shot.mark.ring ? ' is-ring' : ''}${
                  marked && i === active ? ' is-on' : ''
                }`}
                style={{
                  left: `${shot.mark.x}%`,
                  top: `${shot.mark.y}%`,
                  width: `${shot.mark.w}%`,
                  height: `${shot.mark.h}%`,
                }}
              />
            ) : null,
          )}
        </div>
      </div>
    </div>
  );
}
