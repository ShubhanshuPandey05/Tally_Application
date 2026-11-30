import { useEffect } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../api.js';
import Icon from '../components/Icon.jsx';
import { DailyBars } from '../components/charts.jsx';
import { Empty, Loading, StatusPill, useLoad } from '../components/ui.jsx';
import { fmtAgo, fmtCount, fmtDate, initials } from '../format.js';
import './overview.css';

const USAGE_DAYS = 30;
const BUCKETS = [
  { key: 'active', label: 'Active', color: 'var(--accent)' },
  { key: 'trial', label: 'Free trial', color: 'var(--chart-muted)' },
  { key: 'pending', label: 'Pending', color: 'var(--wait)' },
  { key: 'expired', label: 'Expired', color: 'var(--ink-3)' },
  { key: 'suspended', label: 'Suspended', color: 'var(--stop)' },
  { key: 'rejected', label: 'Rejected', color: 'var(--surface-3)' },
];

export default function Overview({ me, onCounts }) {
  const stats = useLoad((signal) => api('/stats', { signal }), []);
  const queue = useLoad((signal) => api('/accounts?status=pending&limit=8', { signal }), []);
  const usage = useLoad((signal) => api(`/usage?days=${USAGE_DAYS}`, { signal }), []);
  const data = stats.data;
  const refreshing = stats.loading || queue.loading || usage.loading;
  useEffect(() => { if (data) onCounts(data.pending || 0); }, [data, onCounts]);

  function refresh() { stats.reload(); queue.reload(); usage.reload(); }

  return (
    <>
      <div className="page-head row-between">
        <div className="stack">
          <h1>Overview</h1>
          <p>Welcome back{me.full_name ? `, ${me.full_name.trim().split(' ')[0]}` : ''}. Here’s how {me.role === 'owner' ? 'your platform' : 'your accounts'} look today.</p>
        </div>
        <div className="page-actions">
          <span className="date-label"><Icon name="calendar" size={15} />{fmtDate(new Date().toISOString())}</span>
          <button className="btn icon-button" type="button" aria-label="Refresh dashboard" title="Refresh dashboard" onClick={refresh} disabled={refreshing}><Icon name="refresh" className={refreshing ? 'is-spinning' : ''} /></button>
          <Link className="btn btn-primary" to="/accounts">Manage accounts <Icon name="arrow" size={15} /></Link>
        </div>
      </div>

      {stats.loading && !data ? <div className="card"><Loading label="Loading your overview…" /></div>
        : stats.error ? <div className="card"><Empty title="Could not load the overview">{stats.error.message}</Empty></div>
        : <div className="stat-grid overview-stats" aria-busy={stats.loading}>
          <Stat icon="accounts" value={data.active} label="Active accounts" note="On a paid subscription" to="/accounts?status=active" />
          <Stat icon="clock" tone={data.pending ? 'wait' : 'plain'} value={data.pending} label="Awaiting approval" note={data.pending ? 'Ready for your review' : 'You’re all caught up'} to="/accounts?status=pending" />
          <Stat icon="calendar" value={data.trial} label="On free trial" note="Build your next customer relationship" to="/accounts?status=trial" />
          <Stat icon="connector" value={data.connectors_online} label="Connectors online" note="Connected at last refresh" to="/logs/connector" />
        </div>}

      <div className="overview-grid">
        <UsageGlance usage={usage} />
        <AccountHealth stats={stats} owner={me.role === 'owner'} />

        <section className="card approval-card">
          <div className="card-pad row-between">
            <div className="stack">
              <h2>Approval queue {data?.pending > 0 ? <span className="count-badge">{fmtCount(data.pending)}</span> : null}</h2>
              <span className="section-sub">New businesses ready to get started.</span>
            </div>
            <Link className="text-link" to="/accounts?status=pending">View all <Icon name="arrow" size={14} /></Link>
          </div>
          {queue.loading && !queue.data ? <Loading /> : queue.error ? <Empty title="Could not load the queue">{queue.error.message}</Empty>
            : !queue.data?.length ? <div className="queue-clear"><span className="empty-icon"><Icon name="check" size={24} /></span><h3>You’re all caught up</h3><p>New signups will appear here when they’re ready for review.</p><Link className="btn btn-sm" to="/accounts">Browse accounts <Icon name="arrow" size={14} /></Link></div>
            : <div className="table-wrap">
              <table className="data queue-table">
                <thead><tr><th>Business</th><th>Signed up</th><th>Status</th><th><span className="sr-only">Action</span></th></tr></thead>
                <tbody>{queue.data.map((account) => (
                  <tr key={account.id}>
                    <td><div className="row"><span className="business-avatar">{initials(account.name)}</span><div className="stack"><Link className="table-link" to={`/accounts?open=${account.id}`}>{account.name}</Link><span className="dim table-secondary">{account.admins[0]?.full_name || account.admins[0]?.email || 'No admin yet'}</span></div></div></td>
                    <td className="muted nowrap" title={fmtDate(account.created_at)}>{fmtAgo(account.created_at)}</td>
                    <td><StatusPill account={account} /></td>
                    <td className="right"><Link className="btn btn-sm" aria-label={`Review ${account.name}`} to={`/accounts?open=${account.id}`}>Review <Icon name="arrow" size={13} /></Link></td>
                  </tr>
                ))}</tbody>
              </table>
            </div>}
          <div className="card-foot"><Icon name="partners" size={14} /><span>Review each account to set its plan and access limits.</span></div>
        </section>

        <TopAccounts usage={usage} />
      </div>
    </>
  );
}

