import { useState } from 'react';
import { api, token } from '../api.js';
import Icon from '../components/Icon.jsx';
import './gate.css';

/* What the desk is for, in the order somebody uses it. Three, because that is
   how many jobs it has -- not a feature list to fill a panel. */
const JOBS = [
  {
    icon: 'M5 12.5l4.5 4.5L19 7.5',
    title: 'Approve new businesses',
    text: 'Welcome new accounts and get them on the right plan.',
  },
  {
    icon: 'M4 20V10M10 20V4M16 20v-7M22 20H2',
    title: 'Understand product engagement',
    text: 'See active people, reports opened, and account activity.',
  },
  {
    icon: 'M9 3v5M15 3v5M6 8h12v5a6 6 0 0 1-12 0zM12 19v3',
    title: 'Keep your customers connected',
    text: 'Find answers with connector health and support logs.',
  },
];

export default function SignIn({ onSignedIn }) {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [shown, setShown] = useState(false);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError('');
    try {
      const session = await api('/auth/login', { method: 'POST', body: { email, password } });
      token.set(session.access_token);
      onSignedIn(session.user);
    } catch (failure) {
      setError(failure.message);
      setPassword('');
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="signin">
      {/* The app's one dark card, at the size of a page. It stays dark on every
          skin: it is the product's face, not a surface of this screen. */}
      <aside className="signin-aside">
        <div className="signin-brand">
          {/* The product's own mark, as in the sidebar -- not a logo of the
              portal's own, which read as a different product. */}
          <img
            src={`${import.meta.env.BASE_URL}favicon.svg`}
            alt=""
            width="40"
            height="40"
          />
          <div className="stack">
            <strong>Bizector</strong>
            <span>Partner Desk</span>
          </div>
        </div>

        <div className="signin-pitch">
          <span className="signin-eyebrow">Your management workspace</span>
          <h1>A clearer view.<br />A better way to manage.</h1>
          {/* The three jobs in one line, for a phone, where the list below
              would push the form off the screen. */}
          <p className="signin-sub">
            Your accounts, your partners, and your platform. Everything you need to keep business moving.
          </p>
          <ul className="signin-jobs">
            {JOBS.map((job) => (
              <li key={job.title}>
                <span className="signin-tile">
                  <svg viewBox="0 0 24 24" aria-hidden="true">
                    <path
                      d={job.icon}
                      fill="none"
                      stroke="currentColor"
                      strokeWidth="2"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                    />
                  </svg>
                </span>
                <div className="stack">
                  <strong>{job.title}</strong>
                  <span>{job.text}</span>
                </div>
              </li>
            ))}
          </ul>
        </div>

        <p className="signin-foot">
          <Icon name="partners" size={14} /> Customer books stay private. Always.
        </p>
      </aside>

      <main className="signin-main">
        <form className="signin-form" onSubmit={submit}>
          <div className="stack signin-heading">
            <span className="signin-access"><Icon name="partners" size={14} /> Bizector Partner Desk</span>
            <h2>Welcome back</h2>
            <p className="muted">Sign in to your workspace to pick up where you left off.</p>
          </div>

          <label className="field">
            <span className="label">Email</span>
            <input
              className="input"
              type="email"
              placeholder="you@company.com"
              autoComplete="username"
              required
              autoFocus
              value={email}
              onChange={(event) => setEmail(event.target.value)}
            />
          </label>

          <label className="field">
            <span className="label">Password</span>
            <span className="signin-secret">
              <input
                className="input"
                type={shown ? 'text' : 'password'}
                placeholder="Enter your password"
                autoComplete="current-password"
                aria-label="Password"
                required
                value={password}
                onChange={(event) => setPassword(event.target.value)}
              />
              <button
                type="button"
                className="btn btn-ghost btn-sm"
                aria-pressed={shown}
                onClick={() => setShown((value) => !value)}
              >
                {shown ? 'Hide' : 'Show'}
              </button>
            </span>
          </label>

          {error ? <p className="error-text" role="alert">{error}</p> : null}

          <button className="btn btn-primary" type="submit" disabled={busy}>
            {busy ? 'Signing in…' : 'Sign in'}
            {busy ? <span className="spinner" /> : <Icon name="arrow" size={16} />}
          </button>

          <p className="hint">
            Need access or a password reset? Contact your Bizector owner to help you get started.
          </p>
        </form>
      </main>
    </div>
  );
}
