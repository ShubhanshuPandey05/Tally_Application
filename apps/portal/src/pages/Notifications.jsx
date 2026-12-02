import { useEffect, useMemo, useRef, useState } from 'react';
import { api } from '../api.js';
import Icon from '../components/Icon.jsx';
import { MARK } from '../components/lockup.js';
import {
  Empty,
  Field,
  Loading,
  Modal,
  Pill,
  Segmented,
  StatusPill,
  useDebounced,
  useLoad,
  useToast,
} from '../components/ui.jsx';
import { fmtAgo, fmtCount, fmtDateTime } from '../format.js';
import './accounts.css';
import './notifications.css';

/*
 * Notifications to people's phones, written here and sent by the server.
 *
 * Owner-only. A send reaches every phone in its audience and cannot be taken
 * back, so the page always says who it will reach, in people and in phones,
 * before anything is sent, and asks once more with the exact words.
 *
 * The limits match the server's (services/announcements.py): roughly what a
 * phone shows before cutting the line. The server checks them again.
 */
const TITLE_LIMIT = 65;
const BODY_LIMIT = 240;
const NAME_LIMIT = 60;
const PLACEHOLDER = /\{([^{}]*)\}/g;
const KNOWN = new Set(['name', 'business']);

const SEGMENT_LABEL = {
  everyone: 'Everyone',
  trial: 'On free trial',
  ending: 'Plan ending soon',
};

const BLANK = {
  audience: 'everyone',
  account: null,
  person: null,
  adminsOnly: false,
  title: '',
  body: '',
  template: null,
};

/** Who the draft is for, as the API takes it, or null while it is incomplete. */
function targetOf(draft) {
  if (draft.audience === 'account') {
    if (!draft.account) return null;
    return { audience: 'account', target_id: draft.account.id, admins_only: draft.adminsOnly };
  }
  if (draft.audience === 'person') {
    if (!draft.person) return null;
    return { audience: 'person', target_id: draft.person.id, admins_only: false };
  }
  return { audience: draft.audience, target_id: null, admins_only: draft.adminsOnly };
}

/** What is wrong with a title or message, in the server's words, or ''. */
function problemWith(text, limit, what) {
  if (text.length > limit) return `Keep the ${what} to ${limit} characters. Phones cut off the rest.`;
  for (const match of text.matchAll(PLACEHOLDER)) {
    if (!KNOWN.has(match[1])) return `${match[0]} cannot be filled in. Use {name} or {business}.`;
  }
  const leftover = text.replace(PLACEHOLDER, '');
  if (leftover.includes('{') || leftover.includes('}')) {
    return 'A { or } is not closed. A placeholder looks like {name}.';
  }
  return '';
}

function firstName(fullName) {
  return (fullName || '').trim().split(/\s+/)[0] || 'there';
}

function fill(text, name, business) {
  return text.replace(/\{(name|business)\}/g, (_, key) => (key === 'name' ? name : business));
}

