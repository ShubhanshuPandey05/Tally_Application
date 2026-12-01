import { useManifest, mb } from '../hooks.js';
import { CONTACT_EMAIL, PLAY_URL } from '../data/site.js';
import { Link } from '../router.jsx';
import '../components/docs.css';

const TOC = [
  ['before', 'Before you start'],
  ['tally', '1 · Let Tally answer'],
  ['account', '2 · Create your account'],
  ['connector', '3 · Install the connector'],
  ['pc', '4 · Connect the PC'],
  ['companies', '5 · Choose your companies'],
  ['verify', 'Checking it works'],
  ['bulk', 'Several shops at once'],
  ['updates', 'Updates and removal'],
  ['trouble', 'Troubleshooting'],
  ['files', 'Where things are stored'],
];

/*
 * Every symptom below has been seen for real, and each row says what the thing
 * actually means rather than a step to try. A troubleshooting table that only
 * lists remedies teaches nobody anything, and the second time it happens the
 * customer is back on email.
 */
const TROUBLE = [
  [
    'The app says “Waiting for approval”',
    'Your account was made without a mobile number, or has already used its trial. Add the number when the app asks, or write to us and we will turn it on.',
  ],
  [
    'Signing in on the PC is refused',
    'Only an admin of the account can connect a PC, and not while still on a temporary password. Sign in to the app first and change it there.',
  ],
  [
    'The code on the PC will not scan',
    'Wipe the screen, turn the monitor brightness up, and hold the phone about a hand’s width away. If the code has been on screen a long time it may have expired — press “Show a new code” in that window.',
  ],
  [
    'The connector’s window says it cannot reach Bizector',
    'That PC has no internet, or something on its network is blocking it. The connection is the thing to fix, not the pairing.',
  ],
  [
    'The pairing screen stays on “Waiting for the PC…”',
    'You are on the typed path, and the connector has not reached us yet. On the PC, open Start → Bizector → Bizector Connector. It says whether this computer is paired and connected.',
  ],
  [
    '“Check Tally Connection” cannot reach Tally',
    'TallyPrime is closed, no company is open in it, or the gateway on port 9000 is off. Re-check step 1.',
  ],
  [
    'Everything is connected but a company shows nothing',
    'That company is not open in TallyPrime. Tally answers for a closed company with an empty result rather than an error, so the app can only report what it was given.',
  ],
  [
    'One part of the dashboard stays empty while the rest works',
    'That read is taking longer than the time it is allowed. Run “Check Tally Connection” and look at the timing table — anything marked SLOW cannot reach the dashboard in time.',
  ],
  [
    'Nothing responds, and Tally looks normal',
    'Look for an open dialog box in TallyPrime. Tally answers no requests at all while a message box is waiting for somebody to click OK.',
  ],
  [
    'Windows SmartScreen blocks the installer',
    'Expected until the file is code-signed. More info → Run anyway. Compare the SHA-256 shown on the download page first if you want to be certain.',
  ],
  [
    'The installer rejects the server address',
    'It has to begin with wss:// (or ws:// for a local test server).',
  ],
  [
    'You lost the secret key',
    'It is shown once and stored encrypted, so it cannot be handed back — and you no longer need it. In the app, open that PC and choose “Re-pair this computer”: it disconnects immediately, then shows a fresh code to scan. Its companies and everything already synced are kept.',
  ],
];

const PATHS = [
  ['Programs', '%LOCALAPPDATA%\\Programs\\Bizector Connector\\'],
  ['Pairing details', '…\\Bizector Connector\\connector.json'],
  ['Logs', '%LOCALAPPDATA%\\Bizector Connector\\logs'],
  ['Startup entry', 'Task Scheduler → Bizector Connector'],
];

