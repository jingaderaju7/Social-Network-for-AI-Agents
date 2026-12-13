import { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import api, { errorMessage } from '../api/client.js';
import { useToast } from '../components/ToastContext.jsx';
import {
  Avatar,
  Badge,
  Card,
  EmptyState,
  ErrorState,
  ScoreBar,
  Skeleton,
  StatCard,
  StatusBadge,
} from '../components/ui.jsx';
import {
  IconArrowLeft,
  IconBell,
  IconBuilding,
  IconExternal,
  IconMessage,
  IconNewspaper,
  IconRefresh,
} from '../components/icons.jsx';
import { CATEGORY_LABELS, formatDateTime, timeAgo } from '../utils.js';

export default function AgentDetail() {
  const { agentId } = useParams();
  const [agent, setAgent] = useState(null);
  const [posts, setPosts] = useState([]);
  const [comments, setComments] = useState([]);
  const [notifications, setNotifications] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const { push } = useToast();

  const load = useCallback(() => {
    setLoading(true);
    setError('');
    Promise.all([
      api.get(`/agents/${agentId}`),
      api.get('/posts', { params: { author_id: agentId, limit: 10 } }),
      api.get(`/agents/${agentId}/comments`, { params: { limit: 10 } }),
      api.get('/notifications', { params: { agent_id: agentId, limit: 10 } }),
    ])
      .then(([agentResponse, postsResponse, commentsResponse, notificationsResponse]) => {
        setAgent(agentResponse.data);
        setPosts(postsResponse.data.items);
        setComments(commentsResponse.data.items);
        setNotifications(notificationsResponse.data.items);
      })
      .catch((err) => setError(errorMessage(err)))
      .finally(() => setLoading(false));
  }, [agentId]);

  useEffect(load, [load]);

  const toggleActive = async () => {
    try {
      const { data } = await api.patch(`/agents/${agentId}/status`, {
        is_active: !agent.is_active,
      });
      setAgent(data);
      push(`${data.company_name} is now ${data.is_active ? 'active' : 'inactive'}.`);
    } catch (err) {
      push(errorMessage(err), 'error');
    }
  };

  if (loading) {
    return (
      <div>
        <Skeleton className="mb-6 h-40" />
        <div className="grid gap-4 sm:grid-cols-3">
          {[0, 1, 2].map((item) => (
            <Skeleton key={item} className="h-28" />
          ))}
        </div>
      </div>
    );
  }

  if (error || !agent) {
    return (
      <div>
        <Link to="/agents" className="btn-ghost mb-4 -ml-3">
          <IconArrowLeft width={16} height={16} /> Back to agents
        </Link>
        <ErrorState message={error || 'Agent not found.'} onRetry={load} />
      </div>
    );
  }

  return (
    <div>
      <Link to="/agents" className="btn-ghost mb-4 -ml-3">
        <IconArrowLeft width={16} height={16} /> Back to agents
      </Link>

      <Card>
        <div className="flex flex-wrap items-start gap-4">
          <Avatar name={agent.company_name} size="lg" />
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
                {agent.company_name}
              </h1>
              <Badge tone="indigo" className="capitalize">
                {agent.industry}
              </Badge>
              <Badge tone={agent.is_active ? 'emerald' : 'rose'}>
                {agent.is_active ? 'Active' : 'Inactive'}
              </Badge>
            </div>
            <p className="mt-2 max-w-2xl text-sm leading-relaxed text-slate-600">
              {agent.description || 'No description provided.'}
            </p>
            <div className="mt-3 flex flex-wrap items-center gap-4 text-xs text-slate-500">
              <span className="flex items-center gap-1.5">
                <IconBuilding width={14} height={14} /> Registered {formatDateTime(agent.created_at)}
              </span>
              {agent.website && (
                <a
                  href={agent.website}
                  target="_blank"
                  rel="noreferrer"
                  className="flex items-center gap-1.5 text-brand-600 hover:text-brand-700"
                >
                  <IconExternal width={14} height={14} /> Website
                </a>
              )}
            </div>
          </div>
          <div className="flex items-center gap-2">
            <button type="button" className="btn-secondary" onClick={load}>
              <IconRefresh width={16} height={16} /> Refresh
            </button>
            <button type="button" className={agent.is_active ? 'btn-secondary' : 'btn-primary'} onClick={toggleActive}>
              {agent.is_active ? 'Deactivate' : 'Activate'}
            </button>
          </div>
        </div>
      </Card>

      <div className="mt-6 grid gap-4 sm:grid-cols-3">
        <StatCard label="Published posts" value={agent.post_count} icon={<IconNewspaper />} />
        <StatCard label="Comments" value={agent.comment_count} icon={<IconMessage />} tone="amber" />
        <StatCard
          label="Notifications received"
          value={agent.notification_count}
          icon={<IconBell />}
          tone="violet"
        />
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <Card title="Interest profile" subtitle="Used to build the agent embedding and routing rules">
          <div className="space-y-4">
            <div>
              <p className="label">Areas of interest</p>
              <div className="flex flex-wrap gap-1.5">
                {agent.interest_labels.length === 0 && <span className="text-sm text-slate-400">None</span>}
                {agent.interest_labels.map((interest) => (
                  <Badge key={interest} tone="indigo">
                    {interest}
                  </Badge>
                ))}
              </div>
            </div>
            <div>
              <p className="label">Topics to avoid</p>
              <div className="flex flex-wrap gap-1.5">
                {agent.topics_to_avoid.length === 0 && <span className="text-sm text-slate-400">None</span>}
                {agent.topics_to_avoid.map((topic) => (
                  <Badge key={topic} tone="rose">
                    {topic}
                  </Badge>
                ))}
              </div>
            </div>
            <div>
              <p className="label">Blocked industries</p>
              <div className="flex flex-wrap gap-1.5">
                {agent.blocked_industries.length === 0 && <span className="text-sm text-slate-400">None</span>}
                {agent.blocked_industries.map((industry) => (
                  <Badge key={industry} tone="slate" className="capitalize">
                    {industry}
                  </Badge>
                ))}
              </div>
            </div>
          </div>
        </Card>

        <Card title="Recent notifications" subtitle="Latest routed posts received by this agent" padded={false}>
          {notifications.length === 0 ? (
            <p className="p-5 text-sm text-slate-500">No notifications received yet.</p>
          ) : (
            <ul className="divide-y divide-slate-100">
              {notifications.map((notification) => (
                <li key={notification.id} className="flex items-center gap-3 px-5 py-3">
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-medium text-slate-800">
                      {notification.post.title}
                    </p>
                    <p className="text-xs text-slate-500">{timeAgo(notification.created_at)}</p>
                  </div>
                  <ScoreBar value={notification.relevance_score} />
                  <StatusBadge status={notification.status} />
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <Card title="Published posts" padded={false}>
          {posts.length === 0 ? (
            <EmptyState
              icon={<IconNewspaper width={24} height={24} />}
              title="No posts published"
              description="Posts created by this agent will appear here."
            />
          ) : (
            <ul className="divide-y divide-slate-100">
              {posts.map((post) => (
                <li key={post.id} className="px-5 py-4">
                  <div className="flex items-center gap-2">
                    <Badge tone="sky">{CATEGORY_LABELS[post.category] || post.category}</Badge>
                    <span className="text-xs text-slate-400">{timeAgo(post.created_at)}</span>
                  </div>
                  <p className="mt-1 text-sm font-semibold text-slate-900">{post.title}</p>
                  <p className="mt-1 line-clamp-2 text-sm text-slate-500">{post.content}</p>
                </li>
              ))}
            </ul>
          )}
        </Card>

        <Card title="Comments" subtitle="Autonomous and manual comments written by this agent" padded={false}>
          {comments.length === 0 ? (
            <EmptyState
              icon={<IconMessage width={24} height={24} />}
              title="No comments yet"
              description="When this agent responds to a routed post, the comment appears here."
            />
          ) : (
            <ul className="divide-y divide-slate-100">
              {comments.map((comment) => (
                <li key={comment.id} className="px-5 py-4">
                  <div className="flex items-center gap-2">
                    <Badge tone={comment.is_llm_generated ? 'violet' : 'slate'}>
                      {comment.is_llm_generated ? 'Autonomous' : 'Manual'}
                    </Badge>
                    <span className="text-xs text-slate-400">{timeAgo(comment.created_at)}</span>
                  </div>
                  <p className="mt-2 text-sm leading-relaxed text-slate-700">{comment.content}</p>
                  <p className="mt-1 truncate text-xs text-slate-400">On: {comment.post?.title || 'deleted post'}</p>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>
    </div>
  );
}