export default function Notifications() {
  const toast = useToast();
  const centre = useLoad((signal) => api('/notifications', { signal }), []);
  const [draft, setDraft] = useState(BLANK);
  const [sends, setSends] = useState(null);
  const [editing, setEditing] = useState(null);
  const [removing, setRemoving] = useState(null);
  const [replacing, setReplacing] = useState(null);
  const [confirming, setConfirming] = useState(false);
  const composer = useRef(null);
  const titleField = useRef(null);

  const data = centre.data;

  useEffect(() => {
    if (data) setSends(data.sends);
  }, [data]);

  // While a send is going out, its row moves. Nothing polls otherwise.
  const live = sends?.some((send) => send.status === 'sending');
  useEffect(() => {
    if (!live) return undefined;
    const timer = setInterval(() => {
      api('/notifications/sends')
        .then(setSends)
        .catch(() => {});
    }, 2000);
    return () => clearInterval(timer);
  }, [live]);

  function update(patch) {
    setDraft((current) => ({ ...current, ...patch }));
  }

  function applyTemplate(template) {
    setDraft((current) => ({
      ...current,
      title: template.title,
      body: template.body,
      template,
      // Choosing "Plan renewal" chooses the accounts it is for. One that
      // names nobody in particular leaves the audience as it was.
      ...(template.audience
        ? { audience: template.audience, account: null, person: null, adminsOnly: template.admins_only }
        : {}),
    }));
    composer.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
    titleField.current?.focus({ preventScroll: true });
  }

  function chooseTemplate(template) {
    const written = draft.title.trim() || draft.body.trim();
    const same = draft.title === template.title && draft.body === template.body;
    if (written && !same) setReplacing(template);
    else applyTemplate(template);
  }

  if (centre.loading && !data) {
    return (
      <>
        <Head />
        <div className="card"><Loading /></div>
      </>
    );
  }
  if (centre.error) {
    return (
      <>
        <Head />
        <div className="card">
          <Empty title="Could not load notifications">{centre.error.message}</Empty>
        </div>
      </>
    );
  }

  return (
    <>
      <Head />

      {data.enabled ? null : (
        <p className="notify-off">
          <strong>Sending is off.</strong> The server has no Firebase key yet. Add{' '}
          <span className="mono">BIZECTOR_FCM_SERVICE_ACCOUNT</span> to prod.env and restart it.
          Templates can be written in the meantime.
        </p>
      )}

      <Composer
        anchor={composer}
        titleRef={titleField}
        draft={draft}
        update={update}
        templates={data.templates}
        enabled={data.enabled}
        endingDays={data.ending_within_days}
        onTemplate={chooseTemplate}
        onSave={() =>
          setEditing({
            name: '',
            title: draft.title,
            body: draft.body,
            audience: SEGMENT_LABEL[draft.audience] ? draft.audience : null,
            admins_only: draft.audience === 'person' ? false : draft.adminsOnly,
          })
        }
        onSend={() => setConfirming(true)}
      />

      <Templates
        templates={data.templates}
        endingDays={data.ending_within_days}
        onUse={chooseTemplate}
        onNew={() => setEditing({ name: '', title: '', body: '', audience: null, admins_only: false })}
        onEdit={setEditing}
      />

      <History sends={sends || []} />

      {confirming ? (
        <ConfirmSend
          draft={draft}
          onClose={() => setConfirming(false)}
          onSent={(sent) => {
            setConfirming(false);
            setSends((current) => [sent, ...(current || []).filter((row) => row.id !== sent.id)]);
            // A clean slate rather than the last audience kept: the next
            // notification is rarely for the same people, and a leftover
            // "admins only" is the kind of setting nobody looks at twice.
            setDraft(BLANK);
            toast(`Sending to ${fmtCount(sent.people)} ${sent.people === 1 ? 'person' : 'people'}.`);
          }}
        />
      ) : null}

      {editing ? (
        <TemplateForm
          template={editing}
          endingDays={data.ending_within_days}
          onRemove={() => {
            setRemoving(editing);
            setEditing(null);
          }}
          onClose={() => setEditing(null)}
          onSaved={() => {
            setEditing(null);
            centre.reload();
            toast('Template saved.');
          }}
        />
      ) : null}

      {removing ? (
        <RemoveTemplate
          template={removing}
          onClose={() => setRemoving(null)}
          onRemoved={() => {
            setRemoving(null);
            centre.reload();
            toast('Template deleted.');
          }}
        />
      ) : null}

      {replacing ? (
        <Modal
          title="Replace what you have written?"
          subtitle={`With the “${replacing.name}” template.`}
          onClose={() => setReplacing(null)}
          footer={
            <>
              <button className="btn" type="button" onClick={() => setReplacing(null)}>
                Keep mine
              </button>
              <button
                className="btn btn-primary"
                type="button"
                onClick={() => {
                  applyTemplate(replacing);
                  setReplacing(null);
                }}
              >
                Replace
              </button>
            </>
          }
        >
          <p style={{ margin: 0 }}>The title and message you have typed will be lost.</p>
        </Modal>
      ) : null}
    </>
  );
}