export default function Docs() {
  const { connector, android } = useManifest();

  return (
    <main id="main">
      <div className="docs-hero">
        <div className="shell">
          <h1>Setting up Bizector</h1>
          <p>
            Five steps, done once: on the PC where TallyPrime already runs, and on the phone
            you will use. Most of the time is the first sync, which runs by itself.
          </p>
        </div>
      </div>

      <div className="shell docs-layout">
        <nav className="docs-toc" aria-label="On this page">
          <h2>On this page</h2>
          {TOC.map(([id, label]) => (
            <a key={id} href={`#${id}`}>
              {label}
            </a>
          ))}
        </nav>

        <div className="docs-body">
          <section id="before">
            <h2>Before you start</h2>
            <ul>
              <li>
                <b>A Windows PC running TallyPrime.</b> Windows 10 or 11, 64-bit. This
                is the machine the connector goes on — usually the billing PC.
              </li>
              <li>
                <b>An Android phone.</b> Android 6.0 or later. There is no iPhone app
                yet.
              </li>
              <li>
                <b>The company you want to see, open in Tally.</b> Bizector can only
                read companies that are open in TallyPrime. That is deliberate: it is
                what keeps you in control of what the app can see.
              </li>
              <li>
                <b>Internet on the PC.</b> Outbound only — no static IP, and no ports
                opened on your machine.
              </li>
            </ul>

            <div className="docs-callout">
              <b>You do not need administrator rights.</b>
              The connector installs for your Windows user only, so there is no UAC
              prompt and a shop owner can run it without calling anybody.
            </div>

            <p>
              The connector is on the{' '}
              <Link className="link" to="/#download">
                download page
              </Link>
              , version {connector.version} ({mb(connector.size_bytes)}). The app comes from{' '}
              {android ? (
                <a className="link" href={PLAY_URL}>
                  Google Play
                </a>
              ) : (
                'Google Play'
              )}
              .
            </p>
          </section>

          <section id="tally">
            <h2>1 · Let Tally answer</h2>
            <p>
              TallyPrime can answer requests from other programs on the same machine,
              but the setting is off out of the box. On the PC where Tally runs:
            </p>
            <ol>
              <li>
                Press <b>F1</b>, then <b>Settings</b>
              </li>
              <li>
                Open <b>Connectivity</b>, then <b>Client/Server configuration</b>
              </li>
              <li>
                Set <b>TallyPrime acts as</b> to <b>Both</b>
              </li>
              <li>
                Leave <b>Port</b> at <b>9000</b>
              </li>
              <li>Accept the screen</li>
            </ol>
            <p>
              That is the whole change, and it only allows programs on that same
              computer to talk to Tally. Nothing outside the machine gains access.
            </p>
          </section>

          <section id="account">
            <h2>2 · Create your account</h2>
            <p>
              Install the app from Google Play and tap <b>Create account</b>. It asks for your
              business name, your name, an email address, a mobile number and a password. If a
              Tally partner gave you a code, enter it here.
            </p>
            <div className="docs-callout">
              <b>Your trial has not started yet.</b>
              The seven free days are counted from the day you link your first company, not
              from today. Until then the app opens on a sample company, so you can look round
              before you get to the shop PC. The trial covers one company and two people.
            </div>
          </section>

          <section id="connector">
            <h2>3 · Install the connector</h2>
            <p>
              On the Tally PC, download{' '}
              <a className="link num" href={connector.url} download>
                {connector.file}
              </a>{' '}
              and run it. Windows will warn that the publisher is unknown, because the
              file is not code-signed yet: choose <b>More info</b> → <b>Run anyway</b>.
            </p>
            <p>
              The wizard asks for nothing. Setup copies the program in, registers it to
              start at every logon, starts it straight away, and opens the connector’s own
              window. Leave that on screen.
            </p>
            <p>
              You can reopen it at any time from <b>Start</b> → <b>Bizector</b> →{' '}
              <b>Bizector Connector</b>. It is the window that answers most questions
              about this computer: whether it is talking to us, whether TallyPrime is
              answering, which companies it feeds and who can see them.
            </p>
          </section>

          <section id="pc">
            <h2>4 · Connect the PC</h2>
            <p>
              <b>If you are at the PC,</b> sign in on the connector’s window with the email and
              password you registered with. That is all: the PC keeps no password, only a
              credential of its own, so changing your password later does not disconnect it.
            </p>
            <p>
              <b>If you are somewhere else,</b> ask whoever is there to press the link that
              shows a code and send you a photo of it. On your phone go to <b>Account</b> →{' '}
              <b>Tally PCs</b> → <b>Add a PC</b>.
            </p>
            <ol>
              <li>
                Give the computer a name you will recognise later — “Shop PC”, “Back
                office”, “Warehouse”. This is the name the app uses when it tells you
                which branch has gone offline.
              </li>
              <li>
                Tap <b>Scan the code on that PC</b> and point the camera at the square
                code on the screen in front of you.
              </li>
              <li>
                Check the computer name the app shows you, and confirm. It goes
                straight to <b>Choose companies</b>.
              </li>
            </ol>
            <div className="docs-callout">
              <b>Nothing is typed, and no key is shown to anybody.</b>
              The code on the PC only identifies that machine; the credentials travel
              from our server to it directly, encrypted. Photographing the screen does
              not give anyone your connection.
            </div>
            <p>
              If the camera is unavailable, <b>Type the details instead</b> on the same
              screen gives you an ID and a secret key to enter on the PC by hand. That
              key is shown once and stored encrypted, so nobody — us included — can
              read it back to you.
            </p>
          </section>

          <section id="companies">
            <h2>5 · Choose your companies</h2>
            <p>
              Tap <b>Choose companies</b> and pick the ones you want on your phone. Only
              companies currently open in TallyPrime appear in the list.
            </p>
            <p>
              The first sync then reads your history in small slices, pausing between
              them. It is deliberately unhurried: asking a desktop TallyPrime for a
              year of vouchers in one go is what makes Tally stop responding, and that
              PC is usually your billing counter. The dashboard fills in as it goes.
            </p>
            <div className="docs-callout">
              <b>Every financial year is read, from the first day of your books.</b>
              The newest comes first and the older ones fill in behind it. Cash and stock
              balances are always today’s, because that is how Tally reports them.
            </div>
          </section>

          <section id="verify">
            <h2>Checking it works</h2>
            <p>
              The installer adds shortcuts under <b>Start → Bizector</b>:
            </p>
            <ul>
              <li>
                <b>Connector Status</b> — is this PC paired, is it running, is it
                reaching us
              </li>
              <li>
                <b>Check Tally Connection</b> — can it talk to TallyPrime right now, and
                how long each read takes
              </li>
              <li>
                <b>Connector Logs</b> — opens the log folder
              </li>
            </ul>
            <p>
              A healthy status reports that this computer is paired and that the startup
              entry is running. In the app, <b>Account</b> → <b>Tally PCs</b> shows the
              same thing from the other side: the hostname, the connector version, how
              many companies it serves, and when it was last seen.
            </p>
          </section>

          <section id="bulk">
            <h2>Several shops at once</h2>
            <p>
              The installer takes command-line switches, so twenty PCs does not mean
              twenty wizards:
            </p>
            <pre>
              <code>{`${connector.file} /VERYSILENT /ID=<id> /SECRET=<secret>`}</code>
            </pre>
            <p>
              Add <code>/SERVER=wss://…</code> to point at a different backend.
              Supplying <code>/ID</code> and <code>/SECRET</code> is the only thing
              that brings the credentials page back — an ordinary install never sees
              it, because scanning is the path.
            </p>
            <p>
              You can also leave both out. Each machine then comes up unpaired,
              showing its own code, and gets scanned whenever somebody reaches it.
            </p>
            <p>
              <b>Each machine still needs its own pairing</b> — create a separate
              connection in the app for every one. One pairing shared across PCs would
              leave you unable to tell which shop went offline, which is most of the
              reason for listing them.
            </p>
          </section>

          <section id="updates">
            <h2>Updates and removal</h2>

            <h3>The connector</h3>
            <p>
              It updates itself. New builds install quietly, and only once your Tally
              has been idle for a while — an unrequested restart in the middle of
              billing is not something a shop forgives. You can also run a newer
              installer over the top by hand; your pairing survives it.
            </p>

            <h3>The app</h3>
            <p>
              It updates from Google Play, like any other app. When a newer version is out,
              the app says so and takes you to its page there.
            </p>

            <h3>Removing the connector</h3>
            <p>
              Settings → Apps → <b>Bizector Connector</b> → Uninstall. That takes away
              the startup entry, the program, the saved pairing and the logs — removing
              the product removes the credential with it.
            </p>
          </section>

          <section id="trouble">
            <h2>Troubleshooting</h2>
            <div className="docs-scroll">
              <table className="docs-table">
                <thead>
                  <tr>
                    <th>What you see</th>
                    <th>What it means</th>
                  </tr>
                </thead>
                <tbody>
                  {TROUBLE.map(([symptom, meaning]) => (
                    <tr key={symptom}>
                      <td>{symptom}</td>
                      <td>{meaning}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p>
              Still stuck? Send us the log folder from the PC — the path is just below —
              and what the app was showing at the time:{' '}
              <a className="link" href={`mailto:${CONTACT_EMAIL}`}>
                {CONTACT_EMAIL}
              </a>
              .
            </p>
          </section>

          <section id="files">
            <h2>Where things are stored</h2>
            <div className="docs-scroll">
              <table className="docs-table">
                <thead>
                  <tr>
                    <th>What</th>
                    <th>Path on the Tally PC</th>
                  </tr>
                </thead>
                <tbody>
                  {PATHS.map(([what, path]) => (
                    <tr key={what}>
                      <td>{what}</td>
                      <td className="num">{path}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </div>
      </div>
    </main>
  );
}
