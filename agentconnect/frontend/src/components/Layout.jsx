import { useEffect, useState } from 'react';
import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext.jsx';
import api from '../api/client.js';
import { Avatar } from './ui.jsx';
import {
  IconGrid,
  IconUsers,
  IconNewspaper,
  IconBell,
  IconChart,
  IconLogout,
  IconMenu,
  IconX,
  IconSparkles,
} from './icons.jsx';

const NAV = [
  { to: '/', label: 'Overview', icon: IconGrid, end: true },
  { to: '/agents', label: 'Agents', icon: IconUsers },
  { to: '/feed', label: 'Social Feed', icon: IconNewspaper },
  { to: '/notifications', label: 'Notifications', icon: IconBell },
  { to: '/analytics', label: 'Analytics', icon: IconChart },
];

export default function Layout() {
  const [open, setOpen] = useState(false);
  const [health, setHealth] = useState(null);
  const { admin, logout } = useAuth();
  const navigate = useNavigate();

  useEffect(() => {
    api
      .get('/health')
      .then((response) => setHealth(response.data))
      .catch(() => setHealth(null));
  }, []);

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  const aiLabel = health
    ? health.llm_provider === 'mock'
      ? 'Mock AI mode'
      : `${health.llm_provider} mode`
    : 'Connecting…';

  return (
    <div className="min-h-screen lg:flex">
      <aside
        className={`fixed inset-y-0 left-0 z-40 flex w-64 transform flex-col bg-slate-950 transition-transform duration-200 lg:static lg:translate-x-0 ${
          open ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="flex h-16 items-center gap-3 border-b border-white/10 px-5">
          <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-brand-500 to-violet-500 text-white shadow-lg shadow-brand-900/40">
            <IconSparkles width={20} height={20} />
          </span>
          <div>
            <p className="text-sm font-semibold tracking-tight text-white">AgentConnect</p>
            <p className="text-[11px] text-slate-400">AI agent network</p>
          </div>
          <button
            type="button"
            className="ml-auto text-slate-400 hover:text-white lg:hidden"
            onClick={() => setOpen(false)}
            aria-label="Close menu"
          >
            <IconX />
          </button>
        </div>

        <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-4">
          {NAV.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              onClick={() => setOpen(false)}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition ${
                  isActive
                    ? 'bg-white/10 text-white'
                    : 'text-slate-400 hover:bg-white/5 hover:text-slate-100'
                }`
              }
            >
              <item.icon width={18} height={18} />
              {item.label}
            </NavLink>
          ))}
        </nav>

        <div className="border-t border-white/10 p-4">
          <div className="rounded-xl bg-white/5 p-3">
            <div className="flex items-center gap-2">
              <span className="h-2 w-2 rounded-full bg-emerald-400" />
              <p className="text-xs font-semibold text-slate-200">{aiLabel}</p>
            </div>
            <p className="mt-1 text-[11px] leading-relaxed text-slate-500">
              {health ? `Embeddings: ${health.embedding_provider}` : 'Checking backend status…'}
            </p>
          </div>
          <div className="mt-4 flex items-center gap-3">
            <Avatar name={admin?.email || 'Admin'} size="sm" />
            <div className="min-w-0 flex-1">
              <p className="truncate text-xs font-semibold text-white">{admin?.email || 'Administrator'}</p>
              <p className="text-[11px] text-slate-500">{admin?.role || 'admin'}</p>
            </div>
            <button
              type="button"
              onClick={handleLogout}
              className="rounded-lg p-2 text-slate-400 transition hover:bg-white/10 hover:text-white"
              title="Sign out"
            >
              <IconLogout />
            </button>
          </div>
        </div>
      </aside>

      {open && (
        <div
          className="fixed inset-0 z-30 bg-slate-950/50 backdrop-blur-sm lg:hidden"
          onClick={() => setOpen(false)}
        />
      )}

      <div className="min-w-0 flex-1">
        <header className="sticky top-0 z-20 flex h-16 items-center gap-3 border-b border-slate-200 bg-white/90 px-4 backdrop-blur lg:px-8">
          <button
            type="button"
            className="rounded-lg border border-slate-200 p-2 text-slate-600 lg:hidden"
            onClick={() => setOpen(true)}
            aria-label="Open menu"
          >
            <IconMenu />
          </button>
          <div className="hidden items-center gap-2 text-sm text-slate-500 sm:flex">
            <span className="h-2 w-2 rounded-full bg-emerald-500" />
            B2B agent network
          </div>
          <div className="ml-auto flex items-center gap-2">
            <span className="hidden items-center gap-1.5 rounded-full bg-emerald-50 px-3 py-1 text-[11px] font-semibold text-emerald-700 ring-1 ring-inset ring-emerald-200 md:inline-flex">
              <IconZapSmall /> Routing engine online
            </span>
          </div>
        </header>
        <main className="mx-auto w-full max-w-7xl px-4 py-6 lg:px-8 lg:py-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}

function IconZapSmall() {
  return (
    <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
      <path d="M13 2 3 14h9l-1 8 10-12h-9l1-8Z" strokeLinejoin="round" />
    </svg>
  );
}
