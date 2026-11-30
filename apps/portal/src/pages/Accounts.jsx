import { useCallback, useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { api, query } from '../api.js';
import Icon from '../components/Icon.jsx';
import {
  Empty,
  Loading,
  Segmented,
  StatusPill,
  useDebounced,
  useLoad,
  useToast,
} from '../components/ui.jsx';
import { fmtAgo, fmtDate, initials } from '../format.js';
import AccountDrawer from './AccountDrawer.jsx';
import './accounts.css';

// "All" first, and the default. It has a value of its own rather than the
// empty string: the filter lives in the URL, an empty value is how a parameter
// is removed from it, and a missing parameter used to mean Pending -- so
// choosing All bounced straight back to the Pending tab.
const TABS = [
  { value: 'all', label: 'All' },
  { value: 'pending', label: 'Pending' },
  { value: 'trial', label: 'Free trial' },
  { value: 'active', label: 'Active' },
  { value: 'suspended', label: 'Suspended' },
  { value: 'rejected', label: 'Rejected' },
];

/**
 * The account list, and the drawer that acts on one.
 *
 * Filter and open-account both live in the URL. That is not tidiness: this
 * screen is used while on the phone to somebody, and "send me the link to that
 * account" has to produce a link that opens that account.
 */
export default function Accounts({ me, onCounts }) {
  const toast = useToast();
  const [params, setParams] = useSearchParams();
  const requested = params.get('status');
  const status = TABS.some((tab) => tab.value === requested) ? requested : 'all';
  const openId = params.get('open') || '';
  // Owners only: a partner's list is already just their own.
  const partnerFilter = me.role === 'owner' ? params.get('partner') || '' : '';
  const [search, setSearch] = useState(params.get('q') || '');
  const searchParam = params.get('q') || '';
  useEffect(() => setSearch(searchParam), [searchParam]);
  const settled = useDebounced(search);

  const accounts = useLoad(
    (signal) =>
      api(
        `/accounts${query({
          status: status === 'all' ? '' : status,
          search: settled,
          partner: partnerFilter,
          limit: 200,
        })}`,
        { signal },
      ),
    [status, settled, partnerFilter],
  );

  // Partners populate the "owned by" dropdown in the drawer. Loaded once here
  // rather than per open: it is the same short list every time, and refetching
  // it makes opening an account feel slower than it is.
  const partners = useLoad((signal) => api('/partners', { signal }), []);

  const [selected, setSelected] = useState(null);

  const setParam = useCallback(
    (name, value) => {
      setParams(
        (current) => {
          const next = new URLSearchParams(current);
          if (value) next.set(name, value);
          else next.delete(name);
          return next;
        },
        { replace: true },
      );
    },
    [setParams],
  );

  // A deep link names an account this list may not contain -- an `?open=` for a
  // suspended account while the Pending tab is showing, say. Fetching it by id
  // rather than searching the loaded rows is what makes such a link work at all.
  useEffect(() => {
    if (!openId) {
      setSelected(null);
      return;
    }
    let live = true;
    api(`/accounts/${openId}`)
      .then((account) => live && setSelected(account))
      .catch((error) => {
        if (!live) return;
        toast(error.message, 'bad');
        setParam('open', '');
      });
    return () => {
      live = false;
    };
  }, [openId, setParam, toast]);

  const afterChange = useCallback(
    (updated) => {
      setSelected(updated);
      accounts.reload();
      onCounts();
    },
    [accounts, onCounts],
  );

  return (
    <>
      <div className="page-head">
        <h1>Accounts</h1>
        <p className="muted">
          Manage your businesses, review signups, and keep every subscription on track.
        </p>
      </div>

      <section className="card accounts-card">
      <div className="accounts-tabs">
        <Segmented
          ariaLabel="Filter by status"
          options={TABS}
          value={status}
          // All is the default, so it is the one that leaves the URL clean.
          onChange={(value) => setParam('status', value === 'all' ? '' : value)}
        />
      </div>
      <div className="accounts-toolbar">
        <div className="accounts-search">
          <Icon name="search" size={17} />
          <input className="input" type="search" aria-label="Search business name"
            placeholder="Search business name…" value={search}
            onChange={(event) => { setSearch(event.target.value); setParam('q', event.target.value); }} />
        </div>
        <span className="grow" />
        {me.role === 'owner' ? (
          <select
            className="select"
            style={{ width: 'auto' }}
            aria-label="Filter by partner"
            value={partnerFilter}
            onChange={(event) => setParam('partner', event.target.value)}
          >
            <option value="">Every partner</option>
            <option value="unassigned">No partner yet</option>
            {(partners.data || []).map((person) => (
              <option key={person.id} value={person.id}>
                {person.full_name || person.email}
              </option>
            ))}
          </select>
        ) : null}
        <button type="button" className="btn icon-button" aria-label="Refresh accounts" title="Refresh accounts" disabled={accounts.loading} onClick={accounts.reload}><Icon name="refresh" /></button>
      </div>

        {accounts.loading && !accounts.data ? (
          <Loading />
        ) : accounts.error ? (
          <Empty title="Could not load accounts">{accounts.error.message}</Empty>
        ) : !accounts.data.length ? (
          <Empty title="Nothing here">
            {status === 'pending'
              ? 'Every signup has been decided.'
              : 'No account matches that filter.'}
          </Empty>
        ) : (
          <div className="table-wrap">
            <table className="data">
              <thead>
                <tr>
                  <th>Business</th>
                  <th>Status</th>
                  <th>Users</th>
                  <th>Companies</th>
                  <th>Tally PCs</th>
                  <th>Term</th>
                  <th>Signed up</th>
                </tr>
              </thead>
              <tbody>
                {accounts.data.map((account) => (
                  <tr
                    key={account.id}
                    className="clickable"
                    onClick={() => setParam('open', account.id)}
                  >
                    <td>
                      <div className="row">
                        <span className="business-avatar">{initials(account.name)}</span>
                        <div className="stack">
                        <button type="button" className="account-name" onClick={(event) => { event.stopPropagation(); setParam('open', account.id); }}>{account.name}</button>
                        <span className="dim" style={{ fontSize: 12 }}>
                          {account.admins[0]
                            ? [account.admins[0].email, account.admins[0].phone]
                                .filter(Boolean)
                                .join(' · ')
                            : 'no admin has signed in yet'}
                        </span>
                        </div>
                      </div>
                    </td>
                    <td><StatusPill account={account} /></td>
                    <td><Meter used={account.users_used} cap={account.max_users} /></td>
                    <td><Meter used={account.companies_used} cap={account.max_companies} /></td>
                    <td>
                      <span className="nowrap">
                        {account.connectors_online > 0 ? (
                          <span className="dot dot-ok" title="A connector is online" />
                        ) : (
                          <span className="dot dot-off" title="No connector online" />
                        )}
                        {account.connectors}
                      </span>
                    </td>
                    <td className="muted nowrap">
                      {account.is_trial
                        ? account.trial_started_at
                          ? `Trial to ${fmtDate(account.expires_at)}`
                          : 'Trial, not started'
                        : account.expires_at
                          ? `${account.plan_name ? `${account.plan_name} · ` : ''}to ${fmtDate(
                              account.expires_at,
                            )}`
                          : 'Open-ended'}
                    </td>
                    <td className="muted nowrap">{fmtAgo(account.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <div className="accounts-footer"><span>{accounts.loading ? 'Updating accounts…' : accounts.error ? 'Accounts unavailable' : `Showing ${accounts.data?.length || 0} accounts${accounts.data?.length === 200 ? ' · Refine your search to find more' : ''}`}</span><span>Select a business to manage its account <Icon name="arrow" size={13} /></span></div>
      </section>

      {selected ? (
        <AccountDrawer
          account={selected}
          me={me}
          partners={partners.data || []}
          onClose={() => setParam('open', '')}
          onChanged={afterChange}
        />
      ) : null}
    </>
  );
}

/**
 * Usage against a ceiling.
 *
 * Both numbers together, always. A request to raise a limit cannot be judged
 * from the limit alone, and "go and look it up" is how limits get raised by
 * reflex.
 */
function Meter({ used, cap }) {
  const full = cap > 0 && used >= cap;
  const share = cap > 0 ? Math.min(100, (used / cap) * 100) : 0;
  return (
    <div className="meter" title={`${used} of ${cap}`}>
      <span className={`meter-text${full ? ' is-full' : ''}`}>
        {used}<span className="dim"> / {cap}</span>
      </span>
      <span className="meter-track">
        <span
          className={`meter-fill${full ? ' is-full' : ''}`}
          style={{ width: `${share}%` }}
        />
      </span>
    </div>
  );
}