function UsageGlance({ usage }) {
  const data = usage.data;
  return (
    <section className="card usage-glance">
      <div className="card-pad row-between">
        <div className="stack"><h2>Product engagement</h2><span className="section-sub">A closer look at who’s using Bizector.</span></div>
        <span className="period-chip"><Icon name="calendar" size={13} />Last 30 days</span>
      </div>
      {usage.loading && !data ? <Loading /> : usage.error ? <Empty title="Could not load usage">{usage.error.message}</Empty> : <>
        <div className="glance-figures">
          <Figure value={data.headline.active_today} label="Active today" />
          <Figure value={data.headline.active_7d} label="Active in 7 days" />
          <Figure value={data.headline.active_30d} label="Active in 30 days" note={data.headline.people ? `of ${fmtCount(data.headline.people)} people` : null} />
        </div>
        <div className="engagement-chart">
          <div className="chart-caption"><span><i />Daily active people</span><Link className="text-link" to="/usage">View analytics <Icon name="arrow" size={13} /></Link></div>
          {data.series?.length ? <DailyBars rows={data.series} field="active_users" unit="people active" height={175} detail={[{ field: 'active_accounts', label: 'accounts' }, { field: 'report_views', label: 'reports opened' }, { field: 'entries_created', label: 'entries made' }]} /> : <Empty title="No usage recorded yet">Daily activity will appear here as people use the app.</Empty>}
          {data.headline.tracking_since ? <p className="tracking-note">Tracking since {fmtDate(data.headline.tracking_since)}.</p> : null}
        </div>
        <div className="engagement-footer">
          <span><strong>{fmtCount(data.headline.report_views)}</strong> reports opened</span>
          <span><strong>{fmtCount(data.headline.entries_created)}</strong> entries made</span>
          <span><strong>{fmtCount(data.headline.logins)}</strong> sign-ins</span>
        </div>
      </>}
    </section>
  );
}

