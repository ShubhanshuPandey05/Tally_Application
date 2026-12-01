import './security.css';

/*
 * Every claim here is true of the code that ships. If one stops being true, it
 * comes off this page before the release goes out -- a security page that has
 * drifted is worse than no security page.
 */
const ENTRIES = [
  [
    'Somebody on the internet tries to reach Tally',
    'No port is opened to the internet. The connector only dials out, over TLS, and it is the only part of Bizector that talks to Tally.',
  ],
  [
    'Our database is copied',
    'Each company’s books are sealed with AES-256-GCM under that company’s own key, and that key is locked by one that never leaves AWS KMS. The copy opens nothing.',
  ],
  [
    'An entry from a phone upsets the books',
    'Unless the shop PC is set otherwise it arrives optional, and touches no balance until somebody approves it inside TallyPrime.',
  ],
  [
    'An entry is booked twice',
    'A write is never retried. If Tally’s reply is lost the app says so, and asks you to look in the Day Book.',
  ],
  [
    'A member of staff sees too much',
    'Access is given company by company, then by report, ledger group and stock group. It is enforced on the server, not hidden on the screen.',
  ],
  [
    'A shop PC is sold or stolen',
    'Re-pair it from the app. The old credential stops working at once, and your companies and history stay.',
  ],
  [
    'A password is guessed or leaked',
    'Passwords are hashed with Argon2id and sign-ins are rate limited. A reset signs out every device.',
  ],
  [
    'Another customer asks for your company',
    'They are told it does not exist. Every request is checked against the business that owns the data, and recorded.',
  ],
];

export default function Security() {
  return (
    <section className="sec" id="security">
      <div className="shell sec-grid">
        <div className="sec-head">
          <h2>For every risk, a contra entry.</h2>
          <p className="lead">
            Your books are the most private thing your business owns. This is what stands against
            each way they could go wrong.
          </p>
        </div>

        <div className="sec-book" role="table" aria-label="Risks and what answers them">
          <div className="sec-row sec-cols" role="row">
            <span role="columnheader">Dr. What could go wrong</span>
            <span role="columnheader">Cr. What is done about it</span>
          </div>
          {ENTRIES.map(([risk, answer]) => (
            <div className="sec-row" role="row" key={risk}>
              <b role="cell">{risk}</b>
              <p role="cell">{answer}</p>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
