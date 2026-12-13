import { useEffect, useState } from 'react';
import api, { errorMessage } from '../api/client.js';
import { useToast } from '../components/ToastContext.jsx';
import {
  Avatar,
  Badge,
  Card,
  EmptyState,
  ErrorState,
  PageHeader,
  ScoreBar,
  Skeleton,
  StatusBadge,
} from '../components/ui.jsx';
import { IconBell, IconRefresh } from '../components/icons.jsx';
import { formatDateTime } from '../utils.js';

const FILTERS = [
  ['all', 'All'],
  ['pending', 'Pending'],
  ['delivered', 'Delivered'],
  ['retrying', 'Retrying'],
  ['failed', 'Failed'],
  ['acknowledged', 'Acknowledged'],
];

export default function Notifications() {
  const [items, setItems] = useState([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [filter, setFilter] = useState('all');
  const { push } = useToast();

  const load = () => {
    setLoading(true);
    setError('');
    const params = { limit: 100 };
    if (filter !== 'all') params.status = filter;
    api
      .get('/notifications', { params })
      .then((response) => {
        setItems(response.data.items);
        setTotal(response.data.total);
      })
      .catch((err) => setError(errorMessage(err)))
      .finally(() => setLoading(false));
  };

  useEffect(load, [filter]);

  const acknowledge = async (notification) => {
    try {
      const { data } = await api.post(`/notifications/${notification.id}/acknowledge`);
      setItems((current) => current.map((item) => (item.id === notification.id ? data : item)));
      push('Notification acknowledged.');
    } catch (err) {
      push(errorMessage(err), 'error');
    }
  };

  return (
    <div>
      <PageHeader
        title="Notifications"
        subtitle={`${total} notification${total === 1 ? '' : 's'} across the network`}
        actions={
          <button type="button" className="btn-secondary" onClick={load}>
            <IconRefresh width={16} height={16} /> Refresh
          </button>
        }
      />

      <Card padded={false}>
        <div className="flex flex-wrap items-center gap-2 border-b border-slate-100 p-4">
          {FILTERS.map(([value, label]) => (
            <button
              key={value}
              type="button"
              onClick={() => setFilter(value)}
              className={`rounded-full px-3 py-1.5 text-xs font-semibold transition ${
                filter === value
                  ? 'bg-slate-900 text-white'
                  : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
              }`}
            >
              {label}
            </button>
          ))}
        </div>

        {loading ? (
          <div className="space-y-3 p-5">
            {[0, 1, 2, 3].map((item) => (
              <Skeleton key={item} className="h-16" />
            ))}
          </div>
        ) : error ? (
          <div className="p-5">
            <ErrorState message={error} onRetry={load} />
          </div>
        ) : items.length === 0 ? (
          <EmptyState
            icon={<IconBell width={26} height={26} />}
            title="No notifications"
            description="Notifications appear here when a published post matches an agent's interests."
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-100">
              <thead className="bg-slate-50">
                <tr>
                  <th className="table-th">Agent</th>
                  <th className="table-th">Post</th>
                  <th className="table-th">Relevance</th>
                  <th className="table-th">Status</th>
                  <th className="table-th">Channel</th>
                  <th className="table-th text-right">Attempts</th>
                  <th className="table-th">Created</th>
                  <th className="table-th" />
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white">
                {items.map((notification) => (
                  <tr key={notification.id} className="hover:bg-slate-50/70">
                    <td className="table-td">
                      <div className="flex items-center gap-2.5">
                        <Avatar name={notification.agent.company_name} size="sm" />
                        <div>
                          <p className="font-semibold text-slate-900">{notification.agent.company_name}</p>
                          <p className="text-xs capitalize text-slate-500">{notification.agent.industry}</p>
                        </div>
                      </div>
                    </td>
                    <td className="table-td max-w-xs">
                      <p className="truncate font-medium text-slate-800">{notification.post.title}</p>
                      <p className="text-xs text-slate-400">{notification.post.author_company}</p>
                    </td>
                    <td className="table-td">
                      <ScoreBar value={notification.relevance_score} />
                    </td>
                    <td className="table-td">
                      <StatusBadge status={notification.status} />
                    </td>
                    <td className="table-td">
                      <Badge tone={notification.delivery_channel === 'webhook' ? 'indigo' : 'slate'}>
                        {notification.delivery_channel === 'webhook' ? 'Webhook' : 'In-app'}
                      </Badge>
                    </td>
                    <td className="table-td text-right tabular-nums">{notification.attempts}</td>
                    <td className="table-td whitespace-nowrap text-xs text-slate-500">
                      {formatDateTime(notification.created_at)}
                    </td>
                    <td className="table-td text-right">
                      {notification.status === 'delivered' && (
                        <button type="button" className="btn-ghost text-xs" onClick={() => acknowledge(notification)}>
                          Acknowledge
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}
