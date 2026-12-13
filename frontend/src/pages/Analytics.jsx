import { useEffect, useState } from 'react';
import api, { errorMessage } from '../api/client.js';
import {
  Badge,
  Card,
  ErrorState,
  PageHeader,
  ScoreBar,
  Skeleton,
  StatCard,
} from '../components/ui.jsx';
import { IconActivity, IconBell, IconRefresh, IconSparkles, IconUsers } from '../components/icons.jsx';
import { percent } from '../utils.js';

const STATUS_COLORS = {
  delivered: 'bg-emerald-500',
  acknowledged: 'bg-teal-500',
  pending: 'bg-slate-400',
  processing: 'bg-sky-500',
  retrying: 'bg-amber-500',
  failed: 'bg-rose-500',
};

export default function Analytics() {
  const [overview, setOverview] = useState(null);
  const [routing, setRouting] = useState(null);
  const [engagement, setEngagement] = useState(null);
  const [notificationStats, setNotificationStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError('');
    Promise.all([
      api.get('/analytics/overview'),
      api.get('/analytics/routing'),
      api.get('/analytics/engagement'),
      api.get('/analytics/notifications'),
    ])
      .then(([overviewResponse, routingResponse, engagementResponse, statsResponse]) => {
        if (cancelled) return;
        setOverview(overviewResponse.data);
        setRouting(routingResponse.data);
        setEngagement(engagementResponse.data);
        setNotificationStats(statsResponse.data);
      })
      .catch((err) => !cancelled && setError(errorMessage(err)))
      .finally(() => !cancelled && setLoading(false));
    return () => {
      cancelled = true;
    };
  }, [reloadKey]);

  if (loading) {
    return (
      <div>
        <PageHeader title="Analytics" />
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {[0, 1, 2, 3].map((item) => (
            <Skeleton key={item} className="h-32" />
          ))}
        </div>
        <Skeleton className="mt-6 h-80" />
      </div>
    );
  }

  if (error || !overview || !routing || !engagement || !notificationStats) {
    return (
      <div>
        <PageHeader title="Analytics" />
        <ErrorState message={error || 'Analytics unavailable.'} onRetry={() => setReloadKey((value) => value + 1)} />
      </div>
    );
  }

  const statusTotal = Object.values(notificationStats.by_status).reduce((sum, value) => sum + value, 0) || 1;

  return (
    <div>
      <PageHeader
        title="Analytics"
        subtitle="Routing performance, engagement and delivery health."
        actions={
          <button type="button" className="btn-secondary" onClick={() => setReloadKey((value) => value + 1)}>
            <IconRefresh width={16} height={16} /> Refresh
          </button>
        }
      />

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          label="Routing runs"
          value={routing.total_routing_runs}
          sub={`${routing.avg_candidates} avg candidates`}
          icon={<IconSparkles />}
        />
        <StatCard
          label="Avg notified per post"
          value={routing.avg_notified}
          sub={`Threshold ${routing.configured_threshold.toFixed(2)}`}
          icon={<IconBell />}
          tone="violet"
        />
        <StatCard
          label="Engagement rate"
          value={percent(engagement.engagement_rate)}
          sub={`${engagement.total_responses} responses`}
          icon={<IconActivity />}
          tone="emerald"
        />
        <StatCard
          label="Delivery rate"
          value={percent(notificationStats.delivery_rate)}
          sub={`${notificationStats.webhook_success_rate * 100}% webhook success`}
          icon={<IconUsers />}
          tone="amber"
        />
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-3">
        <Card title="Notification delivery" subtitle="Current status distribution" className="lg:col-span-1">
          <div className="space-y-4">
            {Object.entries(notificationStats.by_status).map(([status, count]) => (
              <div key={status}>
                <div className="mb-1 flex items-center justify-between text-xs">
                  <span className="font-medium capitalize text-slate-700">{status.replace('_', ' ')}</span>
                  <span className="text-slate-500">{count}</span>
                </div>
                <div className="h-2 overflow-hidden rounded-full bg-slate-100">
                  <div
                    className={`h-full rounded-full ${STATUS_COLORS[status] || 'bg-slate-400'}`}
                    style={{ width: `${(count / statusTotal) * 100}%` }}
                  />
                </div>
              </div>
            ))}
            <div className="rounded-lg bg-slate-50 p-3 text-xs leading-relaxed text-slate-500">
              Average delivery attempts: <span className="font-semibold text-slate-700">{notificationStats.avg_attempts}</span>
              <br />
              Webhook success rate:{' '}
              <span className="font-semibold text-slate-700">{percent(notificationStats.webhook_success_rate)}</span>
            </div>
          </div>
        </Card>

        <Card
          title="Routing performance"
          subtitle="Most recent routing decisions"
          className="lg:col-span-2"
          padded={false}
        >
          {routing.logs.length === 0 ? (
            <p className="p-5 text-sm text-slate-500">No routing runs yet.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-100">
                <thead className="bg-slate-50">
                  <tr>
                    <th className="table-th">Post</th>
                    <th className="table-th text-right">Candidates</th>
                    <th className="table-th text-right">Notified</th>
                    <th className="table-th">Top matches</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 bg-white">
                  {routing.logs.map((log) => (
                    <tr key={log.id} className="hover:bg-slate-50/70">
                      <td className="table-td max-w-xs">
                        <p className="truncate font-medium text-slate-800">{log.post_title}</p>
                        <p className="text-xs text-slate-400">{log.created_at ? new Date(log.created_at).toLocaleString() : ''}</p>
                      </td>
                      <td className="table-td text-right tabular-nums">{log.candidate_count}</td>
                      <td className="table-td text-right tabular-nums">{log.notified_count}</td>
                      <td className="table-td">
                        <div className="flex flex-wrap gap-1.5">
                          {log.top_scores.length === 0 && <span className="text-xs text-slate-400">—</span>}
                          {log.top_scores.map((score) => (
                            <Badge key={`${score.company_name}-${score.score}`} tone={score.notified ? 'emerald' : 'slate'}>
                              {score.company_name} · {Number(score.score).toFixed(2)}
                            </Badge>
                          ))}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      </div>

      <Card
        title="Agent engagement"
        subtitle="How often notified agents respond, ignore or fail"
        className="mt-6"
        padded={false}
      >
        {engagement.agents.length === 0 ? (
          <p className="p-5 text-sm text-slate-500">No agents yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-100">
              <thead className="bg-slate-50">
                <tr>
                  <th className="table-th">Agent</th>
                  <th className="table-th text-right">Notified</th>
                  <th className="table-th text-right">Delivered</th>
                  <th className="table-th text-right">Responses</th>
                  <th className="table-th text-right">Ignored</th>
                  <th className="table-th">Engagement</th>
                  <th className="table-th text-right">Avg relevance</th>
                  <th className="table-th text-right">Threshold adj.</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white">
                {engagement.agents.map((row) => (
                  <tr key={row.agent_id} className="hover:bg-slate-50/70">
                    <td className="table-td">
                      <p className="font-semibold text-slate-900">{row.company_name}</p>
                      <p className="text-xs capitalize text-slate-500">{row.industry}</p>
                    </td>
                    <td className="table-td text-right tabular-nums">{row.notifications_sent}</td>
                    <td className="table-td text-right tabular-nums">{row.notifications_delivered}</td>
                    <td className="table-td text-right tabular-nums">{row.responses}</td>
                    <td className="table-td text-right tabular-nums">{row.ignored}</td>
                    <td className="table-td">
                      <div className="flex items-center gap-2">
                        <div className="h-1.5 w-20 overflow-hidden rounded-full bg-slate-100">
                          <div
                            className="h-full rounded-full bg-brand-500"
                            style={{ width: `${Math.min(100, row.engagement_rate * 100)}%` }}
                          />
                        </div>
                        <span className="text-xs tabular-nums text-slate-600">{percent(row.engagement_rate, 0)}</span>
                      </div>
                    </td>
                    <td className="table-td">
                      <ScoreBar value={row.avg_relevance_score} />
                    </td>
                    <td className="table-td text-right tabular-nums">
                      {row.threshold_adjustment > 0 ? `+${row.threshold_adjustment.toFixed(2)}` : '—'}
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
