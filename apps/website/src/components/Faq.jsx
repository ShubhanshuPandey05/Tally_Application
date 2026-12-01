import { CONTACT_EMAIL } from '../data/site.js';
import './faq.css';

const ITEMS = [
  {
    q: 'Can Bizector change anything in Tally?',
    a: 'It can add a voucher that somebody wrote on the phone, and that voucher arrives as optional unless the shop PC is set otherwise. It cannot edit or delete anything already in your books.',
  },
  {
    q: 'Do I need a static IP, or to open a port?',
    a: 'Neither. The connector makes an outbound connection and keeps it open, the same direction your browser reaches a website.',
  },
  {
    q: 'What if the Tally PC is switched off?',
    a: 'The app keeps showing the figures it last read, with the time it read them, and catches up by itself when the PC is back.',
  },
  {
    q: 'Will it slow Tally down while we are billing?',
    a: 'The app reads stored figures, so ten people on the dashboard cost Tally the same as one. How hard the PC is worked is set on the PC itself: Gentle, Normal or Fast.',
  },
  {
    q: 'How far back can I see?',
    a: 'Every financial year your books cover, from their first day. Cash and stock balances are always today’s, because that is how Tally reports them.',
  },
  {
    q: 'We have Tally on more than one PC.',
    a: 'Each PC has its own connector and is paired on its own, so the app can name the branch that has gone offline instead of quietly showing a smaller total.',
  },
  {
    q: 'Which TallyPrime do I need?',
    a: 'Any that can act as a server on port 9000. The connector comes with a check that tells you in one click whether yours is set up.',
  },
  {
    q: 'Is there an iPhone app?',
    a: 'Not yet. Android today, downloaded from this site.',
  },
];

export default function Faq() {
  return (
    <section id="faq" className="faq">
      <div className="shell faq-grid">
        <div className="faq-head">
          <h2>Asked before installing.</h2>
          <p>
            Something else?{' '}
            <a className="link" href={`mailto:${CONTACT_EMAIL}`}>
              {CONTACT_EMAIL}
            </a>
          </p>
        </div>
        <dl>
          {ITEMS.map((item) => (
            <div key={item.q}>
              <dt>{item.q}</dt>
              <dd>{item.a}</dd>
            </div>
          ))}
        </dl>
      </div>
    </section>
  );
}
