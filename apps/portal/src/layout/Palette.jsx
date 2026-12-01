import { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api, query } from '../api.js';
import Icon from '../components/Icon.jsx';
import { StatusPill, useDebounced } from '../components/ui.jsx';

/**
 * Find an account, or a screen, without leaving the keyboard.
 *
 * This desk is used while on the phone to somebody. The account is asked for
 * by name, and getting to it should cost the name and Enter -- not a trip to a
 * list, a filter and a click while the other person waits.
 */
export default function Palette({ pages, onClose }) {
  const navigate = useNavigate();
  const [text, setText] = useState('');
  const [accounts, setAccounts] = useState([]);
  const [at, setAt] = useState(0);
  const listRef = useRef(null);
  const settled = useDebounced(text.trim(), 180);

  useEffect(() => {
    if (!settled) {
      setAccounts([]);
      return undefined;
    }
    const controller = new AbortController();
    api(`/accounts${query({ search: settled, limit: 8 })}`, { signal: controller.signal })
      .then(setAccounts)
      // A failed lookup leaves the screens, which still work.
      .catch(() => {});
    return () => controller.abort();
  }, [settled]);

  const needle = text.trim().toLowerCase();
  const shownPages = pages.filter((page) => page.label.toLowerCase().includes(needle));
  const items = [
    ...accounts.map((account) => ({ key: account.id, to: `/accounts?open=${account.id}`, account })),
    ...shownPages.map((page) => ({ key: page.to, to: page.to, label: page.label })),
  ];
  const current = Math.min(at, Math.max(items.length - 1, 0));

  useEffect(() => setAt(0), [text]);

  useEffect(() => {
    listRef.current
      ?.querySelector('[aria-selected="true"]')
      ?.scrollIntoView({ block: 'nearest' });
  }, [current]);

  useEffect(() => {
    const previous = document.activeElement;
    return () => {
      if (previous?.isConnected) previous.focus();
    };
  }, []);

  function go(item) {
    onClose();
    navigate(item.to);
  }

  function onKey(event) {
    if (event.key === 'Escape') {
      event.preventDefault();
      onClose();
    } else if (event.key === 'ArrowDown') {
      event.preventDefault();
      setAt(Math.min(current + 1, items.length - 1));
    } else if (event.key === 'ArrowUp') {
      event.preventDefault();
      setAt(Math.max(current - 1, 0));
    } else if (event.key === 'Enter' && items[current]) {
      event.preventDefault();
      go(items[current]);
    } else if (event.key === 'Tab') {
      // The list is driven from the box, so there is nowhere to tab to; letting
      // focus walk out under the scrim would leave the dialog open behind it.
      event.preventDefault();
    }
  }

  return (
    <div className="scrim" onMouseDown={(event) => event.target === event.currentTarget && onClose()}>
      <div className="modal palette" role="dialog" aria-modal="true" aria-label="Find an account or a screen">
        <div className="palette-input">
          <Icon name="search" size={20} />
          <input
            autoFocus
            value={text}
            onChange={(event) => setText(event.target.value)}
            onKeyDown={onKey}
            placeholder="Business name, or a screen"
            aria-label="Search accounts"
            role="combobox"
            aria-expanded="true"
            aria-controls="palette-list"
            aria-activedescendant={items[current] ? `palette-${current}` : undefined}
          />
        </div>
        <div className="palette-list" id="palette-list" role="listbox" ref={listRef}>
          {items.length ? null : <p>Nothing by that name.</p>}
          {items.map((item, i) => (
            <button
              key={item.key}
              id={`palette-${i}`}
              type="button"
              role="option"
              tabIndex={-1}
              aria-selected={i === current}
              className="palette-item"
              onMouseMove={() => setAt(i)}
              onClick={() => go(item)}
            >
              {item.account ? (
                <>
                  <b>{item.account.name}</b>
                  <StatusPill account={item.account} />
                </>
              ) : (
                <span>{item.label}</span>
              )}
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
