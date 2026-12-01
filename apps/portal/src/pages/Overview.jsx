import { useEffect } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../api.js';
import Icon from '../components/Icon.jsx';
import { DailyBars } from '../components/charts.jsx';
import { Empty, Loading, useLoad } from '../components/ui.jsx';
import { fmtAgo, fmtCount, fmtDate } from '../format.js';
import './overview.css';

const USAGE_DAYS = 30;

/* Where every account stands, in the order its life runs. `to` is the list
   that shows them; expired ones are still `active` accounts to the API. */
const STANDING = [
  { key: 'pending', label: 'Waiting for a decision', to: 'pending', color: 'var(--sun)' },
  { key: 'trial', label: 'On free trial', to: 'trial', color: 'var(--chart-muted)' },
  { key: 'active', label: 'On a plan', to: 'active', color: 'var(--chart)' },
  { key: 'expired', label: 'Plan ended', to: 'active', color: 'var(--ink-3)' },
  { key: 'suspended', label: 'Suspended', to: 'suspended', color: 'var(--stop)' },
  { key: 'rejected', label: 'Rejected', to: 'rejected', color: 'var(--surface-3)' },
];

export default function Overview({ me, onCounts }) {
  const stats = useLoad((signal) => api('/stats', { signal }), []);
  const queue = useLoad((signal) => api('/accounts?status=pending&limit=8', { signal }), []);
  const usage = useLoad((signal) => api(`/usage?days=${USAGE_DAYS}`, { signal }), []);
  const data = stats.data;
  const refreshing = stats.loading || queue.loading || usage.loading;

  useEffect(() => {
    if (data) onCounts(data.pending || 0);
  }, [data, onCounts]);

  function refresh() {
    stats.reload();
    queue.reload();
    usage.reload();
  }

  return (
    <>
      <div className="page-head row-between">
        <h1>Overview</h1>
        <div className="page-actions">
          <span className="date-label">{fmtDate(new Date().toISOString())}</span>
          <button
            className="btn icon-button"
            type="button"
            aria-label="Refresh"
            title="Refresh"
            onClick={refresh}
            disabled={refreshing}
          >
            <Icon name="refresh" className={refreshing ? 'is-spinning' : ''} />
          </button>
        </div>
      </div>

      <Waiting queue={queue} total={data?.pending} />

      {stats.loading && !data ? (
        <Loading label="Loading the figures…" />
      ) : stats.error ? (
        <Empty title="Could not load the figures">{stats.error.message}</Empty>
      ) : (
        <div className="figures" aria-busy={stats.loading}>
          <FigureLink to="/accounts?status=active" value={data.active} label="On a plan" />
          <FigureLink to="/accounts?status=trial" value={data.trial} label="On free trial" />
          <FigureLink to="/logs/connector" value={data.connectors_online} label="Tally PCs online" />
          <div className="figure">
            <b>{fmtCount(data.companies)}</b>
            <span>Companies linked</span>
          </div>
          {me.role === 'owner' ? (
            <FigureLink
              to="/accounts?partner=unassigned"
              value={data.unassigned}
              label="Without a partner"
              waiting={data.unassigned > 0}
            />
          ) : null}
        </div>
      )}

      <div className="overview-grid">
        <Engagement usage={usage} />
        <Standing stats={stats} />
      </div>

      <TopAccounts usage={usage} />
    </>
  );
}

/**
 * What somebody has to decide, before anything that is merely information.
 *
 * Drawn as marked lines and not as a notice about them: the next action is on
 * the row itself, so clearing the queue never means going somewhere else first.
 */