function Head() {
  return (
    <div className="page-head">
      <h1>Notifications</h1>
      <p>
        Messages to people’s phones. They show on the lock screen, so keep them short and never
        put a figure from anybody’s books in one.
      </p>
    </div>
  );
}

/* ---- Writing one ----------------------------------------------------- */

function Composer({
  anchor,
  titleRef,
  draft,
  update,
  templates,
  enabled,
  endingDays,
  onTemplate,
  onSave,
  onSend,
}) {
  const bodyRef = useRef(null);
  const lastField = useRef('body');
  const target = targetOf(draft);
  const targetKey = useDebounced(target ? JSON.stringify(target) : '', 250);
  const reach = useLoad(
    (signal) =>
      targetKey
        ? api('/notifications/reach', { method: 'POST', body: JSON.parse(targetKey), signal })
        : Promise.resolve(null),
    [targetKey],
  );

  const titleProblem = problemWith(draft.title, TITLE_LIMIT, 'title');
  const bodyProblem = problemWith(draft.body, BODY_LIMIT, 'message');
  const counted = targetKey === (target ? JSON.stringify(target) : '') ? reach.data : null;
  const ready =
    enabled &&
    target &&
    draft.title.trim() &&
    draft.body.trim() &&
    !titleProblem &&
    !bodyProblem &&
    counted &&
    counted.devices > 0;

  const segments = [
    { value: 'everyone', label: 'Everyone' },
    { value: 'trial', label: 'On free trial' },
    { value: 'ending', label: 'Plan ending soon' },
    { value: 'account', label: 'One account' },
    { value: 'person', label: 'One person' },
  ];

  function insert(token) {
    const field = lastField.current === 'title' ? titleRef.current : bodyRef.current;
    const key = lastField.current === 'title' ? 'title' : 'body';
    const value = draft[key];
    const start = field?.selectionStart ?? value.length;
    const end = field?.selectionEnd ?? value.length;
    update({ [key]: value.slice(0, start) + token + value.slice(end) });
    requestAnimationFrame(() => {
      field?.focus();
      field?.setSelectionRange(start + token.length, start + token.length);
    });
  }

  const sample = {
    name: draft.person ? firstName(draft.person.full_name) : 'Ravi',
    business: draft.account ? draft.account.name : 'Sharma Electricals',
  };
  const sampled = !draft.person || !draft.account;

  return (
    <section className="card notify-card" ref={anchor} aria-labelledby="compose-title">
      <div className="card-pad">
        <h2 id="compose-title">Write one</h2>
      </div>

      <div className="notify-compose">
        <div className="notify-form">
          <Field label="Start from a template">
            <select
              className="select"
              value={draft.template?.id || ''}
              onChange={(event) => {
                const chosen = templates.find((template) => template.id === event.target.value);
                if (chosen) onTemplate(chosen);
                else update({ template: null });
              }}
            >
              <option value="">None, write it here</option>
              {templates.map((template) => (
                <option key={template.id} value={template.id}>
                  {template.name}
                </option>
              ))}
            </select>
          </Field>

          <div className="field">
            <span className="label">Send to</span>
            <Segmented
              ariaLabel="Send to"
              options={segments}
              value={draft.audience}
              onChange={(audience) => update({ audience, person: null })}
            />
            {draft.audience === 'ending' ? (
              <span className="hint">Paid plans ending within {endingDays} days.</span>
            ) : draft.audience === 'trial' ? (
              <span className="hint">Free trials that have not run out.</span>
            ) : null}
          </div>

          {draft.audience === 'account' || draft.audience === 'person' ? (
            <AccountPicker value={draft.account} onChange={(account) => update({ account, person: null })} />
          ) : null}

          {draft.audience === 'person' && draft.account ? (
            <PersonPicker
              account={draft.account}
              value={draft.person}
              onChange={(person) => update({ person })}
            />
          ) : null}

          {draft.audience !== 'person' ? (
            <label className="notify-check">
              <input
                type="checkbox"
                checked={draft.adminsOnly}
                onChange={(event) => update({ adminsOnly: event.target.checked })}
              />
              <span>
                Only admins
                <span className="hint"> The people who manage each account, not their staff.</span>
              </span>
            </label>
          ) : null}

          <label className="field">
            <span className="row-between">
              <span className="label">Title</span>
              <Count value={draft.title} limit={TITLE_LIMIT} />
            </span>
            <input
              ref={titleRef}
              className="input"
              value={draft.title}
              maxLength={TITLE_LIMIT + 20}
              onFocus={() => {
                lastField.current = 'title';
              }}
              onChange={(event) => update({ title: event.target.value })}
            />
            {titleProblem ? <span className="notify-problem">{titleProblem}</span> : null}
          </label>

          <label className="field">
            <span className="row-between">
              <span className="label">Message</span>
              <Count value={draft.body} limit={BODY_LIMIT} />
            </span>
            <textarea
              ref={bodyRef}
              className="textarea"
              rows={3}
              value={draft.body}
              maxLength={BODY_LIMIT + 40}
              onFocus={() => {
                lastField.current = 'body';
              }}
              onChange={(event) => update({ body: event.target.value })}
            />
            {bodyProblem ? <span className="notify-problem">{bodyProblem}</span> : null}
          </label>

          <div className="notify-fills">
            <span className="hint">Fill in for each person:</span>
            <button type="button" className="btn btn-sm" onClick={() => insert('{name}')}>
              {'{name}'}
            </button>
            <button type="button" className="btn btn-sm" onClick={() => insert('{business}')}>
              {'{business}'}
            </button>
            <span className="hint">First name (or “there”), and business name.</span>
          </div>
        </div>

        <aside className="notify-side" aria-label="Preview and send">
          <span className="label">Preview</span>
          <Preview
            title={fill(draft.title, sample.name, sample.business)}
            body={fill(draft.body, sample.name, sample.business)}
          />
          {sampled && /\{(name|business)\}/.test(draft.title + draft.body) ? (
            <p className="hint notify-sample">
              Shown for {sample.name} at {sample.business}. Each person reads their own.
            </p>
          ) : null}

          <ReachLine target={target} reach={reach} counted={counted} audience={draft.audience} />

          <div className="notify-actions">
            <button
              type="button"
              className="btn"
              disabled={!draft.title.trim() || !draft.body.trim() || !!titleProblem || !!bodyProblem}
              onClick={onSave}
            >
              Save as template
            </button>
            <button type="button" className="btn btn-primary" disabled={!ready} onClick={onSend}>
              Review and send
            </button>
          </div>
        </aside>
      </div>
    </section>
  );
}

