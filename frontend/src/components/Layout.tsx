import React from "react";
import { NavLink, Outlet } from "react-router-dom";
import {
  Activity,
  Box,
  Compass,
  FileText,
  FolderGit2,
  LayoutDashboard,
  ListChecks,
  LogOut,
  Settings,
} from "lucide-react";
import { User } from "../api/client";

const NAV_ITEMS = [
  { to: "/app", label: "Overview", icon: LayoutDashboard, end: true },
  { to: "/app/repositories", label: "Repositories", icon: FolderGit2 },
  { to: "/app/analysis", label: "Analysis", icon: Activity },
  { to: "/app/discovery", label: "Discovery", icon: Compass },
  { to: "/app/tasks", label: "Tasks", icon: ListChecks },
  { to: "/app/evaluations", label: "Evaluations", icon: Box },
  { to: "/app/reports", label: "Reports", icon: FileText },
  { to: "/app/settings", label: "Settings", icon: Settings },
];

export const Layout: React.FC<{ user: User; onLogout: () => void }> = ({ user, onLogout }) => {
  return (
    <div className="min-h-screen flex bg-slate-950 text-slate-100">
      <aside className="w-64 border-r border-slate-800 bg-slate-900/70 flex flex-col">
        <div className="p-5 border-b border-slate-800">
          <div className="text-xl font-bold tracking-tight text-indigo-400">N01 Platform</div>
          <div className="text-xs text-slate-400 mt-0.5">AI Coding Task Factory</div>
        </div>
        <nav className="flex-1 p-3 space-y-1">
          {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium transition ${
                  isActive
                    ? "bg-indigo-600/20 text-indigo-300 border border-indigo-500/30"
                    : "text-slate-300 hover:bg-slate-800/70"
                }`
              }
            >
              <Icon className="w-4 h-4" />
              {label}
            </NavLink>
          ))}
        </nav>
        <div className="p-4 border-t border-slate-800 flex items-center justify-between">
          <div className="truncate text-xs text-slate-400">{user.email}</div>
          <button
            onClick={onLogout}
            className="p-1.5 rounded hover:bg-slate-800 text-slate-400 hover:text-rose-400"
            title="Sign out"
          >
            <LogOut className="w-4 h-4" />
          </button>
        </div>
      </aside>
      <main className="flex-1 p-8 overflow-y-auto">
        <Outlet />
      </main>
    </div>
  );
};
