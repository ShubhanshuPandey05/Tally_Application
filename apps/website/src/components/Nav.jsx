import { useEffect, useState } from 'react';

import Logo from './Logo.jsx';
import { Link, useRoute } from '../router.jsx';
import './nav.css';

const LINKS = [
  { to: '/#phone', label: 'On the phone' },
  { to: '/#connect', label: 'How it connects' },
  { to: '/#security', label: 'Security' },
  { to: '/docs', label: 'Setup guide' },
];

/** Whether the bar is over carbon or over white right now. */
function useTone(route) {
  const [dark, setDark] = useState(route !== '/docs');

  useEffect(() => {
    let frame = 0;
    const read = () => {
      frame = 0;
      const at = 36;
      setDark(
        [...document.querySelectorAll('.on-carbon')].some((el) => {
          const box = el.getBoundingClientRect();
          return box.top <= at && box.bottom > at;
        }),
      );
    };
    const queue = () => {
      if (!frame) frame = requestAnimationFrame(read);
    };
    read();
    window.addEventListener('scroll', queue, { passive: true });
    window.addEventListener('resize', queue);
    return () => {
      cancelAnimationFrame(frame);
      window.removeEventListener('scroll', queue);
      window.removeEventListener('resize', queue);
    };
  }, [route]);

  return dark;
}

export default function Nav() {
  const route = useRoute();
  const dark = useTone(route);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    if (!open) return undefined;
    const onKey = (event) => event.key === 'Escape' && setOpen(false);
    document.body.style.overflow = 'hidden';
    window.addEventListener('keydown', onKey);
    return () => {
      document.body.style.overflow = '';
      window.removeEventListener('keydown', onKey);
    };
  }, [open]);

  const close = () => setOpen(false);

  return (
    <header className={`nav${dark || open ? ' is-dark' : ''}${open ? ' is-open' : ''}`}>
      <div className="shell nav-bar">
        <Link to="/" onClick={close} className="nav-home" aria-label="Bizector home">
          <Logo height={27} />
        </Link>

        <nav className="nav-links" aria-label="Primary">
          {LINKS.map((link) => (
            <Link key={link.to} to={link.to} aria-current={route === link.to ? 'page' : undefined}>
              {link.label}
            </Link>
          ))}
        </nav>

        <Link className="nav-get" to="/#download">
          Download
        </Link>

        <button
          type="button"
          className="nav-menu"
          onClick={() => setOpen((v) => !v)}
          aria-expanded={open}
          aria-controls="nav-sheet"
        >
          {open ? 'Close' : 'Menu'}
        </button>
      </div>

      <div className="nav-sheet" id="nav-sheet" hidden={!open}>
        <div className="shell">
          {[...LINKS, { to: '/#download', label: 'Download' }].map((link) => (
            <Link key={link.to} to={link.to} onClick={close}>
              {link.label}
            </Link>
          ))}
        </div>
      </div>
    </header>
  );
}
