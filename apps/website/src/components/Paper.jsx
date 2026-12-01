import { COMPANY, CUSTOMERS, DAYBOOK, DEBTORS, STOCK, money, total } from '../data/ledger.js';
import './paper.css';

/*
 * Continuous stationery: the sprocket-fed paper a Tally printout comes out on.
 *
 * Four kinds of page are printed on it, all from the sample books, and each one
 * adds up to the figure on the app's own screen beside it. `marks` names the
 * rows the highlighter runs over; `on` draws it.
 */

const DEBIT = new Set(['Sales', 'Payment']);

function Head({ title, period, copy = 'Duplicate' }) {
  return (
    <div className="pg-head">
      <div>
        <b>{COMPANY}</b>
        <span>{title}</span>
      </div>
      <div>
        <b className="pg-copy">{copy}</b>
        <span>{period}</span>
      </div>
    </div>
  );
}

function Total({ label, cells, kind }) {
  return (
    <div className={`pg-row pg-total ${kind}`}>
      <span>{label}</span>
      {cells.map((cell, i) => (
        <span key={i}>{cell}</span>
      ))}
    </div>
  );
}

export function DayBookPage({ rows, sum = false, on = false, title = 'Day Book' }) {
  const marked = sum ? rows.filter((r) => r[0] === '17-Nov-26' && r[2] === 'Sales') : [];
  return (
    <div className={`page${on ? ' is-on' : ''}`}>
      <Head title={title} period={`${rows[0][0]} to ${rows[rows.length - 1][0]}`} />
      <div className="pg-row pg-cols pg-day">
        <span>Date</span>
        <span>Particulars</span>
        <span>Vch type</span>
        <span>Vch no.</span>
        <span>Amount</span>
      </div>
      <div className="pg-body">
        {rows.map((r) => {
          const at = marked.indexOf(r);
          return (
            <div
              key={r[3]}
              className={`pg-row pg-day${at >= 0 ? ' is-marked' : ''}`}
              style={at >= 0 ? { '--i': at } : undefined}
            >
              <span>{r[0]}</span>
              <span>{r[1]}</span>
              <span>{r[2]}</span>
              <span>{r[3]}</span>
              <span>
                {money(r[4])} <i>{DEBIT.has(r[2]) ? 'Dr' : 'Cr'}</i>
              </span>
            </div>
          );
        })}
      </div>
      {sum ? (
        <Total kind="pg-sum" label="Sales on 17-Nov-26, three bills" cells={[<>{money(total(marked, 4))} <i>Dr</i></>]} />
      ) : (
        <Total kind="pg-sum pg-cont" label="Carried over" cells={['']} />
      )}
    </div>
  );
}

export function DebtorsPage({ on }) {
  return (
    <div className={`page${on ? ' is-on' : ''}`}>
      <Head title="Sundry Debtors, bills outstanding" period="as on 17-Nov-26" />
      <div className="pg-row pg-cols pg-debt">
        <span>Party</span>
        <span>Bills</span>
        <span>Pending</span>
        <span>Overdue</span>
      </div>
      <div className="pg-body pg-tall">
        <i className="pg-colmark" aria-hidden="true" />
        {DEBTORS.map((r) => (
          <div key={r[0]} className="pg-row pg-debt">
            <span>{r[0]}</span>
            <span>{r[1]}</span>
            <span>{money(r[2])}</span>
            <span>{money(r[3])}</span>
          </div>
        ))}
      </div>
      <Total
        kind="pg-debt"
        label="Grand total"
        cells={[total(DEBTORS, 1), money(total(DEBTORS, 2)), money(total(DEBTORS, 3))]}
      />
    </div>
  );
}

export function StockPage({ on }) {
  return (
    <div className={`page${on ? ' is-on' : ''}`}>
      <Head title="Stock Summary, closing balance" period="as on 17-Nov-26" />
      <div className="pg-row pg-cols pg-stock">
        <span>Item</span>
        <span>Quantity</span>
        <span>Rate</span>
        <span>Value</span>
      </div>
      <div className="pg-body">
        {STOCK.map((r) => (
          <div key={r[0]} className="pg-row pg-stock">
            <span>{r[0]}</span>
            <span>
              {r[1]} {r[2]}
            </span>
            <span>{money(r[3])}</span>
            <span>{money(r[4])}</span>
          </div>
        ))}
      </div>
      <div className="pg-row pg-total pg-stock is-marked" style={{ '--i': 0 }}>
        <span>Grand total, {STOCK.length} items</span>
        <span />
        <span />
        <span>{money(total(STOCK, 4))}</span>
      </div>
    </div>
  );
}

export function CustomersPage({ on }) {
  return (
    <div className={`page${on ? ' is-on' : ''}`}>
      <Head title="Sales, party-wise" period="1-Apr-26 to 17-Nov-26" />
      <div className="pg-row pg-cols pg-cust">
        <span>Party</span>
        <span>Bills</span>
        <span>Bill amount</span>
      </div>
      <div className="pg-body pg-tall">
        {CUSTOMERS.map((r, i) => (
          <div
            key={r[0]}
            className={`pg-row pg-cust${i === 0 ? ' is-marked' : ''}`}
            style={i === 0 ? { '--i': 0 } : undefined}
          >
            <span>{r[0]}</span>
            <span>{r[1]}</span>
            <span>{money(r[2])}</span>
          </div>
        ))}
      </div>
      <Total
        kind="pg-cust"
        label="Ten largest"
        cells={[total(CUSTOMERS, 1), money(total(CUSTOMERS, 2))]}
      />
    </div>
  );
}

/** The whole roll. `page` is the sheet facing the reader; `on` lights its marks. */
export default function Roll({ step, on }) {
  return (
    <div className="roll" style={{ '--page': step + 5 }} aria-hidden="true">
      {/* Far away, only ever seen as texture: the same two pages again. */}
      <DayBookPage rows={DAYBOOK[0]} />
      <DayBookPage rows={DAYBOOK[1]} />
      <DayBookPage rows={DAYBOOK[0]} />
      <DayBookPage rows={DAYBOOK[0]} />
      <DayBookPage rows={DAYBOOK[1]} />
      <DayBookPage rows={DAYBOOK[2]} sum on={on && step === 0} />
      <DebtorsPage on={on && step === 1} />
      <StockPage on={on && step === 2} />
      <CustomersPage on={on && step === 3} />
      <DayBookPage rows={DAYBOOK[1]} />
    </div>
  );
}
