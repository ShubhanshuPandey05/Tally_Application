import { useEffect, useRef, useState } from 'react';

import Phone from './Phone.jsx';
import Roll, { CustomersPage, DayBookPage, DebtorsPage, StockPage } from './Paper.jsx';
import { DAYBOOK } from '../data/ledger.js';
import { Link } from '../router.jsx';
import { useManifest, useMedia, mb } from '../hooks.js';
import { PLAY_URL } from '../data/site.js';
import './stage.css';

/*
 * The opening, and the argument.
 *
 * Paper comes out of the distance towards the phone. Scrolling stands it up,
 * and then four questions an owner asks are each answered twice: on the page,
 * where the rows are marked and ruled off, and on the app's own screen, where
 * the same figure is. They agree because both come from the same books, and
 * anybody who adds up the column will find that they do.
 */

export const STEPS = [
  {
    q: 'How much did we sell today?',
    a: 'Three bills, marked. They add up to the figure on the phone because that is where the figure came from, and a tap takes you back down to each bill.',
    shot: {
      src: '/shots/dash.webp',
      alt: 'The app’s home screen. Today’s sales are ₹19,870, above cash and bank, receivables, payables and stock value.',
      mark: { x: 6.1, y: 17.9, w: 29.5, h: 4.5, ring: true },
    },
  },
  {
    q: 'Who owes us, and who is late?',
    a: '369 bills from twelve parties, aged from each bill’s own due date. Open a party for its bills, and share the statement as a PDF.',
    shot: {
      src: '/shots/receivables.webp',
      alt: 'The receivables report. ₹31,72,571.02 is outstanding and ₹20,17,352.12 of it is overdue, party by party.',
      mark: { x: 69.2, y: 15, w: 24, h: 2.6 },
    },
  },
  {
    q: 'What is lying in the godown?',
    a: 'Every item with its quantity, rate and value. Running low, negative and slow-moving stock each have a list of their own.',
    shot: {
      src: '/shots/stock.webp',
      alt: 'The stock summary. Sixteen items worth ₹7,66,970.00.',
      mark: { x: 6, y: 33.9, w: 27, h: 2.8 },
    },
  },
  {
    q: 'Who buys the most from us?',
    a: 'Customers ranked by bills, quantity or amount, for any financial year your books cover. Suppliers, items and expenses rank the same way.',
    shot: {
      src: '/shots/customers.webp',
      alt: 'The top customers report. Maheshwari Electricals is first with 99 bills worth ₹8,94,718.77.',
      mark: { x: 6, y: 29.7, w: 88, h: 3.3 },
    },
  },
];

const SHOTS = STEPS.map((step) => step.shot);
const TILT = 0.95; // screens of scroll it takes the paper to stand up
const DWELL = 0.8; // screens of scroll each question holds

const clamp = (n, lo = 0, hi = 1) => Math.min(hi, Math.max(lo, n));

function Copy() {
  const { connector, android } = useManifest();
  return (
    <>
      <h1>
        Tally keeps the original. <span>You carry the copy.</span>
      </h1>
      <p className="lead">
        Bizector puts your TallyPrime on your phone: what you sold, what is in the bank, who
        owes you and what is in stock. Tally itself stays on your PC, closed to the internet.
      </p>
      <div className="stage-acts">
        <a className="btn btn-sun" href={connector.url} download>
          Download for Windows <small className="num">{mb(connector.size_bytes)}</small>
        </a>
        {android ? (
          <a className="act" href={PLAY_URL}>
            Get it on Google Play
          </a>
        ) : null}
      </div>
      <p className="stage-fine">
        Free for seven days, counted from the day you link your first company.
      </p>
    </>
  );
}