function Count({ value, limit }) {
  const over = value.length > limit;
  return (
    <span className={`notify-count${over ? ' is-over' : ''}`} aria-live="polite">
      {value.length}/{limit}
    </span>
  );
}

/** Roughly what Android draws: the B, the app's name, the title, the message. */
function Preview({ title, body }) {
  return (
    <div className="notify-preview" aria-label="How it shows on a phone">
      <div className="notify-preview-head">
        <svg viewBox="150 95 212 314" width="14" height="14" aria-hidden="true">
          <path fill="currentColor" d={MARK.blue} />
          <path fill="currentColor" d={MARK.sun} />
        </svg>
        <span>Bizector</span>
        <span aria-hidden="true">·</span>
        <span>now</span>
      </div>
      <strong className={`notify-preview-title${title.trim() ? '' : ' is-empty'}`}>
        {title.trim() || 'Title'}
      </strong>
      <p className={`notify-preview-body${body.trim() ? '' : ' is-empty'}`}>
        {body.trim() || 'The message'}
      </p>
    </div>
  );
}

function ReachLine({ target, reach, counted, audience }) {
  if (!target) {
    return (
      <p className="notify-reach dim">
        {audience === 'person' ? 'Choose the person to send to.' : 'Choose the account to send to.'}
      </p>
    );
  }
  if (reach.error) return <p className="notify-reach error-text">{reach.error.message}</p>;
  if (!counted) {
    return (
      <p className="notify-reach dim row">
        <span className="spinner" /> Counting who this reaches…
      </p>
    );
  }
  const missing = counted.everyone - counted.people;
  return (
    <div className="notify-reach">
      {counted.devices > 0 ? (
        <p>
          Reaches <strong>{fmtCount(counted.people)}</strong>{' '}
          {counted.people === 1 ? 'person' : 'people'} on{' '}
          <strong>{fmtCount(counted.devices)}</strong>{' '}
          {counted.devices === 1 ? 'phone' : 'phones'}.
        </p>
      ) : (
        <p>
          <strong>Nobody here can get notifications yet.</strong>
        </p>
      )}
      {missing > 0 ? (
        <p className="hint">
          {fmtCount(missing)} more {missing === 1 ? 'person is' : 'people are'} in this audience
          without a phone that can receive one: an older app, notifications turned off, or never
          signed in.
        </p>
      ) : null}
    </div>
  );
}