function Waiting({ queue, total }) {
  if (queue.loading && !queue.data) return null;
  if (queue.error) {
    return (
      <section className="card">
        <Empty title="Could not load who is waiting">{queue.error.message}</Empty>
      </section>
    );
  }
  const rows = queue.data || [];
  if (!rows.length) {
    return <p className="waiting-none">Nobody is waiting for a decision.</p>;
  }
  const count = total ?? rows.length;
  return (
    <section className="waiting">
      <div className="row-between">
        <h2>
          {fmtCount(count)} {count === 1 ? 'business is' : 'businesses are'} waiting for a decision
        </h2>
        {count > rows.length ? (
          <Link className="text-link" to="/accounts?status=pending">
            See all
          </Link>
        ) : null}
      </div>
      <ul>
        {rows.map((account) => (
          <li key={account.id}>
            <Link to={`/accounts?open=${account.id}`}>
              <b>{account.name}</b>
              <span>{account.admins[0]?.full_name || account.admins[0]?.email || 'No admin yet'}</span>
              <span>{account.partner_name || 'No partner'}</span>
              <span title={fmtDate(account.created_at)}>signed up {fmtAgo(account.created_at)}</span>
              <em>
                Review <Icon name="arrow" size={16} />
              </em>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}

function FigureLink({ to, value, label, waiting = false }) {
  return (
    <Link className="figure" to={to}>
      <b>{waiting ? <mark>{fmtCount(value)}</mark> : fmtCount(value)}</b>
      <span>{label}</span>
    </Link>
  );
}

function Engagement({ usage }) {
  const data = usage.data;
  return (
    <section className="card">
      <div className="card-pad engagement">
        <div className="row-between">
          <h2>People using the app</h2>
          <Link className="text-link" to="/usage">
            Usage analytics
          </Link>
        </div>
        {usage.loading && !data ? (
          <Loading />
        ) : usage.error ? (
          <Empty title="Could not load usage">{usage.error.message}</Empty>
        ) : (
          <>
            <dl className="engagement-figures">
              <div>
                <dd>{fmtCount(data.headline.active_today)}</dd>
                <dt>today</dt>
              </div>
              <div>
                <dd>{fmtCount(data.headline.active_7d)}</dd>
                <dt>in 7 days</dt>
              </div>
              <div>
                <dd>{fmtCount(data.headline.active_30d)}</dd>
                <dt>
                  in 30 days
                  {data.headline.people ? `, of ${fmtCount(data.headline.people)} people` : ''}
                </dt>
              </div>
            </dl>
            {data.series?.length ? (
              <DailyBars
                rows={data.series}
                field="active_users"
                unit="people active"
                height={210}
                detail={[
                  { field: 'active_accounts', label: 'accounts' },
                  { field: 'report_views', label: 'reports opened' },
                  { field: 'entries_created', label: 'entries made' },
                ]}
              />
            ) : (
              <Empty title="No usage recorded yet">
                Each day appears here as people use the app.
              </Empty>
            )}
          </>
        )}
      </div>
    </section>
  );
}

function Standing({ stats }) {
  const data = stats.data;
  const total = data ? STANDING.reduce((sum, row) => sum + (data[row.key] || 0), 0) : 0;
  return (
    <section className="card">
      <div className="card-pad standing">
        <h2>Where accounts stand</h2>
        {stats.loading && !data ? (
          <Loading />
        ) : stats.error ? (
          <Empty title="Could not load accounts">{stats.error.message}</Empty>
        ) : (
          <>
            <div className="standing-bar" aria-hidden="true">
              {STANDING.filter((row) => data[row.key]).map((row) => (
                <i key={row.key} style={{ flexGrow: data[row.key], background: row.color }} />
              ))}
            </div>
            <ul className="standing-list">
              {STANDING.map((row) => (
                <li key={row.key}>
                  <Link to={`/accounts?status=${row.to}`}>
                    <i style={{ background: row.color }} aria-hidden="true" />
                    <span>{row.label}</span>
                    <b>{fmtCount(data[row.key] || 0)}</b>
                  </Link>
                </li>
              ))}
            </ul>
            <p className="standing-total">
              <span>All accounts</span>
              <b>{fmtCount(total)}</b>
            </p>
          </>
        )}
      </div>
    </section>
  );
}

function TopAccounts({ usage }) {
  const data = usage.data;
  if (!data?.top_accounts?.length) return null;
  return (
    <section className="card">
      <div className="card-pad row-between">
        <h2>Most active in 30 days</h2>
        <Link className="text-link" to="/usage">
          All accounts
        </Link>
      </div>
      <div className="table-wrap">
        <table className="data">
          <thead>
            <tr>
              <th>Business</th>
              <th>Days used</th>
              <th className="right">People</th>
              <th className="right">Reports opened</th>
              <th className="right">Entries made</th>
            </tr>
          </thead>
          <tbody>
            {data.top_accounts.slice(0, 6).map((account) => (
              <tr key={account.id}>
                <td>
                  <Link className="table-link" to={`/accounts?open=${account.id}`}>
                    {account.name}
                  </Link>
                </td>
                <td>
                  <span className="days">
                    <span className="days-track">
                      <i style={{ width: `${Math.min(100, (account.active_days / USAGE_DAYS) * 100)}%` }} />
                    </span>
                    {fmtCount(account.active_days)}
                  </span>
                </td>
                <td className="right">
                  {fmtCount(account.active_users)}
                  <span className="dim"> of {fmtCount(account.people)}</span>
                </td>
                <td className="right">{fmtCount(account.report_views)}</td>
                <td className="right">{fmtCount(account.entries_created)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