function Pinned({ still = false }) {
  const root = useRef(null);
  const pin = useRef(null);
  const [step, setStep] = useState(0);
  const [phase, setPhase] = useState('open'); // open | moving | flat
  const [lit, setLit] = useState(false);

  // The first marks are drawn once the page has settled, so the reader sees
  // the pen move rather than finding a page that was already marked.
  useEffect(() => {
    const id = setTimeout(() => setLit(true), 500);
    return () => clearTimeout(id);
  }, []);

  useEffect(() => {
    if (still) return undefined;
    let frame = 0;
    const read = () => {
      frame = 0;
      const vh = window.innerHeight;
      const y = -root.current.getBoundingClientRect().top;
      const raw = clamp(y / (vh * TILT));
      const t = raw * raw * (3 - 2 * raw);
      pin.current.style.setProperty('--t', t.toFixed(4));
      setPhase(raw <= 0.02 ? 'open' : raw >= 0.97 ? 'flat' : 'moving');
      setStep(clamp(Math.floor((y - vh * TILT) / (vh * DWELL)), 0, STEPS.length - 1));
    };
    const queue = () => {
      if (!frame) frame = requestAnimationFrame(read);
    };
    read();
    window.addEventListener('scroll', queue, { passive: true });
    window.addEventListener('resize', queue);
    return () => {
      cancelAnimationFrame(frame);
      window.removeEventListener('scroll', queue);
      window.removeEventListener('resize', queue);
    };
  }, [still]);

  const go = (i) => {
    const vh = window.innerHeight;
    const top = root.current.getBoundingClientRect().top + window.scrollY;
    window.scrollTo({ top: top + vh * (TILT + DWELL * (i + 0.3)), behavior: 'smooth' });
  };

  return (
    <section className={`stage on-carbon${still ? ' is-still' : ''}`} ref={root} id="top">
      <div className="stage-pin" ref={pin} data-phase={phase}>
        <div className="roll-scene">
          <Roll step={step} on={lit} />
          <div className="roll-far" />
        </div>

        <Phone className="stage-phone" shots={SHOTS} active={step} marked={lit} eager />

        <div className="stage-copy" inert={phase === 'flat' ? '' : undefined}>
          <Copy />
        </div>

        <div className="stage-ask" inert={phase === 'flat' ? undefined : ''}>
          <h2 className="stage-ask-head">Four things an owner asks before locking up.</h2>
          <ol>
            {STEPS.map((item, i) => (
              <li key={item.q} className={i === step ? 'is-on' : ''}>
                <button type="button" onClick={() => go(i)} aria-current={i === step}>
                  {item.q}
                </button>
                <div className="stage-answer">
                  <p>{item.a}</p>
                </div>
              </li>
            ))}
          </ol>
          <p className="stage-fine">A sample company. The figures are invented; the sums are not.</p>
        </div>
      </div>
    </section>
  );
}

const PAGES = [
  <DayBookPage key="d" rows={DAYBOOK[2]} sum on />,
  <DebtorsPage key="b" on />,
  <StockPage key="s" on />,
  <CustomersPage key="c" on />,
];

/** The four answers laid out to be read instead of scrolled through. */
function Steps() {
  return (
    <div className="shell flow-steps">
      <h2>Four things an owner asks before locking up.</h2>
      <div className="flow-list">
        {STEPS.map((item, i) => (
          <article key={item.q}>
            <h3>{item.q}</h3>
            <p>{item.a}</p>
            <div className="flow-pair">
              <div className="flow-page" aria-hidden="true">
                {PAGES[i]}
              </div>
              <Phone shots={[item.shot]} />
            </div>
          </article>
        ))}
      </div>
      <p className="stage-fine">A sample company. The figures are invented; the sums are not.</p>
    </div>
  );
}

/** The same argument without the pinning, for a small screen. */
function Flow() {
  return (
    <section className="flow on-carbon" id="top">
      <div className="shell flow-copy">
        <Copy />
      </div>
      <div className="flow-scene">
        <div className="roll-scene">
          <Roll step={0} on />
          <div className="roll-far" />
        </div>
        <Phone className="stage-phone" shots={[SHOTS[0]]} eager />
      </div>
      <Steps />
    </section>
  );
}

export default function Stage() {
  const wide = useMedia('(min-width: 981px) and (min-height: 560px)');
  const still = useMedia('(prefers-reduced-motion: reduce)');
  if (!wide) return <Flow />;
  // Somebody who has asked for less motion gets the opening as a picture and
  // the answers as a page: nothing is tied to their scrolling.
  if (still) {
    return (
      <>
        <Pinned still />
        <div className="flow is-wide on-carbon">
          <Steps />
        </div>
      </>
    );
  }
  return <Pinned />;
}
