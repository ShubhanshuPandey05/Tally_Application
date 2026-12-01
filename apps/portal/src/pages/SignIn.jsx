import { useState } from 'react';
import { api, token } from '../api.js';
import Logo from '../components/Logo.jsx';
import { MARK } from '../components/lockup.js';
import './gate.css';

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
      {/* Carbon on every skin: it is the product's face, not a surface of this
          screen. The B is the brand's own drawing, cut by the edge of the page. */}
      <aside className="signin-aside">
        <svg className="signin-mark" viewBox="158 103.52 196 296.96" aria-hidden="true">
          <path fill="#2d5bff" d={MARK.blue} />
          <path fill="#fec131" d={MARK.sun} />
          <path fill="#ffe3a0" d={MARK.butter} />
        </svg>
        <div className="signin-brand">
          <Logo height={28} />
          <span>Partner Desk</span>
        </div>
        <p className="signin-note">
          Accounts, renewals and support. What is in a customer’s books is never shown here.
        </p>
      </aside>

      <main className="signin-main">
        <form className="signin-form" onSubmit={submit}>
          <h1>Sign in</h1>

          <label className="field">
            <span className="label">Email</span>
            <input
              className="input"
              type="email"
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

          {error ? (
            <p className="error-text" role="alert">
              {error}
            </p>
          ) : null}

          <button className="btn btn-primary" type="submit" disabled={busy}>
            {busy ? <span className="spinner" /> : null}
            {busy ? 'Signing in…' : 'Sign in'}
          </button>

          <p className="hint">
            There is no sign-up here. An owner creates each account, and can issue a new password.
          </p>
        </form>
      </main>
    </div>
  );
}
