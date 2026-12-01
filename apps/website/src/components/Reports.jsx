import { REPORTS, REPORT_COUNT, TOP_REPORTS } from '../data/site.js';
import './reports.css';

/** The index at the back of the book: names, not tiles. */
export default function Reports() {
  return (
    <section className="reports" id="reports">
      <div className="shell">
        <div className="reports-head">
          <h2>{REPORT_COUNT} reports, under the names you already use.</h2>
          <p className="lead">
            For any financial year your books cover. A party’s statement, its pending bills, a
            voucher or a tax invoice can be sent from the phone as a PDF.
          </p>
        </div>

        <div className="reports-grid">
          {REPORTS.map((group) => (
            <div className="reports-group" key={group.group}>
              <h3>{group.group}</h3>
              <ul>
                {group.items.map(([name, detail]) => (
                  <li key={name}>
                    <b>{name}</b>
                    <span>{detail}</span>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>

        <div className="reports-top">
          <h3>Top</h3>
          <ul>
            {TOP_REPORTS.map((name) => (
              <li key={name}>{name}</li>
            ))}
          </ul>
        </div>
      </div>
    </section>
  );
}
