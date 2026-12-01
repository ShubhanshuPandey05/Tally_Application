import { useEffect, useRef, useState } from 'react';

import { MARK } from './lockup.js';
import { SETUP_STEPS } from '../data/downloads.js';
import { Link } from '../router.jsx';
import './connect.css';

const PARTS = [
  {
    key: 'sun',
    title: 'The original',
    body: 'TallyPrime stays on the PC where it already runs. Nothing on the internet can reach it, and your data files are never moved.',
  },
  {
    key: 'butter',
    title: 'The connector',
    body: 'A small program on that same PC. It reads Tally inside the machine and dials out to us, the way a browser does. No port to open, no static IP, no router settings.',
  },
  {
    key: 'blue',
    title: 'The copy',
    body: 'Your figures, sealed under a key that belongs to your company alone, and on the phones you allow. If the PC is off, the app shows the last figures and says when they were read.',
  },
];

/** The logo, drawn as what it means. */
export default function Connect() {
  const ref = useRef(null);
  const [seen, setSeen] = useState(false);

  useEffect(() => {
    const watch = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) {
          setSeen(true);
          watch.disconnect();
        }
      },
      { threshold: 0.2 },
    );
    watch.observe(ref.current);
    return () => watch.disconnect();
  }, []);

  return (
    <section className="connect on-carbon" id="connect">
      <div className="shell">
        <h2>Two sheets, and where they meet.</h2>

        <div className={`connect-grid${seen ? ' is-in' : ''}`} ref={ref}>
          <svg className="connect-mark" viewBox="158 103.52 196 296.96" aria-hidden="true">
            <path className="cm-blue" fill="#2d5bff" d={MARK.blue} />
            <path className="cm-sun" fill="#fec131" d={MARK.sun} />
            <path className="cm-butter" fill="#ffe3a0" d={MARK.butter} />
          </svg>

          <ul className="connect-parts">
            {PARTS.map((part) => (
              <li key={part.key} className={`cp-${part.key}`}>
                <h3>{part.title}</h3>
                <p>{part.body}</p>
              </li>
            ))}
          </ul>
        </div>

        <div className="setup">
          <h3>Setting it up, once</h3>
          <ol>
            {SETUP_STEPS.map((step) => (
              <li key={step.n}>
                <span className="setup-n num">{step.n}</span>
                <div>
                  <b>{step.title}</b>
                  <p>{step.body}</p>
                </div>
              </li>
            ))}
          </ol>
          <p className="setup-more">
            The keys to press, and what to do when it does not connect, are in the{' '}
            <Link className="link" to="/docs">
              setup guide
            </Link>
            .
          </p>
        </div>
      </div>
    </section>
  );
}
