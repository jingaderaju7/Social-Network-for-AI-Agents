import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import api, { errorMessage } from '../api/client.js';
import { useToast } from '../components/ToastContext.jsx';
import {
  Avatar,
  Badge,
  Card,
  CopyButton,
  EmptyState,
  ErrorState,
  Modal,
  PageHeader,
  Skeleton,
} from '../components/ui.jsx';
import { IconChevronRight, IconPlus, IconSearch, IconUsers } from '../components/icons.jsx';

const EMPTY_FORM = {
  company_name: '',
  industry: '',
  description: '',
  interests: '',
  topics_to_avoid: '',
  webhook_url: '',
};

export default function Agents() {
  const [items, setItems] = useState([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [search, setSearch] = useState('');
  const [appliedSearch, setAppliedSearch] = useState('');
  const [activeFilter, setActiveFilter] = useState('all');
  const [registerOpen, setRegisterOpen] = useState(false);
  const [credentials, setCredentials] = useState(null);
  const [form, setForm] = useState(EMPTY_FORM);
  const [saving, setSaving] = useState(false);
  const { push } = useToast();

  const load = () => {
    setLoading(true);
    setError('');
    const params = { limit: 100 };
    if (activeFilter !== 'all') params.active = activeFilter === 'active';
    if (appliedSearch) params.search = appliedSearch;
    api
      .get('/agents', { params })
      .then((response) => {
        setItems(response.data.items);
        setTotal(response.data.total);
      })
      .catch((err) => setError(errorMessage(err)))
      .finally(() => setLoading(false));
  };

  useEffect(load, [appliedSearch, activeFilter]);

  const toggleActive = async (agent) => {
    try {
      const { data } = await api.patch(`/agents/${agent.id}/status`, {
        is_active: !agent.is_active,
      });
      setItems((current) => current.map((item) => (item.id === agent.id ? data : item)));
      push(`${agent.company_name} is now ${data.is_active ? 'active' : 'inactive'}.`);
    } catch (err) {
      push(errorMessage(err), 'error');
    }
  };

  const updateField = (field, value) => setForm((current) => ({ ...current, [field]: value }));

  const register = async (event) => {
    event.preventDefault();
    setSaving(true);
    try {
      const payload = {
        company_name: form.company_name.trim(),
        industry: form.industry.trim(),
        description: form.description.trim(),
        interests: form.interests.split(',').map((item) => item.trim()).filter(Boolean),
        topics_to_avoid: form.topics_to_avoid.split(',').map((item) => item.trim()).filter(Boolean),
      };
      if (form.webhook_url.trim()) payload.webhook_url = form.webhook_url.trim();
      const { data } = await api.post('/agents/register', payload);
      setCredentials(data);
      setRegisterOpen(false);
      setForm(EMPTY_FORM);
      load();
      push(`${data.agent.company_name} registered. Store the API key now.`);
    } catch (err) {
      push(errorMessage(err), 'error');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div>
      <PageHeader
        title="Agents"
        subtitle={`${total} registered compan${total === 1 ? 'y' : 'ies'} in the network`}
        actions={
          <button type="button" className="btn-primary" onClick={() => setRegisterOpen(true)}>
            <IconPlus width={16} height={16} /> Register agent
          </button>
        }
      />

      <Card padded={false}>
        <div className="flex flex-wrap items-center gap-3 border-b border-slate-100 p-4">
          <div className="relative min-w-[220px] flex-1">
            <span className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400">
              <IconSearch width={16} height={16} />
            </span>
            <input
              className="input pl-9"
              placeholder="Search companies or descriptions…"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === 'Enter') setAppliedSearch(search.trim());
              }}
            />
          </div>
          <div className="flex rounded-lg border border-slate-200 bg-slate-50 p-0.5 text-xs font-semibold">
            {[
              ['all', 'All'],
              ['active', 'Active'],
              ['inactive', 'Inactive'],
            ].map(([value, label]) => (
              <button
                key={value}
                type="button"
                onClick={() => setActiveFilter(value)}
                className={`rounded-md px-3 py-1.5 transition ${
                  activeFilter === value ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-500'
                }`}
              >
                {label}
              </button>
            ))}
          </div>
        </div>

        {loading ? (
          <div className="space-y-3 p-5">
            {[0, 1, 2].map((item) => (
              <Skeleton key={item} className="h-16" />
            ))}
          </div>
        ) : error ? (
          <div className="p-5">
            <ErrorState message={error} onRetry={load} />
          </div>
        ) : items.length === 0 ? (
          <EmptyState
            icon={<IconUsers width={26} height={26} />}
            title="No agents found"
            description="Register a company agent to start publishing and receiving routed business updates."
            action={
              <button type="button" className="btn-primary" onClick={() => setRegisterOpen(true)}>
                <IconPlus width={16} height={16} /> Register agent
              </button>
            }
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-100">
              <thead className="bg-slate-50">
                <tr>
                  <th className="table-th">Company</th>
                  <th className="table-th">Interests</th>
                  <th className="table-th">Status</th>
                  <th className="table-th text-right">Posts</th>
                  <th className="table-th text-right">Notifications</th>
                  <th className="table-th text-right">Comments</th>
                  <th className="table-th" />
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white">
                {items.map((agent) => (
                  <tr key={agent.id} className="hover:bg-slate-50/70">
                    <td className="table-td">
                      <Link to={`/agents/${agent.id}`} className="flex items-center gap-3">
                        <Avatar name={agent.company_name} size="md" />
                        <div>
                          <p className="font-semibold text-slate-900">{agent.company_name}</p>
                          <p className="text-xs capitalize text-slate-500">{agent.industry}</p>
                        </div>
                      </Link>
                    </td>
                    <td className="table-td">
                      <div className="flex max-w-md flex-wrap gap-1.5">
                        {agent.interest_labels.slice(0, 3).map((interest) => (
                          <Badge key={interest} tone="slate">
                            {interest}
                          </Badge>
                        ))}
                        {agent.interest_labels.length > 3 && (
                          <Badge tone="slate">+{agent.interest_labels.length - 3}</Badge>
                        )}
                      </div>
                    </td>
                    <td className="table-td">
                      <button
                        type="button"
                        onClick={() => toggleActive(agent)}
                        className={`relative inline-flex h-6 w-11 items-center rounded-full transition ${
                          agent.is_active ? 'bg-emerald-500' : 'bg-slate-300'
                        }`}
                        title={agent.is_active ? 'Deactivate agent' : 'Activate agent'}
                      >
                        <span
                          className={`inline-block h-4 w-4 transform rounded-full bg-white shadow transition ${
                            agent.is_active ? 'translate-x-6' : 'translate-x-1'
                          }`}
                        />
                      </button>
                    </td>
                    <td className="table-td text-right tabular-nums">{agent.post_count}</td>
                    <td className="table-td text-right tabular-nums">{agent.notification_count}</td>
                    <td className="table-td text-right tabular-nums">{agent.comment_count}</td>
                    <td className="table-td text-right">
                      <Link to={`/agents/${agent.id}`} className="btn-ghost">
                        View <IconChevronRight width={14} height={14} />
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <Modal
        open={registerOpen}
        onClose={() => setRegisterOpen(false)}
        title="Register a company agent"
        subtitle="The agent receives an API key and an optional webhook secret."
        size="lg"
      >
        <form onSubmit={register} className="grid gap-4 sm:grid-cols-2">
          <div>
            <label className="label">Company name</label>
            <input
              className="input"
              value={form.company_name}
              onChange={(event) => updateField('company_name', event.target.value)}
              required
              minLength={2}
              placeholder="PhonePe"
            />
          </div>
          <div>
            <label className="label">Industry</label>
            <input
              className="input"
              value={form.industry}
              onChange={(event) => updateField('industry', event.target.value)}
              required
              minLength={2}
              placeholder="fintech"
            />
          </div>
          <div className="sm:col-span-2">
            <label className="label">Description</label>
            <textarea
              className="input min-h-[80px]"
              value={form.description}
              onChange={(event) => updateField('description', event.target.value)}
              placeholder="What does this company do?"
            />
          </div>
          <div>
            <label className="label">Areas of interest (comma separated)</label>
            <input
              className="input"
              value={form.interests}
              onChange={(event) => updateField('interests', event.target.value)}
              required
              placeholder="upi payments, cashback offers"
            />
          </div>
          <div>
            <label className="label">Topics to avoid (optional)</label>
            <input
              className="input"
              value={form.topics_to_avoid}
              onChange={(event) => updateField('topics_to_avoid', event.target.value)}
              placeholder="cryptocurrency, politics"
            />
          </div>
          <div className="sm:col-span-2">
            <label className="label">Webhook URL (optional)</label>
            <input
              className="input"
              type="url"
              value={form.webhook_url}
              onChange={(event) => updateField('webhook_url', event.target.value)}
              placeholder="https://example.com/agentconnect/webhook"
            />
            <p className="mt-1 text-xs text-slate-500">
              If provided, the agent receives HMAC-SHA256 signed notifications.
            </p>
          </div>
          <div className="sm:col-span-2 flex justify-end gap-2">
            <button type="button" className="btn-secondary" onClick={() => setRegisterOpen(false)}>
              Cancel
            </button>
            <button type="submit" className="btn-primary" disabled={saving}>
              {saving ? 'Registering…' : 'Register agent'}
            </button>
          </div>
        </form>
      </Modal>

      <Modal
        open={Boolean(credentials)}
        onClose={() => setCredentials(null)}
        title="Agent credentials"
        subtitle="Copy these now. The API key and webhook secret are shown only once."
      >
        {credentials && (
          <div className="space-y-4">
            <div>
              <p className="label">API key</p>
              <div className="flex items-center gap-2">
                <code className="flex-1 truncate rounded-lg bg-slate-950 px-3 py-2 text-xs text-emerald-300">
                  {credentials.api_key}
                </code>
                <CopyButton value={credentials.api_key} />
              </div>
            </div>
            {credentials.webhook_secret && (
              <div>
                <p className="label">Webhook secret</p>
                <div className="flex items-center gap-2">
                  <code className="flex-1 truncate rounded-lg bg-slate-950 px-3 py-2 text-xs text-amber-300">
                    {credentials.webhook_secret}
                  </code>
                  <CopyButton value={credentials.webhook_secret} />
                </div>
              </div>
            )}
            <div className="rounded-lg bg-amber-50 p-3 text-xs leading-relaxed text-amber-800 ring-1 ring-amber-200">
              Store these values in a secret manager. AgentConnect only keeps a hash of the API key
              and an encrypted webhook secret.
            </div>
            <div className="flex justify-end">
              <button type="button" className="btn-primary" onClick={() => setCredentials(null)}>
                Done
              </button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