function AccountPicker({ value, onChange }) {
  const [query, setQuery] = useState('');
  const needle = useDebounced(query.trim(), 250);
  const found = useLoad(
    (signal) =>
      needle
        ? api(`/accounts?search=${encodeURIComponent(needle)}&limit=8`, { signal })
        : Promise.resolve([]),
    [needle],
  );

  if (value) {
    return (
      <div className="field">
        <span className="label">Account</span>
        <div className="notify-picked">
          <div className="stack grow">
            <strong className="truncate">{value.name}</strong>
            <StatusPill account={value} />
          </div>
          <button type="button" className="btn btn-sm" onClick={() => onChange(null)}>
            Change
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="field">
      <span className="label" id="account-search-label">
        Account
      </span>
      <div className="accounts-search notify-search">
        <Icon name="search" />
        <input
          className="input"
          autoFocus
          aria-labelledby="account-search-label"
          placeholder="Search accounts by name"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
        />
      </div>
      {needle ? (
        found.loading && !found.data ? (
          <p className="hint row">
            <span className="spinner" /> Searching…
          </p>
        ) : found.data?.length ? (
          <ul className="notify-options">
            {found.data.map((account) => (
              <li key={account.id}>
                <button type="button" onClick={() => onChange(account)}>
                  <span className="grow truncate">{account.name}</span>
                  <StatusPill account={account} />
                </button>
              </li>
            ))}
          </ul>
        ) : (
          <p className="hint">No account by that name.</p>
        )
      ) : null}
    </div>
  );
}

function PersonPicker({ account, value, onChange }) {
  const people = useLoad(
    (signal) => api(`/notifications/accounts/${account.id}/people`, { signal }),
    [account.id],
  );

  return (
    <div className="field">
      <span className="label">Person</span>
      {people.loading && !people.data ? (
        <p className="hint row">
          <span className="spinner" /> Loading people…
        </p>
      ) : people.error ? (
        <p className="error-text">{people.error.message}</p>
      ) : people.data.length === 0 ? (
        <p className="hint">Nobody has joined this account yet.</p>
      ) : (
        <ul className="notify-options" role="radiogroup" aria-label="Person">
          {people.data.map((person) => (
            <li key={person.id}>
              <button
                type="button"
                role="radio"
                aria-checked={value?.id === person.id}
                disabled={person.devices === 0}
                onClick={() => onChange(person)}
              >
                <span className="stack grow">
                  <strong className="truncate">{person.full_name || person.email}</strong>
                  <span className="dim truncate">
                    {person.role === 'admin' ? 'Admin' : 'Staff'} ·{' '}
                    {person.devices === 0
                      ? 'cannot get notifications yet'
                      : `${person.devices} ${person.devices === 1 ? 'phone' : 'phones'}`}
                  </span>
                </span>
                {value?.id === person.id ? <Icon name="check" /> : null}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

/** The last word before anything leaves: the exact text, and exactly who. */
function ConfirmSend({ draft, onClose, onSent }) {
  const target = targetOf(draft);
  const reach = useLoad(
    (signal) => api('/notifications/reach', { method: 'POST', body: target, signal }),
    [],
  );
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const counted = reach.data;

  async function send() {
    setBusy(true);
    setError('');
    try {
      onSent(
        await api('/notifications/send', {
          method: 'POST',
          body: {
            ...target,
            title: draft.title,
            body: draft.body,
            template_id: draft.template?.id || null,
          },
        }),
      );
    } catch (failure) {
      setError(failure.message);
      setBusy(false);
    }
  }

  return (
    <Modal
      title="Send this notification?"
      subtitle="It goes out straight away and cannot be taken back."
      onClose={onClose}
      footer={
        <>
          <button className="btn" type="button" onClick={onClose}>
            Cancel
          </button>
          <button
            className="btn btn-primary"
            type="button"
            disabled={busy || !counted || counted.devices === 0}
            onClick={send}
          >
            {busy ? <span className="spinner" /> : null}
            {counted
              ? `Send to ${fmtCount(counted.people)} ${counted.people === 1 ? 'person' : 'people'}`
              : 'Send'}
          </button>
        </>
      }
    >
      <div className="drawer-grid notify-facts">
        <div className="fact">
          <span className="fact-label">To</span>
          <span className="fact-value">
            {counted?.label || '…'}
            {target.admins_only ? ', admins only' : ''}
          </span>
        </div>
        <div className="fact">
          <span className="fact-label">Phones</span>
          <span className="fact-value">{counted ? fmtCount(counted.devices) : '…'}</span>
        </div>
      </div>
      <div className="notify-words">
        <strong>{draft.title.trim()}</strong>
        <p>{draft.body.trim()}</p>
      </div>
      <FilledIn text={draft.title + draft.body} />
      {reach.error ? <p className="error-text">{reach.error.message}</p> : null}
      {error ? <p className="error-text">{error}</p> : null}
    </Modal>
  );
}

/** Which placeholders this message uses, and what each becomes. */
function FilledIn({ text }) {
  const used = [
    text.includes('{name}') ? '{name} becomes each person’s first name' : null,
    text.includes('{business}') ? '{business} becomes their business name' : null,
  ].filter(Boolean);
  if (!used.length) return null;
  return (
    <p className="hint" style={{ margin: 0 }}>
      {used.join(', and ')}.
    </p>
  );
}

/* ---- Templates ------------------------------------------------------- */

function audienceText(template, endingDays) {
  if (!template.audience) return 'Chosen when sending';
  const who =
    template.audience === 'ending' ? `Plan ending within ${endingDays} days` : SEGMENT_LABEL[template.audience];
  return template.admins_only ? `${who}, admins only` : who;
}

function Templates({ templates, endingDays, onUse, onNew, onEdit }) {
  return (
    <section className="card" aria-labelledby="templates-title">
      <div className="card-pad row-between wrap">
        <div className="stack">
          <h2 id="templates-title">Templates</h2>
          <span className="muted">The ones you send often. Use one, then change what you need.</span>
        </div>
        <button className="btn" type="button" onClick={onNew}>
          New template
        </button>
      </div>
      {templates.length === 0 ? (
        <Empty title="No templates">Write one, or save a notification as a template.</Empty>
      ) : (
        <div className="table-wrap">
          <table className="data notify-templates">
            <thead>
              <tr>
                <th>Template</th>
                <th>What it says</th>
                <th>Usually for</th>
                <th className="right">
                  <span className="sr-only">Actions</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {templates.map((template) => (
                <tr key={template.id}>
                  <td>
                    <button type="button" className="table-action" onClick={() => onUse(template)}>
                      {template.name}
                    </button>
                  </td>
                  <td>
                    <div className="stack notify-said">
                      <span>{template.title}</span>
                      <span className="dim">{template.body}</span>
                    </div>
                  </td>
                  <td className="muted">{audienceText(template, endingDays)}</td>
                  <td className="right">
                    <div className="row-actions">
                      <button type="button" className="btn btn-sm" onClick={() => onUse(template)}>
                        Use
                      </button>
                      <button type="button" className="btn btn-sm" onClick={() => onEdit(template)}>
                        Edit
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

function TemplateForm({ template, endingDays, onRemove, onClose, onSaved }) {
  const [name, setName] = useState(template.name);
  const [title, setTitle] = useState(template.title);
  const [body, setBody] = useState(template.body);
  const [audience, setAudience] = useState(template.audience || '');
  const [adminsOnly, setAdminsOnly] = useState(template.admins_only);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const titleProblem = problemWith(title, TITLE_LIMIT, 'title');
  const bodyProblem = problemWith(body, BODY_LIMIT, 'message');

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError('');
    const payload = {
      name,
      title,
      body,
      audience: audience || null,
      admins_only: audience ? adminsOnly : false,
    };
    try {
      if (template.id) {
        await api(`/notifications/templates/${template.id}`, { method: 'PUT', body: payload });
      } else {
        await api('/notifications/templates', { method: 'POST', body: payload });
      }
      onSaved();
    } catch (failure) {
      setError(failure.message);
      setBusy(false);
    }
  }

  return (
    <Modal
      title={template.id ? 'Edit template' : 'New template'}
      subtitle={
        template.built_in
          ? 'One of the templates every portal starts with. Your version replaces it.'
          : undefined
      }
      onClose={onClose}
      footer={
        <>
          {template.id ? (
            <>
              <button className="btn btn-danger" type="button" onClick={onRemove}>
                Delete
              </button>
              <span className="grow" />
            </>
          ) : null}
          <button className="btn" type="button" onClick={onClose}>
            Cancel
          </button>
          <button
            className="btn btn-primary"
            type="submit"
            form="template-form"
            disabled={busy || !!titleProblem || !!bodyProblem}
          >
            {busy ? <span className="spinner" /> : null}
            Save template
          </button>
        </>
      }
    >
      <form id="template-form" onSubmit={submit} style={{ display: 'grid', gap: 16 }}>
        <Field label="Name" hint="For you. People only ever see the title and message.">
          <input
            className="input"
            required
            autoFocus={!template.name}
            maxLength={NAME_LIMIT}
            value={name}
            onChange={(event) => setName(event.target.value)}
          />
        </Field>
        <label className="field">
          <span className="row-between">
            <span className="label">Title</span>
            <Count value={title} limit={TITLE_LIMIT} />
          </span>
          <input
            className="input"
            required
            maxLength={TITLE_LIMIT + 20}
            value={title}
            onChange={(event) => setTitle(event.target.value)}
          />
          {titleProblem ? <span className="notify-problem">{titleProblem}</span> : null}
        </label>
        <label className="field">
          <span className="row-between">
            <span className="label">Message</span>
            <Count value={body} limit={BODY_LIMIT} />
          </span>
          <textarea
            className="textarea"
            required
            rows={3}
            maxLength={BODY_LIMIT + 40}
            value={body}
            onChange={(event) => setBody(event.target.value)}
          />
          {bodyProblem ? (
            <span className="notify-problem">{bodyProblem}</span>
          ) : (
            <span className="hint">
              {'{name}'} becomes each person’s first name, {'{business}'} their business name.
            </span>
          )}
        </label>
        <Field label="Usually for" hint="Using the template chooses this for you.">
          <select className="select" value={audience} onChange={(event) => setAudience(event.target.value)}>
            <option value="">Chosen when sending</option>
            <option value="everyone">Everyone</option>
            <option value="trial">On free trial</option>
            <option value="ending">Plan ending within {endingDays} days</option>
          </select>
        </Field>
        {audience ? (
          <label className="notify-check">
            <input
              type="checkbox"
              checked={adminsOnly}
              onChange={(event) => setAdminsOnly(event.target.checked)}
            />
            <span>Only admins</span>
          </label>
        ) : null}
        {error ? <p className="error-text">{error}</p> : null}
      </form>
    </Modal>
  );
}

function RemoveTemplate({ template, onClose, onRemoved }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  async function remove() {
    setBusy(true);
    setError('');
    try {
      await api(`/notifications/templates/${template.id}`, { method: 'DELETE' });
      onRemoved();
    } catch (failure) {
      setError(failure.message);
      setBusy(false);
    }
  }

  return (
    <Modal
      title="Delete this template?"
      subtitle={`“${template.name}”`}
      onClose={onClose}
      footer={
        <>
          <button className="btn" type="button" onClick={onClose}>
            Cancel
          </button>
          <button className="btn btn-danger" type="button" disabled={busy} onClick={remove}>
            {busy ? <span className="spinner" /> : null}
            Delete
          </button>
        </>
      }
    >
      <p style={{ margin: 0 }}>
        {template.built_in
          ? 'It is one of the templates every portal starts with, and it will not come back.'
          : 'Notifications already sent from it are not affected.'}
      </p>
      {error ? <p className="error-text">{error}</p> : null}
    </Modal>
  );
}

/* ---- What was sent --------------------------------------------------- */

function History({ sends }) {
  return (
    <section className="card" aria-labelledby="sent-title">
      <div className="card-pad">
        <h2 id="sent-title">Sent</h2>
      </div>
      {sends.length === 0 ? (
        <Empty title="Nothing sent yet">Notifications you send are listed here.</Empty>
      ) : (
        <div className="table-wrap">
          <table className="data notify-history">
            <thead>
              <tr>
                <th>When</th>
                <th>Notification</th>
                <th>To</th>
                <th>Reached</th>
              </tr>
            </thead>
            <tbody>
              {sends.map((send) => (
                <tr key={send.id}>
                  <td className="nowrap">
                    <div className="stack">
                      <span title={fmtDateTime(send.created_at)}>{fmtAgo(send.created_at)}</span>
                      <span className="dim">{send.sent_by_name || '—'}</span>
                    </div>
                  </td>
                  <td>
                    <div className="stack notify-said">
                      <span>{send.title}</span>
                      <span className="dim">{send.body}</span>
                      {send.template_name ? (
                        <span className="dim notify-from">From “{send.template_name}”</span>
                      ) : null}
                    </div>
                  </td>
                  <td>
                    {send.target_label || send.audience}
                    {send.admins_only ? <span className="dim">, admins only</span> : null}
                  </td>
                  <td>
                    <Progress send={send} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

function Progress({ send }) {
  const reached = `${fmtCount(send.delivered)} of ${fmtCount(send.devices)} ${send.devices === 1 ? 'phone' : 'phones'}`;
  const notes = [];
  if (send.failed) notes.push(`${fmtCount(send.failed)} failed`);
  if (send.gone) notes.push(`${fmtCount(send.gone)} no longer had the app`);

  if (send.status === 'sending') {
    return (
      <div className="stack">
        <span className="row">
          <span className="spinner" /> Sending
        </span>
        <span className="dim">
          {fmtCount(send.delivered + send.failed + send.gone)} of {fmtCount(send.devices)}
        </span>
      </div>
    );
  }
  if (send.status === 'failed' || send.status === 'interrupted') {
    return (
      <div className="stack">
        <Pill tone="stop">{send.status === 'failed' ? 'Stopped on an error' : 'Stopped by a restart'}</Pill>
        <span className="dim">{reached}</span>
      </div>
    );
  }
  return (
    <div className="stack">
      <Pill tone={send.delivered ? 'ok' : 'stop'}>{reached}</Pill>
      {notes.length ? <span className="dim">{notes.join(', ')}</span> : null}
    </div>
  );
}
