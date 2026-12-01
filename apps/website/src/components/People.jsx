import { useState } from 'react';

import { DAYBOOK, money } from '../data/ledger.js';
import './people.css';

/*
 * The access switches, working.
 *
 * The rule shown here is the product's own: a voucher that touches anything
 * hidden is hidden whole, and totals count only what is left. `touches` names
 * the ledger groups each voucher in the sample books really posts to.
 */
const GROUPS = ['Sundry Debtors', 'Sundry Creditors', 'Bank Accounts', 'Cash-in-Hand'];

const CASH = new Set(['R/2627/0300']);

function touches(row) {
  if (row[2] === 'Sales') return ['Sundry Debtors'];
  if (row[2] === 'Payment') return ['Sundry Creditors', 'Bank Accounts'];
  return ['Sundry Debtors', CASH.has(row[3]) ? 'Cash-in-Hand' : 'Bank Accounts'];
}

const ROWS = DAYBOOK[2].filter((r) => r[0] >= '16');

export default function People() {
  const [off, setOff] = useState(() => new Set(['Sundry Creditors', 'Bank Accounts']));

  const flip = (group) =>
    setOff((current) => {
      const next = new Set(current);
      if (!next.delete(group)) next.add(group);
      return next;
    });

  const left = ROWS.filter((row) => !touches(row).some((g) => off.has(g)));
  const sum = left.reduce((n, r) => n + Math.round(r[4] * 100), 0) / 100;

  return (
    <section className="people">
      <div className="shell people-grid">
        <div className="people-book">
          <div className="people-top num">
            <span>Day Book, 16 and 17 November</span>
            <b>
              {left.length} of {ROWS.length} vouchers
            </b>
          </div>
          <ul className="num" aria-live="polite">
            {ROWS.map((row) => {
              const hidden = !left.includes(row);
              return (
                <li key={row[3]} className={hidden ? 'is-gone' : ''} aria-hidden={hidden}>
                  <div>
                    <p>
                      <span>{row[1]}</span>
                      <small>{row[2]}</small>
                      <b>{money(row[4])}</b>
                    </p>
                  </div>
                </li>
              );
            })}
          </ul>
          <div className="people-sum num">
            <span>Total value</span>
            <b>₹{money(sum)}</b>
          </div>
        </div>

        <div className="people-copy">
          <h2>Let the counter see the sales. Not the bank.</h2>
          <p className="lead">
            Each person is given companies, then reports, ledger groups and stock groups inside
            them. What you switch off is not greyed out on their phone. It is gone, and the totals
            leave it out.
          </p>
          <fieldset className="people-switches">
            <legend>Ledger groups this person can open</legend>
            {GROUPS.map((group) => (
              <label key={group}>
                <input type="checkbox" checked={!off.has(group)} onChange={() => flip(group)} />
                <span>{group}</span>
                <i aria-hidden="true" />
              </label>
            ))}
          </fieldset>
        </div>
      </div>
    </section>
  );
}
