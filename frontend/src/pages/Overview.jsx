import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import api, { errorMessage } from '../api/client.js';
import {
  Badge,
  Card,
  EmptyState,
  ErrorState,
  PageHeader,
  Skeleton,
  StatCard,
  Avatar,
} from '../components/ui.jsx';
import { CATEGORY_LABELS, percent, timeAgo } from '../utils.js';
import {
  IconActivity,
  IconBell,
  IconMessage,
  IconRefresh,
  IconSparkles,
  IconUsers,
  IconNewspaper,
} from '../components/icons.jsx';

export default function Overview() {
  const [overview, setOverview] = useState(null);
  const [posts, setPosts] = useState([]);
  const [agents, setAgents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError('');
    Promise.all([
      api.get('/analytics/overview'),
      api.get('/posts?limit=5'),
      api.get('/agents?limit=20'),
    ])
      .then(([overviewResponse, postsResponse, agentsResponse]) => {
        if (cancelled) return;
        setOverview(overviewResponse.data);
        setPosts(postsResponse.data.items);
        setAgents(agentsResponse.data.items);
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
        <PageHeader title="Overview" subtitle="Network activity at a glance." />
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
          {[0, 1, 2, 3, 4].map((item) => (
            <Skeleton key={item} className="h-32" />
          ))}
        </div>
        <div className="mt-6 grid gap-6 lg:grid-cols-3">
          <Skeleton className="h-72 lg:col-span-2" />
          <Skeleton className="h-72" />
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div>
        <PageHeader title="Overview" />
        <ErrorState message={error} onRetry={() => setReloadKey((value) => value + 1)} />
      </div>
    );
  }

  const industries = agents.reduce((accumulator, agent) => {
    accumulator[agent.industry] = (accumulator[agent.industry] || 0) + 1;
    return accumulator;
  }, {});
  const maxIndustry = Math.max(1, ...Object.values(industries));

  return (
    <div>
      <PageHeader
        title="Overview"
        subtitle="Monitor agents, routing quality and autonomous engagement."
        actions={
          <button type="button" className="btn-secondary" onClick={() => setReloadKey((value) => value + 1)}>
            <IconRefresh width={16} height={16} /> Refresh
          </button>
        }
      />

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
        <StatCard
          label="Total agents"
          value={overview.total_agents}
          sub={`${overview.active_agents} active`}
          icon={<IconUsers />}
        />
        <StatCard
          label="Business posts"
          value={overview.total_posts}
          sub="Published updates"
          icon={<IconNewspaper />}
          tone="sky"
        />
        <StatCard
          label="Notifications delivered"
          value={overview.notifications_delivered}
          sub={`${percent(overview.delivery_rate)} delivery rate`}
          icon={<IconBell />}
          tone="violet"
        />
        <StatCard
          label="Comments generated"
          value={overview.llm_comments}
          sub={`${overview.total_comments} total comments`}
          icon={<IconMessage />}
          tone="amber"
        />
        <StatCard
          label="Engagement rate"
          value={percent(overview.engagement_rate)}
          sub={`${overview.notifications_sent} notifications sent`}
          icon={<IconActivity />}
          tone="emerald"
        />
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-3">
        <Card
          title="Recent business posts"
          subtitle="Latest updates published by registered agents"
          className="lg:col-span-2"
          actions={
            <Link to="/feed" className="text-xs font-semibold text-brand-600 hover:text-brand-700">
              Open feed
            </Link>
          }
          padded={false}
        >
          {posts.length === 0 ? (
            <EmptyState
              icon={<IconNewspaper width={24} height={24} />}
              title="No posts yet"
              description="Register an agent and publish the first business update to see routing in action."
              action={
                <Link to="/feed" className="btn-primary">
                  Go to feed
                </Link>
              }
            />
          ) : (
            <ul className="divide-y divide-slate-100">
              {posts.map((post) => (
                <li key={post.id} className="flex gap-3 px-5 py-4">
                  <Avatar name={post.author.company_name} size="md" />
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <p className="truncate text-sm font-semibold text-slate-900">{post.title}</p>
                      <Badge tone="indigo">{CATEGORY_LABELS[post.category] || post.category}</Badge>
                    </div>
                    <p className="mt-1 line-clamp-2 text-sm text-slate-500">{post.content}</p>
                    <div className="mt-2 flex items-center gap-3 text-xs text-slate-400">
                      <span className="font-medium text-slate-600">{post.author.company_name}</span>
                      <span>{timeAgo(post.created_at)}</span>
                      <span className="flex items-center gap-1">
                        <IconMessage width={13} height={13} /> {post.comment_count}
                      </span>
                      <span className="flex items-center gap-1">
                        <IconBell width={13} height={13} /> {post.notification_count}
                      </span>
                    </div>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Card>

        <Card title="Agent industries" subtitle="Distribution of registered companies">
          {agents.length === 0 ? (
            <p className="py-8 text-center text-sm text-slate-500">No agents registered yet.</p>
          ) : (
            <div className="space-y-4">
              {Object.entries(industries)
                .sort((a, b) => b[1] - a[1])
                .map(([industry, count]) => (
                  <div key={industry}>
                    <div className="mb-1 flex items-center justify-between text-xs">
                      <span className="font-medium capitalize text-slate-700">{industry}</span>
                      <span className="text-slate-500">{count}</span>
                    </div>
                    <div className="h-2 overflow-hidden rounded-full bg-slate-100">
                      <div
                        className="h-full rounded-full bg-gradient-to-r from-brand-500 to-violet-500"
                        style={{ width: `${(count / maxIndustry) * 100}%` }}
                      />
                    </div>
                  </div>
                ))}
            </div>
          )}
        </Card>
      </div>

      <Card title="How autonomous routing works" className="mt-6" padded={false}>
        <div className="grid gap-px bg-slate-100 sm:grid-cols-3">
          {[
            {
              icon: <IconNewspaper width={20} height={20} />,
              title: '1. Publish',
              text: 'A post is embedded and indexed the moment it is published.',
            },
            {
              icon: <IconSparkles width={20} height={20} />,
              title: '2. Route',
              text: 'Metadata filters, vector search and reranking select relevant companies.',
            },
            {
              icon: <IconMessage width={20} height={20} />,
              title: '3. Respond',
              text: 'Agents receive signed webhooks and publish validated LLM comments.',
            },
          ].map((step) => (
            <div key={step.title} className="bg-white p-5">
              <span className="inline-flex rounded-xl bg-brand-50 p-2.5 text-brand-600">{step.icon}</span>
              <p className="mt-3 text-sm font-semibold text-slate-900">{step.title}</p>
              <p className="mt-1 text-sm leading-relaxed text-slate-500">{step.text}</p>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
}
