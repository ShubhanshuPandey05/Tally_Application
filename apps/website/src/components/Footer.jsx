import Logo from './Logo.jsx';
import Phone from './Phone.jsx';
import { Link, useRoute } from '../router.jsx';
import { useManifest, useStats } from '../hooks.js';
import { CONTACT_EMAIL, PLAY_URL } from '../data/site.js';
import './footer.css';

const SHOT = [
  {
    src: '/shots/dark.webp',
    alt: 'The app’s home screen in its dark skin.',
    dark: true,
  },
];

/*
 * Live counts, once there are enough of them to mean something. Below that the
 * line is left out: a true "3 businesses" is not a reason to install anything,
 * and rounding it up is not something this page does.
 */
const WORTH_SAYING = 25;
const COUNT = new Intl.NumberFormat('en-IN');

function Counts() {
  const stats = useStats();
  if (!stats || stats.businesses < WORTH_SAYING) return null;
  return (
    <p className="closing-counts num">
      {COUNT.format(stats.businesses)} businesses. {COUNT.format(stats.companies)} companies read.{' '}
      {COUNT.format(stats.connected_now)} Tally PCs connected right now.
    </p>
  );
}

function Closing() {
  const { connector, android } = useManifest();
  return (
    <section className="closing on-carbon">
      <div className="shell closing-grid">
        <div>
          <h2>Know the day’s numbers before the shutter comes down.</h2>
          <div className="closing-acts">
            <a className="btn btn-sun" href={connector.url} download>
              Download for Windows
            </a>
            {android ? (
              <a className="act" href={PLAY_URL}>
                Get it on Google Play
              </a>
            ) : null}
          </div>
          <Counts />
        </div>
        <div className="closing-phone">
          <Phone shots={SHOT} />
        </div>
      </div>
    </section>
  );
}

export default function Footer() {
  const route = useRoute();
  return (
    <>
      {['/docs', '/privacy', '/delete-account'].includes(route) ? null : <Closing />}
      <footer className="foot on-carbon">
        <div className="shell">
          <div className="foot-top">
            <Link to="/" aria-label="Bizector home">
              <Logo height={30} />
            </Link>
            <nav aria-label="Footer">
              <Link to="/#phone">On the phone</Link>
              <Link to="/#reports">Reports</Link>
              <Link to="/#connect">How it connects</Link>
              <Link to="/#security">Security</Link>
              <Link to="/#download">Download</Link>
              <Link to="/docs">Setup guide</Link>
              <Link to="/docs#trouble">Troubleshooting</Link>
              <Link to="/privacy">Privacy policy</Link>
              <Link to="/delete-account">Delete your account</Link>
              <a href={`mailto:${CONTACT_EMAIL}`}>{CONTACT_EMAIL}</a>
            </nav>
          </div>
          <p className="foot-legal">
            © {new Date().getFullYear()} Bizector. TallyPrime is a trademark of Tally Solutions Pvt.
            Ltd. Bizector is an independent product and is not affiliated with Tally Solutions.
          </p>
        </div>
      </footer>
    </>
  );
}
