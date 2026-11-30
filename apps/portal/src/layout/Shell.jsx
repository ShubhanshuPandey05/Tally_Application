import { useEffect, useRef, useState } from 'react';
import { Link, NavLink, useLocation, useNavigate } from 'react-router-dom';
import Icon from '../components/Icon.jsx';
import { initials } from '../format.js';
import './shell.css';

const SECTIONS = [
  { label: 'Workspace', items: [
    { to: '/', icon: 'overview', label: 'Overview', end: true },
    { to: '/accounts', icon: 'accounts', label: 'Accounts' },
    { to: '/sales', icon: 'sales', label: 'Sales' },
    { to: '/usage', icon: 'usage', label: 'Usage analytics' },
    { to: '/partners', icon: 'partners', label: 'Partners', owner: true },
  ] },
  { label: 'Support & monitoring', items: [
    { to: '/logs/backend', icon: 'server', label: 'Server logs', owner: true },
    { to: '/logs/connector', icon: 'connector', label: 'Connector logs' },
    { to: '/activity', icon: 'activity', label: 'Activity' },
  ] },
];
const SKINS = ['light', 'dim', 'dark'];
const LABELS = { light: 'Light', dim: 'Dim', dark: 'Dark' };

function readSkin() {
  try {
    const stored = localStorage.getItem('bizector.portal.theme');
    return SKINS.includes(stored) ? stored : 'light';
  } catch { return 'light'; }
}

function ThemeToggle() {
  const [skin, setSkin] = useState(readSkin);
  useEffect(() => {
    document.documentElement.setAttribute('data-theme', skin);
    try { localStorage.setItem('bizector.portal.theme', skin); } catch { /* Tab only. */ }
  }, [skin]);
  const next = SKINS[(SKINS.indexOf(skin) + 1) % SKINS.length];
  return (
    <button type="button" className="btn btn-ghost theme-toggle"
      title={`Switch to ${LABELS[next]} theme`} aria-label={`Theme: ${LABELS[skin]}`}
      onClick={() => setSkin(next)}>
      <Icon name={skin === 'light' ? 'sun' : 'moon'} /><span>{LABELS[skin]} mode</span>
    </button>
  );
}