function AccountHealth({ stats, owner }) {
  const data = stats.data;
  const total = data ? BUCKETS.reduce((sum, bucket) => sum + (data[bucket.key] || 0), 0) : 0;
  let cursor = 0;
  const stops = data ? BUCKETS.map((bucket) => {
    const from = cursor;
    cursor += total ? (data[bucket.key] || 0) / total * 100 : 0;
    return `${bucket.color} ${from}% ${cursor}%`;
  }).join(', ') : '';
  return (
    <section className="card health-card">
      <div className="card-pad row-between"><div className="stack"><h2>Account health</h2><span className="section-sub">Your portfolio at a glance.</span></div><Icon name="accounts" size={18} className="dim" /></div>
      {stats.loading && !data ? <Loading /> : stats.error ? <Empty title="Account health unavailable">{stats.error.message}</Empty> : <>
        <div className="health-summary">
          <div className="health-ring" style={{ background: total ? `conic-gradient(${stops})` : 'var(--surface-3)' }} role="img" aria-label={`${total} accounts; breakdown below`}><div><strong>{fmtCount(total)}</strong><span>Total accounts</span></div></div>
        </div>
        <div className="health-legend">{BUCKETS.map((bucket) => <Link key={bucket.key} to={`/accounts?status=${bucket.key === 'expired' ? 'active' : bucket.key}`} title={bucket.key === 'expired' ? 'View active and expired subscriptions' : `View ${bucket.label.toLowerCase()} accounts`}><span><i style={{ background: bucket.color }} />{bucket.label}</span><strong>{fmtCount(data[bucket.key])}</strong></Link>)}</div>
        <div className="health-footer"><span><Icon name="building" size={15} />Companies linked</span><strong>{fmtCount(data.companies)}</strong></div>
        {owner ? <Link className={`health-footer health-action${data.unassigned ? ' needs-attention' : ''}`} to="/accounts?partner=unassigned"><span><Icon name="partners" size={15} />Unassigned accounts</span><strong>{fmtCount(data.unassigned)} <Icon name="chevron" size={12} /></strong></Link> : null}
      </>}
    </section>
  );
}

function TopAccounts({ usage }) {
  const data = usage.data;
  return (
    <section className="card top-accounts">
      <div className="card-pad row-between"><div className="stack"><h2>Most active accounts</h2><span className="section-sub">Engagement over the last 30 days.</span></div><Icon name="usage" size={18} className="dim" /></div>
      {usage.loading && !data ? <Loading /> : usage.error ? <Empty title="Usage unavailable">{usage.error.message}</Empty> : !data.top_accounts.length ? <Empty title="A little quiet here">Your most engaged accounts will appear as activity is recorded.</Empty> : <ol className="active-list">
        {data.top_accounts.slice(0, 5).map((account, index) => <li key={account.id}>
          <span className="rank">{String(index + 1).padStart(2, '0')}</span>
          <div className="stack grow"><Link className="table-link" to={`/accounts?open=${account.id}`}>{account.name}</Link><div className="activity-track"><span style={{ width: `${Math.min(100, account.active_days / USAGE_DAYS * 100)}%` }} /></div></div>
          <span className="active-days"><strong>{fmtCount(account.active_days)}</strong><span> / 30 days</span></span>
        </li>)}
      </ol>}
      <Link to="/usage" className="card-foot text-link">Explore all account activity <Icon name="arrow" size={14} /></Link>
    </section>
  );
}

function Figure({ value, label, note }) {
  return <div className="glance-figure"><span className="stat-label">{label}</span><span className="glance-value">{fmtCount(value)}</span>{note ? <span className="stat-note">{note}</span> : null}</div>;
}

function Stat({ value, label, note, icon, tone = 'plain', to }) {
  return <Link className={`stat card stat-${tone}`} to={to}>
    <div className="stat-top"><span className="stat-label">{label}</span><span className="stat-icon"><Icon name={icon} size={18} /></span></div>
    <span className="stat-value">{fmtCount(value)}</span>
    <div className="stat-bottom"><span className="stat-note">{note}</span><Icon name="arrow" size={14} /></div>
  </Link>;
}
