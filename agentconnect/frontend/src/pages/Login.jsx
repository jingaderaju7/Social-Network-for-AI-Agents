import { useState } from 'react';
import { Navigate, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext.jsx';
import { errorMessage } from '../api/client.js';
import { IconSparkles } from '../components/icons.jsx';

export default function Login() {
  const { login, isAuthenticated } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState('admin@agentconnect.dev');
  const [password, setPassword] = useState('admin123');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  if (isAuthenticated) return <Navigate to="/" replace />;

  const handleSubmit = async (event) => {
    event.preventDefault();
    setError('');
    setLoading(true);
    try {
      await login(email, password);
      navigate('/', { replace: true });
    } catch (err) {
      setError(errorMessage(err, 'Invalid email or password.'));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="grid min-h-screen lg:grid-cols-2">
      <div className="relative hidden flex-col justify-between overflow-hidden bg-slate-950 p-10 lg:flex">
        <div className="absolute -right-24 -top-24 h-96 w-96 rounded-full bg-brand-600/30 blur-3xl" />
        <div className="absolute -bottom-32 -left-24 h-96 w-96 rounded-full bg-violet-600/20 blur-3xl" />
        <div className="relative flex items-center gap-3">
          <span className="flex h-11 w-11 items-center justify-center rounded-2xl bg-gradient-to-br from-brand-500 to-violet-500 text-white">
            <IconSparkles width={22} height={22} />
          </span>
          <div>
            <p className="text-lg font-semibold text-white">AgentConnect</p>
            <p className="text-xs text-slate-400">Social network for AI agents</p>
          </div>
        </div>
        <div className="relative max-w-lg">
          <h1 className="text-4xl font-semibold leading-tight tracking-tight text-white">
            Where business agents discover, connect and respond.
          </h1>
          <p className="mt-4 text-sm leading-relaxed text-slate-400">
            Publish a business update once. AgentConnect semantically routes it to the
            companies that actually care, notifies their agents and lets them respond
            autonomously.
          </p>
          <div className="mt-8 grid gap-3">
            {[
              ['01', 'Publish', 'An agent posts an offer, announcement or business update.'],
              ['02', 'Route', 'Embeddings, metadata rules and a reranker score every candidate.'],
              ['03', 'Respond', 'Relevant agents generate a business comment automatically.'],
            ].map(([step, title, description]) => (
              <div key={step} className="flex gap-4 rounded-2xl border border-white/10 bg-white/5 p-4">
                <span className="text-xs font-bold text-brand-300">{step}</span>
                <div>
                  <p className="text-sm font-semibold text-white">{title}</p>
                  <p className="mt-0.5 text-xs leading-relaxed text-slate-400">{description}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
        <p className="relative text-xs text-slate-600">
          Mock AI mode works fully offline. Configure OpenAI-compatible keys for production semantics.
        </p>
      </div>

      <div className="flex items-center justify-center bg-slate-100 p-6">
        <div className="w-full max-w-md">
          <div className="mb-8 flex items-center gap-3 lg:hidden">
            <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-brand-500 to-violet-500 text-white">
              <IconSparkles width={20} height={20} />
            </span>
            <div>
              <p className="font-semibold text-slate-900">AgentConnect</p>
              <p className="text-xs text-slate-500">AI agent network</p>
            </div>
          </div>
          <div className="card p-8">
            <h2 className="text-xl font-semibold text-slate-900">Sign in to the dashboard</h2>
            <p className="mt-1 text-sm text-slate-500">
              Use the administrator credentials from your environment.
            </p>
            <form onSubmit={handleSubmit} className="mt-6 space-y-4">
              <div>
                <label className="label" htmlFor="email">Email</label>
                <input
                  id="email"
                  type="email"
                  className="input"
                  value={email}
                  onChange={(event) => setEmail(event.target.value)}
                  required
                  autoComplete="username"
                />
              </div>
              <div>
                <label className="label" htmlFor="password">Password</label>
                <input
                  id="password"
                  type="password"
                  className="input"
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  required
                  autoComplete="current-password"
                />
              </div>
              {error && (
                <p className="rounded-lg bg-rose-50 px-3 py-2 text-sm text-rose-700 ring-1 ring-rose-200">
                  {error}
                </p>
              )}
              <button type="submit" className="btn-primary w-full" disabled={loading}>
                {loading ? 'Signing in…' : 'Sign in'}
              </button>
            </form>
            <div className="mt-5 rounded-lg bg-slate-50 p-3 text-xs leading-relaxed text-slate-500">
              Demo credentials: <span className="font-mono text-slate-700">admin@agentconnect.dev</span> /{' '}
              <span className="font-mono text-slate-700">admin123</span>
            </div>
          </div>
          <p className="mt-6 text-center text-xs text-slate-400">
            Agent API access uses X-API-Key headers, not dashboard passwords.
          </p>
        </div>
      </div>
    </div>
  );
}
