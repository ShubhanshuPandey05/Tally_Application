import { useEffect, useRef, useState } from 'react';
import { Link, NavLink, useLocation } from 'react-router-dom';
import Icon from '../components/Icon.jsx';
import Logo from '../components/Logo.jsx';
import Palette from './Palette.jsx';
import './shell.css';

const SECTIONS = [
  [
    { to: '/', label: 'Overview', end: true },
    { to: '/accounts', label: 'Accounts' },
    { to: '/sales', label: 'Sales' },
    { to: '/usage', label: 'Usage analytics' },
    { to: '/notifications', label: 'Notifications', owner: true },
    { to: '/partners', label: 'Partners', owner: true },
  ],
  [
    { to: '/logs/connector', label: 'Connector logs' },
    { to: '/logs/backend', label: 'Server logs', owner: true },
    { to: '/activity', label: 'Activity' },
  ],
];
const SKINS = ['light', 'dim', 'dark'];
const LABELS = { light: 'Light', dim: 'Dim', dark: 'Dark' };

function readSkin() {
  try {
    const stored = localStorage.getItem('bizector.portal.theme');
    return SKINS.includes(stored) ? stored : 'light';
  } catch {
    return 'light';
  }
}

function Skins() {
  const [skin, setSkin] = useState(readSkin);
  useEffect(() => {
    document.documentElement.setAttribute('data-theme', skin);
    try {
      localStorage.setItem('bizector.portal.theme', skin);
    } catch {
      /* Private window: the choice lasts as long as the tab. */
    }
  }, [skin]);
  return (
    <div className="skins" role="group" aria-label="Theme">
      {SKINS.map((name) => (
        <button key={name} type="button" aria-pressed={name === skin} onClick={() => setSkin(name)}>
          {LABELS[name]}
        </button>
      ))}
    </div>
  );
}

export default function Shell({ me, pending, onSignOut, children }) {
  const owner = me.role === 'owner';
  const [open, setOpen] = useState(false);
  const [finding, setFinding] = useState(false);
  const sidebarRef = useRef(null);
  const location = useLocation();
  const pages = SECTIONS.flat().filter((item) => !item.owner || owner);
  const title = pages.find((item) => item.to === location.pathname)?.label || 'Settings';

  useEffect(() => {
    setOpen(false);
  }, [location.pathname, location.search]);

  useEffect(() => {
    const desktop = window.matchMedia('(min-width: 881px)');
    const closeOnDesktop = () => {
      if (desktop.matches) setOpen(false);
    };
    desktop.addEventListener('change', closeOnDesktop);
    return () => desktop.removeEventListener('change', closeOnDesktop);
  }, []);

  useEffect(() => {
    document.title = `${title} · Bizector`;
  }, [title]);

  useEffect(() => {
    function shortcut(event) {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault();
        // Not over a dialog: an account half-edited underneath would lose its
        // place in the tab order and, on navigation, its unsaved changes.
        if (!document.querySelector('.modal')) setFinding(true);
      }
    }
    window.addEventListener('keydown', shortcut);
    return () => window.removeEventListener('keydown', shortcut);
  }, []);

  useEffect(() => {
    if (!open) return undefined;
    const previous = document.activeElement;
    const overflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    sidebarRef.current?.querySelector('a, button')?.focus();
    function onKey(event) {
      if (event.key === 'Escape') setOpen(false);
      if (event.key !== 'Tab') return;
      const nodes = [...sidebarRef.current.querySelectorAll('a, button')].filter(
        (node) => node.getClientRects().length,
      );
      const first = nodes[0];
      const last = nodes[nodes.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last?.focus();
      }
      if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first?.focus();
      }
    }
    window.addEventListener('keydown', onKey);
    return () => {
      document.body.style.overflow = overflow;
      window.removeEventListener('keydown', onKey);
      previous?.focus();
    };
  }, [open]);

  const find = () => {
    setOpen(false);
    setFinding(true);
  };

  return (
    <div className={`shell${open ? ' is-open' : ''}`}>
      <a href="#main-content" className="skip-link">
        Skip to content
      </a>

      <aside className="sidebar" ref={sidebarRef} id="main-navigation" aria-label="Main navigation">
        <Link to="/" className="brand" aria-label="Bizector Partner Desk, overview">
          <Logo height={25} />
          <span>Partner Desk</span>
        </Link>

        <button type="button" className="find" onClick={find}>
          <Icon name="search" size={17} />
          Find an account
          <kbd>Ctrl K</kbd>
        </button>

        <nav className="nav" aria-label="Desk">
          {SECTIONS.map((items) => (
            <div className="nav-section" key={items[0].to}>
              {items
                .filter((item) => !item.owner || owner)
                .map((item) => (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    end={item.end}
                    className={({ isActive }) => `nav-item${isActive ? ' is-active' : ''}`}
                  >
                    <span className="grow">{item.label}</span>
                    {item.to === '/accounts' && pending > 0 ? (
                      <span className="nav-badge" title={`${pending} waiting for a decision`}>
                        {pending}
                      </span>
                    ) : null}
                  </NavLink>
                ))}
            </div>
          ))}
        </nav>

        <div className="side-bottom">
          <NavLink
            to="/settings"
            className={({ isActive }) => `nav-item${isActive ? ' is-active' : ''}`}
          >
            Settings
          </NavLink>
          <Skins />
        </div>

        <div className="side-foot">
          <Link to="/settings" className="profile-link">
            <strong>{me.full_name || me.email}</strong>
            <span>{owner ? 'Owner' : 'Partner'}</span>
          </Link>
          <button type="button" className="side-out" onClick={onSignOut}>
            Sign out
          </button>
        </div>
      </aside>

      <button
        type="button"
        className="drawer-scrim"
        aria-label="Close menu"
        onClick={() => setOpen(false)}
      />

      <div className="main" inert={open ? '' : undefined}>
        <header className="topbar">
          <Link to="/" className="brand" aria-label="Bizector Partner Desk, overview">
            <Logo height={23} />
          </Link>
          <button type="button" className="topbar-btn" aria-label="Find an account" onClick={find}>
            <Icon name="search" size={20} />
          </button>
          <button
            type="button"
            className="topbar-btn"
            aria-expanded={open}
            aria-controls="main-navigation"
            onClick={() => setOpen(true)}
          >
            Menu
            {pending > 0 ? <span className="nav-badge">{pending}</span> : null}
          </button>
        </header>
        <main className="content" id="main-content" tabIndex={-1}>
          {children}
        </main>
      </div>

      {finding ? <Palette pages={pages} onClose={() => setFinding(false)} /> : null}
    </div>
  );
}
