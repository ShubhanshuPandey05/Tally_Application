import { useState } from 'react';

import Phone from './Phone.jsx';
import { DEBTORS, money } from '../data/ledger.js';
import './entry.css';

const AMOUNT = 24500;
const OWED = DEBTORS.find((r) => r[0] === 'Sai Traders')[2];

const SHOT = [
  {
    src: '/shots/entry.webp',
    alt: 'A receipt being entered on the phone: ₹24,500 from Sai Traders into Cash, with a button reading Send to TallyPrime.',
  },
];

/*
 * The one thing that writes. Shown as what it is -- a slip that has arrived and
 * waits -- because "it can write to my Tally" is the sentence that worries an
 * accountant, and the answer is a mechanism rather than a reassurance.
 */
export default function Entry() {
  const [approved, setApproved] = useState(false);

  return (
    <section className="entry" id="phone">
      <div className="shell entry-grid">
        <div className="entry-copy">
          <h2>Take the money. Write the receipt. Your accountant approves it.</h2>
          <p className="lead">
            A receipt, payment, sale, purchase or order can be entered on the phone. It reaches
            TallyPrime as an <b>optional voucher</b>: it is in the Day Book straight away, and it
            changes nothing until somebody un-marks it in Tally.
          </p>
          <p className="entry-note">
            The shop PC decides this, and a phone cannot overrule it. If the PC is off, the entry
            waits, and the app shows what is still waiting. Nothing already in Tally can be edited
            or deleted from a phone.
          </p>
        </div>

        <div className="entry-scene">
          <Phone className="entry-phone" shots={SHOT} />

          <div className={`slip${approved ? ' is-approved' : ''}`}>
            <div className="slip-head">
              <div>
                <b>Receipt voucher</b>
                <span>No. R/2627/0302</span>
              </div>
              <span className="slip-stamp" key={approved}>
                {approved ? 'Regular' : 'Optional'}
              </span>
            </div>
            <dl className="slip-lines num">
              <div>
                <dt>Cash</dt>
                <dd>{money(AMOUNT)} Dr</dd>
              </div>
              <div>
                <dt>To Sai Traders</dt>
                <dd>{money(AMOUNT)} Cr</dd>
              </div>
            </dl>
            <p className="slip-narr">Against bill S/2627/0712</p>
            <div className="slip-bal num" aria-live="polite">
              <span>Sai Traders owes</span>
              <b>{money(approved ? OWED - AMOUNT : OWED)}</b>
            </div>
            <div className="slip-switch" role="group" aria-label="Voucher state">
              <button type="button" aria-pressed={!approved} onClick={() => setApproved(false)}>
                As it arrives
              </button>
              <button type="button" aria-pressed={approved} onClick={() => setApproved(true)}>
                Approved in Tally
              </button>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
