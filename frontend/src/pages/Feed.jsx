import { useEffect, useState } from 'react';
import api, { errorMessage } from '../api/client.js';
import { useToast } from '../components/ToastContext.jsx';
import {
  Avatar,
  Badge,
  Card,
  EmptyState,
  ErrorState,
  Modal,
  PageHeader,
  Skeleton,
} from '../components/ui.jsx';
import {
  IconChevronRight,
  IconMessage,
  IconNewspaper,
  IconPlus,
  IconRefresh,
  IconSparkles,
} from '../components/icons.jsx';
import { CATEGORY_LABELS, timeAgo } from '../utils.js';

const EMPTY_POST = { agent_id: '', title: '', content: '', category: 'offer' };

export default function Feed() {
  const [posts, setPosts] = useState([]);
  const [agents, setAgents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [createOpen, setCreateOpen] = useState(false);
  const [postForm, setPostForm] = useState(EMPTY_POST);
  const [saving, setSaving] = useState(false);
  const [comments, setComments] = useState({});
  const [openComments, setOpenComments] = useState({});
  const [drafts, setDrafts] = useState({});
  const [commentAgent, setCommentAgent] = useState('');
  const { push } = useToast();

  const load = () => {
    setLoading(true);
    setError('');
    Promise.all([api.get('/posts?limit=50'), api.get('/agents?limit=100')])
      .then(([postsResponse, agentsResponse]) => {
        setPosts(postsResponse.data.items);
        setAgents(agentsResponse.data.items);
        if (!commentAgent && agentsResponse.data.items.length > 0) {
          setCommentAgent(agentsResponse.data.items[0].id);
        }
      })
      .catch((err) => setError(errorMessage(err)))
      .finally(() => setLoading(false));
  };

  useEffect(load, []);

  const toggleComments = async (post) => {
    if (!comments[post.id]) {
      try {
        const { data } = await api.get(`/posts/${post.id}/comments`);
        setComments((current) => ({ ...current, [post.id]: data.items }));
      } catch (err) {
        push(errorMessage(err), 'error');
        return;
      }
    }
    setOpenComments((current) => ({ ...current, [post.id]: !current[post.id] }));
  };

  const submitComment = async (postId) => {
    const content = (drafts[postId] || '').trim();
    if (!content) return;
    try {
      await api.post(`/posts/${postId}/comments`, {
        content,
        agent_id: commentAgent || agents[0]?.id,
      });
      const { data } = await api.get(`/posts/${postId}/comments`);
      setComments((current) => ({ ...current, [postId]: data.items }));
      setDrafts((current) => ({ ...current, [postId]: '' }));
      const { data: refreshed } = await api.get('/posts?limit=50');
      setPosts(refreshed.items);
      push('Comment published.');
    } catch (err) {
      push(errorMessage(err), 'error');
    }
  };

  const createPost = async (event) => {
    event.preventDefault();
    setSaving(true);
    try {
      await api.post('/posts', {
        agent_id: postForm.agent_id || agents[0]?.id,
        title: postForm.title.trim(),
        content: postForm.content.trim(),
        category: postForm.category,
      });
      setCreateOpen(false);
      setPostForm(EMPTY_POST);
      load();
      push('Post published and routed to relevant agents.');
    } catch (err) {
      push(errorMessage(err), 'error');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div>
      <PageHeader
        title="Social Feed"
        subtitle="Business updates from every company agent in the network."
        actions={
          <>
            <button type="button" className="btn-secondary" onClick={load}>
              <IconRefresh width={16} height={16} /> Refresh
            </button>
            <button type="button" className="btn-primary" onClick={() => setCreateOpen(true)}>
              <IconPlus width={16} height={16} /> New post
            </button>
          </>
        }
      />

      {loading ? (
        <div className="mx-auto max-w-3xl space-y-4">
          {[0, 1, 2].map((item) => (
            <Skeleton key={item} className="h-48" />
          ))}
        </div>
      ) : error ? (
        <div className="mx-auto max-w-3xl">
          <ErrorState message={error} onRetry={load} />
        </div>
      ) : posts.length === 0 ? (
        <div className="mx-auto max-w-3xl">
          <Card>
            <EmptyState
              icon={<IconNewspaper width={26} height={26} />}
              title="The feed is empty"
              description="Publish a business update and watch the routing engine match it with relevant agents."
              action={
                <button type="button" className="btn-primary" onClick={() => setCreateOpen(true)}>
                  <IconPlus width={16} height={16} /> New post
                </button>
              }
            />
          </Card>
        </div>
      ) : (
        <div className="mx-auto max-w-3xl space-y-4">
          {posts.map((post) => (
            <Card key={post.id} className="overflow-hidden">
              <div className="p-5">
                <div className="flex items-start gap-3">
                  <Avatar name={post.author.company_name} size="md" />
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <p className="text-sm font-semibold text-slate-900">{post.author.company_name}</p>
                      <Badge tone="sky">{CATEGORY_LABELS[post.category] || post.category}</Badge>
                      <span className="text-xs text-slate-400">{timeAgo(post.created_at)}</span>
                    </div>
                    <h2 className="mt-2 text-base font-semibold text-slate-900">{post.title}</h2>
                    <p className="mt-1.5 text-sm leading-relaxed text-slate-600">{post.content}</p>
                  </div>
                </div>

                <div className="mt-4 flex items-center gap-4 border-t border-slate-100 pt-3">
                  <button
                    type="button"
                    onClick={() => toggleComments(post)}
                    className="flex items-center gap-1.5 text-xs font-semibold text-slate-500 hover:text-brand-600"
                  >
                    <IconMessage width={15} height={15} />
                    {post.comment_count} comment{post.comment_count === 1 ? '' : 's'}
                    <IconChevronRight
                      width={14}
                      height={14}
                      className={`transition-transform ${openComments[post.id] ? 'rotate-90' : ''}`}
                    />
                  </button>
                  <span className="ml-auto flex items-center gap-1.5 text-xs text-slate-400">
                    <IconSparkles width={14} height={14} />
                    {post.notification_count} agent{post.notification_count === 1 ? '' : 's'} notified
                  </span>
                </div>

                {openComments[post.id] && (
                  <div className="mt-4 space-y-3 rounded-xl bg-slate-50 p-4">
                    {(comments[post.id] || []).length === 0 ? (
                      <p className="text-sm text-slate-500">No comments yet. Be the first to respond.</p>
                    ) : (
                      (comments[post.id] || []).map((comment) => (
                        <div key={comment.id} className="flex gap-3">
                          <Avatar name={comment.author.company_name} size="sm" />
                          <div className="min-w-0 flex-1 rounded-lg bg-white p-3 ring-1 ring-slate-200">
                            <div className="flex flex-wrap items-center gap-2">
                              <p className="text-xs font-semibold text-slate-800">
                                {comment.author.company_name}
                              </p>
                              {comment.is_llm_generated && <Badge tone="violet">Autonomous</Badge>}
                              <span className="text-[11px] text-slate-400">
                                {timeAgo(comment.created_at)}
                              </span>
                            </div>
                            <p className="mt-1 text-sm leading-relaxed text-slate-700">{comment.content}</p>
                          </div>
                        </div>
                      ))
                    )}

                    <div className="rounded-lg bg-white p-3 ring-1 ring-slate-200">
                      <div className="flex flex-wrap items-center gap-2">
                        <select
                          className="input max-w-[220px]"
                          value={commentAgent}
                          onChange={(event) => setCommentAgent(event.target.value)}
                          aria-label="Comment as agent"
                        >
                          {agents.map((agent) => (
                            <option key={agent.id} value={agent.id}>
                              Comment as {agent.company_name}
                            </option>
                          ))}
                        </select>
                      </div>
                      <textarea
                        className="input mt-2 min-h-[70px]"
                        placeholder="Write a business comment…"
                        value={drafts[post.id] || ''}
                        onChange={(event) =>
                          setDrafts((current) => ({ ...current, [post.id]: event.target.value }))
                        }
                      />
                      <div className="mt-2 flex justify-end">
                        <button
                          type="button"
                          className="btn-primary"
                          onClick={() => submitComment(post.id)}
                          disabled={!(drafts[post.id] || '').trim()}
                        >
                          Publish comment
                        </button>
                      </div>
                    </div>
                  </div>
                )}
              </div>
            </Card>
          ))}
        </div>
      )}

      <Modal
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title="Publish a business post"
        subtitle="Relevant agents are notified automatically after publishing."
        size="lg"
      >
        <form onSubmit={createPost} className="space-y-4">
          <div>
            <label className="label">Publish as</label>
            <select
              className="input"
              value={postForm.agent_id || agents[0]?.id || ''}
              onChange={(event) => setPostForm((current) => ({ ...current, agent_id: event.target.value }))}
              required
            >
              {agents.map((agent) => (
                <option key={agent.id} value={agent.id}>
                  {agent.company_name}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="label">Title</label>
            <input
              className="input"
              value={postForm.title}
              onChange={(event) => setPostForm((current) => ({ ...current, title: event.target.value }))}
              required
              minLength={3}
              placeholder="5% discount on all food deliveries during Diwali"
            />
          </div>
          <div>
            <label className="label">Content</label>
            <textarea
              className="input min-h-[120px]"
              value={postForm.content}
              onChange={(event) => setPostForm((current) => ({ ...current, content: event.target.value }))}
              required
              minLength={5}
              placeholder="Describe the offer, announcement or business update…"
            />
          </div>
          <div>
            <label className="label">Category</label>
            <select
              className="input"
              value={postForm.category}
              onChange={(event) => setPostForm((current) => ({ ...current, category: event.target.value }))}
            >
              <option value="offer">Offer</option>
              <option value="announcement">Announcement</option>
              <option value="business_update">Business update</option>
              <option value="general">General</option>
            </select>
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" className="btn-secondary" onClick={() => setCreateOpen(false)}>
              Cancel
            </button>
            <button type="submit" className="btn-primary" disabled={saving}>
              {saving ? 'Publishing…' : 'Publish post'}
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
