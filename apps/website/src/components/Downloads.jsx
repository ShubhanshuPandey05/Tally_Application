import { Link } from '../router.jsx';
import { useManifest, mb, shortHash } from '../hooks.js';
import { CONTACT_EMAIL } from '../data/site.js';
import './downloads.css';

function Artefact({ where, title, needs, artefact, points, action, children }) {
  const hash = shortHash(artefact.sha256);
  return (
    <article className="dl-row">
      <div className="dl-name">
        <p>{where}</p>
        <h3>{title}</h3>
      </div>
      <div className="dl-body">
        <ul>
          {points.map((point) => (
            <li key={point}>{point}</li>
          ))}
        </ul>
        <dl className="dl-facts num">
          <div>
            <dt>Needs</dt>
            <dd>{needs}</dd>
          </div>
          <div>
            <dt>Version</dt>
            <dd>
              {artefact.version}, {mb(artefact.size_bytes)}
            </dd>
          </div>
          {hash ? (
            <div>
              <dt>SHA-256</dt>
              <dd className="code" title={artefact.sha256}>
                {hash}
              </dd>
            </div>
          ) : null}
        </dl>
      </div>
      <div className="dl-act">
        <a className="btn" href={artefact.url} download>
          {action}
        </a>
        {children}
      </div>
    </article>
  );
}

export default function Downloads() {
  const { connector, android } = useManifest();

  return (
    <section id="download" className="dl">
      <div className="shell">
        <div className="dl-head">
          <h2>One on the Tally PC. One on your phone.</h2>
          <p className="lead">
            Seven days free, counted from the day you link your first company, for one company and
            two people. Plans after that are yearly: ask{' '}
            <a className="link" href={`mailto:${CONTACT_EMAIL}`}>
              us
            </a>{' '}
            or your Tally partner.
          </p>
        </div>

        <Artefact
          where="First, on the Tally PC"
          title="Windows connector"
          needs="Windows 10 or 11, 64-bit, with TallyPrime"
          artefact={connector}
          action="Download for Windows"
          points={[
            'Installs for your own user. No administrator rights.',
            'Sign in on the PC, or scan its code from your phone.',
            'Starts by itself and reconnects by itself.',
          ]}
        >
          <Link className="act" to="/docs#connector">
            Installation steps
          </Link>
        </Artefact>

        <Artefact
          where="Then, on your phone"
          title="Android app"
          needs="Android 6.0 or later"
          artefact={android}
          action="Download the APK"
          points={[
            'Dashboard, every report, and voucher entry.',
            'Light, dim and dark.',
            'Last figures stay readable when the PC is off.',
          ]}
        >
          <figure className="dl-qr">
            <img src="/qr-download.svg" alt="QR code that opens this page on a phone" width="108" height="108" />
            <figcaption>Reading this on a computer? Open it on the phone.</figcaption>
          </figure>
        </Artefact>

        <p className="dl-note">
          The installer is not code-signed yet, so Windows warns that the publisher is unknown:
          choose More info, then Run anyway. Android asks once to allow installs from your browser.
          Compare the SHA-256 if you want to be sure a file is ours. There is no iPhone app yet.
        </p>
      </div>
    </section>
  );
}