export default function Shell({ me, pending, onSignOut, children }) {
  const owner = me.role === 'owner';
  const [open, setOpen] = useState(false);
  const [search, setSearch] = useState('');
  const searchRef = useRef(null);
  const sidebarRef = useRef(null);
  const location = useLocation();
  const navigate = useNavigate();
  const current = SECTIONS.flatMap((group) => group.items).find((item) => item.to === location.pathname);
  const title = current?.label || 'Settings';

  useEffect(() => { setOpen(false); }, [location.pathname, location.search]);
  useEffect(() => {
    const desktop = window.matchMedia('(min-width: 881px)');
    const closeOnDesktop = () => { if (desktop.matches) setOpen(false); };
    desktop.addEventListener('change', closeOnDesktop);
    return () => desktop.removeEventListener('change', closeOnDesktop);
  }, []);
  useEffect(() => { document.title = `${title} · Bizector`; }, [title]);
  useEffect(() => {
    function shortcut(event) {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault();
        searchRef.current?.focus();
      }
    }
    window.addEventListener('keydown', shortcut);
    return () => window.removeEventListener('keydown', shortcut);
  }, []);
  useEffect(() => {
    if (!open) return;
    const previous = document.activeElement;
    const overflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    sidebarRef.current?.querySelector('a, button')?.focus();
    function onKey(event) {
      if (event.key === 'Escape') setOpen(false);
      if (event.key !== 'Tab') return;
      const nodes = [...sidebarRef.current.querySelectorAll('a, button')].filter((node) => node.getClientRects().length);
      const first = nodes[0];
      const last = nodes[nodes.length - 1];
      if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last?.focus(); }
      if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first?.focus(); }
    }
    window.addEventListener('keydown', onKey);
    return () => {
      document.body.style.overflow = overflow;
      window.removeEventListener('keydown', onKey);
      previous?.focus();
    };
  }, [open]);

  function findAccount(event) {
    event.preventDefault();
    navigate(`/accounts${search.trim() ? `?q=${encodeURIComponent(search.trim())}` : ''}`);
    setSearch('');
    searchRef.current?.blur();
  }

  return (
    <div className={`shell${open ? ' is-open' : ''}`}>
      <a href="#main-content" className="skip-link">Skip to content</a>
      <aside className="sidebar" ref={sidebarRef} id="main-navigation" aria-label="Main navigation">
        <Link to="/" className="brand" aria-label="Bizector home">
          <img src={`${import.meta.env.BASE_URL}favicon.svg`} alt="" className="brand-mark" width="36" height="36" />
          <strong>Bizector<span>PARTNER DESK</span></strong>
        </Link>
        <div className="workspace-label">
          <span className="workspace-icon"><Icon name="building" size={19} /></span>
          <div className="stack grow"><strong>{owner ? 'Admin workspace' : 'Partner workspace'}</strong><span>{owner ? 'Platform management' : 'Your account portfolio'}</span></div>
          <Icon name="partners" size={16} />
        </div>
        <nav className="nav" aria-label="Workspace">
          {SECTIONS.map((section) => (
            <div className="nav-section" key={section.label}>
              <span className="nav-group">{section.label}</span>
              {section.items.filter((item) => !item.owner || owner).map((item) => (
                <NavLink key={item.to} to={item.to} end={item.end}
                  className={({ isActive }) => `nav-item${isActive ? ' is-active' : ''}`}>
                  <Icon name={item.icon} /><span className="grow">{item.label}</span>
                  {item.to === '/accounts' && pending > 0 ? <span className="nav-badge">{pending}</span> : null}
                </NavLink>
              ))}
            </div>
          ))}
        </nav>
        <div className="side-bottom">
          <NavLink to="/settings" className={({ isActive }) => `nav-item${isActive ? ' is-active' : ''}`}>
            <Icon name="settings" /><span>Settings</span>
          </NavLink>
          <ThemeToggle />
        </div>
        <div className="side-foot">
          <Link to="/settings" className="profile-link">
            <span className="avatar">{initials(me.full_name, me.email)}</span>
            <span className="stack grow"><strong className="truncate">{me.full_name || me.email}</strong><span className="dim">{owner ? 'Platform owner' : 'Partner'}</span></span>
          </Link>
          <button type="button" className="btn btn-ghost icon-button" onClick={onSignOut} aria-label="Sign out" title="Sign out"><Icon name="logout" /></button>
        </div>
      </aside>
      <button type="button" className="drawer-scrim" aria-label="Close menu" onClick={() => setOpen(false)} />
      <div className="main" inert={open ? '' : undefined}>
        <header className="topbar">
          <button type="button" className="btn btn-ghost icon-button menu-button" aria-label="Menu" aria-expanded={open} aria-controls="main-navigation" onClick={() => setOpen(true)}><Icon name="menu" /></button>
          <div className="breadcrumb"><span>Workspace</span><Icon name="chevron" size={13} /><strong>{title}</strong></div>
          <form className="global-search" onSubmit={findAccount} role="search">
            <Icon name="search" size={17} />
            <input ref={searchRef} aria-label="Search accounts" placeholder="Search accounts…" value={search} onChange={(event) => setSearch(event.target.value)} />
            <kbd>Ctrl K</kbd>
          </form>
          {pending > 0 ? <Link to="/accounts?status=pending" className="topbar-alert" title="Review pending accounts"><Icon name="clock" size={16} /><span>{pending} pending</span></Link> : null}
          <Link to="/settings" className="avatar topbar-avatar" aria-label="Your settings">{initials(me.full_name, me.email)}</Link>
        </header>
        <main className="content" id="main-content" tabIndex={-1}>{children}</main>
        <footer className="app-footer"><span>Bizector <span className="footer-dot">·</span> Partner Desk</span><span>Your workspace. A clearer picture.</span></footer>
      </div>
    </div>
  );
}
