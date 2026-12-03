import React, { useEffect, useState } from "react";
import { api, EvaluationRecord, Job, Repository, TaskRecord } from "../api/client";

export const OverviewPage: React.FC<{ repos: Repository[]; jobs: Job[]; refresh: () => void }> = ({
  repos,
  jobs,
  refresh,
}) => (
  <div className="space-y-6">
    <div className="flex items-center justify-between">
      <h1 className="text-2xl font-bold">Workspace Overview</h1>
      <button onClick={refresh} className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs">
        Refresh
      </button>
    </div>
    <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
      <div className="p-5 rounded-xl bg-slate-900 border border-slate-800">
        <div className="text-xs text-slate-400">Registered Repositories</div>
        <div className="text-3xl font-bold mt-1">{repos.length}</div>
      </div>
      <div className="p-5 rounded-xl bg-slate-900 border border-slate-800">
        <div className="text-xs text-slate-400">Background Jobs</div>
        <div className="text-3xl font-bold mt-1">{jobs.length}</div>
      </div>
      <div className="p-5 rounded-xl bg-slate-900 border border-slate-800">
        <div className="text-xs text-slate-400">Validated Repositories</div>
        <div className="text-3xl font-bold mt-1 text-emerald-400">
          {repos.filter((r) => r.status === "validated").length}
        </div>
      </div>
    </div>
    <div className="rounded-xl bg-slate-900 border border-slate-800 p-5">
      <h2 className="text-sm font-semibold mb-3 text-slate-300">Recent Worker Jobs</h2>
      {jobs.length === 0 ? (
        <p className="text-sm text-slate-500">No jobs executed yet. Submit a repository to begin.</p>
      ) : (
        <div className="space-y-2">
          {jobs.slice(0, 10).map((j) => (
            <div key={j.id} className="flex items-center justify-between text-xs p-2.5 rounded bg-slate-950 border border-slate-800">
              <div>
                <span className="font-semibold text-indigo-300 uppercase">{j.job_type}</span>
                <span className="text-slate-400 ml-2">Repo #{j.repo_id}</span>
                <span className="text-slate-300 ml-3">{j.message}</span>
                {j.created_at && (
                  <span className="text-slate-500 ml-3">
                    {new Date(j.created_at).toLocaleString()}
                  </span>
                )}
              </div>
              <span
                className={`px-2 py-0.5 rounded font-medium ${
                  j.status === "completed"
                    ? "bg-emerald-950 text-emerald-300"
                    : j.status === "failed"
                    ? "bg-rose-950 text-rose-300"
                    : "bg-amber-950 text-amber-300"
                }`}
              >
                {j.status}
              </span>
            </div>
          ))}
        </div>
      )}
    </div>
  </div>
);

export const RepositoriesPage: React.FC<{
  repos: Repository[];
  selectedRepoId: number | null;
  setSelectedRepoId: (id: number) => void;
  refresh: () => void;
}> = ({ repos, selectedRepoId, setSelectedRepoId, refresh }) => {
  const [url, setUrl] = useState("https://github.com/colinhacks/zod");
  const [ref, setRef] = useState("v4.5.4");
  const [msg, setMsg] = useState("");
  const [busyAction, setBusyAction] = useState<string | null>(null);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg("");
    try {
      const created = await api.createRepo(url, ref);
      setSelectedRepoId(created.id);
      setMsg(`Registered ${created.name}`);
      refresh();
    } catch (err: any) {
      setMsg(err.message);
    }
  };

  const runAction = async (id: number, action: string) => {
    const key = `${id}:${action}`;
    if (busyAction === key) return;
    setBusyAction(key);
    setMsg("");
    try {
      const res = await api.triggerAction(id, action);
      setMsg(`Queued ${action} (Job #${res.job_id})`);
      refresh();
    } catch (err: any) {
      setMsg(err.message);
    } finally {
      setBusyAction(null);
    }
  };

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Repositories</h1>
      <form onSubmit={submit} className="p-5 rounded-xl bg-slate-900 border border-slate-800 flex flex-wrap gap-3 items-end">
        <div className="flex-1 min-w-[260px]">
          <label className="block text-xs text-slate-400 mb-1">GitHub Repository URL</label>
          <input
            value={url}
            onChange={(e) => setUrl(e.target.value)}
            className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-sm"
            required
          />
        </div>
        <div className="w-48">
          <label className="block text-xs text-slate-400 mb-1">Tag or Commit Hash</label>
          <input
            value={ref}
            onChange={(e) => setRef(e.target.value)}
            className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-sm"
          />
        </div>
        <button className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-sm font-medium">
          Add Repository
        </button>
      </form>
      {msg && <div className="text-xs text-indigo-300">{msg}</div>}

      <div className="space-y-3">
        {repos.map((r) => (
          <div
            key={r.id}
            onClick={() => setSelectedRepoId(r.id)}
            className={`p-4 rounded-xl border cursor-pointer transition ${
              selectedRepoId === r.id ? "bg-slate-900 border-indigo-500" : "bg-slate-900/60 border-slate-800"
            }`}
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <div className="font-semibold">{r.name} <span className="text-xs text-slate-400">({r.preferred_ref})</span></div>
                <div className="text-xs text-slate-400">{r.url}</div>
                {r.commit_hash && <div className="text-xs font-mono text-emerald-400 mt-1">Commit: {r.commit_hash}</div>}
              </div>
              <div className="flex flex-wrap gap-2">
                {["clone", "analyze", "discover", "generate", "validate", "cleanup"].map((act) => (
                  <button
                    key={act}
                    disabled={busyAction === `${r.id}:${act}`}
                    onClick={(e) => {
                      e.stopPropagation();
                      runAction(r.id, act);
                    }}
                    className="px-2.5 py-1 rounded bg-slate-800 hover:bg-indigo-600 text-xs capitalize disabled:opacity-50"
                  >
                    {act}
                  </button>
                ))}
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};

export const AnalysisPage: React.FC<{ repoId: number | null }> = ({ repoId }) => {
  const [data, setData] = useState<any>(null);
  useEffect(() => {
    if (repoId) api.getAnalysis(repoId).then((r) => setData(r.available ? r.data : null)).catch(() => {});
  }, [repoId]);

  if (!repoId) return <p className="text-sm text-slate-400">Select a repository first.</p>;
  if (!data) return <p className="text-sm text-slate-400">No analysis available yet. Run "analyze" on the Repositories page.</p>;

  return (
    <div className="space-y-5">
      <h1 className="text-2xl font-bold">Repository Analysis</h1>
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <div className="p-4 rounded-xl bg-slate-900 border border-slate-800">
          <div className="text-xs text-slate-400">Source Files</div>
          <div className="text-2xl font-bold">{data.source_files_count}</div>
        </div>
        <div className="p-4 rounded-xl bg-slate-900 border border-slate-800">
          <div className="text-xs text-slate-400">Test Files</div>
          <div className="text-2xl font-bold">{data.test_files_count}</div>
        </div>
        <div className="p-4 rounded-xl bg-slate-900 border border-slate-800">
          <div className="text-xs text-slate-400">Packages</div>
          <div className="text-2xl font-bold">{data.workspace_packages?.length || 0}</div>
        </div>
        <div className="p-4 rounded-xl bg-slate-900 border border-slate-800">
          <div className="text-xs text-slate-400">Exports Sampled</div>
          <div className="text-2xl font-bold">{data.public_exports?.length || 0}</div>
        </div>
      </div>
      <div className="p-5 rounded-xl bg-slate-900 border border-slate-800">
        <h2 className="text-sm font-semibold mb-2">Architectural Patterns</h2>
        <ul className="list-disc pl-5 text-sm text-slate-300 space-y-1">
          {(data.architectural_patterns || []).map((p: string, i: number) => (
            <li key={i}>{p}</li>
          ))}
        </ul>
      </div>
    </div>
  );
};

export const DiscoveryPage: React.FC<{ repoId: number | null }> = ({ repoId }) => {
  const [items, setItems] = useState<any[]>([]);
  useEffect(() => {
    if (repoId) api.getDiscovery(repoId).then((r) => setItems(r.items || [])).catch(() => {});
  }, [repoId]);

  if (!repoId) return <p className="text-sm text-slate-400">Select a repository first.</p>;
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold">Feature Discovery</h1>
      {items.length === 0 ? (
        <p className="text-sm text-slate-400">No feature opportunities discovered yet.</p>
      ) : (
        <div className="grid gap-4">
          {items.map((item) => (
            <div key={item.id} className="p-4 rounded-xl bg-slate-900 border border-slate-800">
              <div className="flex items-center justify-between">
                <h3 className="font-semibold text-indigo-300">{item.title}</h3>
                <span className="text-xs px-2 py-0.5 rounded bg-slate-800">{item.category}</span>
              </div>
              <p className="text-sm text-slate-300 mt-1">{item.rationale}</p>
              <div className="text-xs text-slate-400 mt-2">
                Feasibility: {item.feasibility_score} | Novelty: {item.novelty_score}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

export const TasksPage: React.FC<{ repoId: number | null }> = ({ repoId }) => {
  const [tasks, setTasks] = useState<TaskRecord[]>([]);
  useEffect(() => {
    if (repoId) api.getTasks(repoId).then(setTasks).catch(() => {});
  }, [repoId]);

  if (!repoId) return <p className="text-sm text-slate-400">Select a repository first.</p>;
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold">Generated Harbor Tasks</h1>
      {tasks.length === 0 ? (
        <p className="text-sm text-slate-400">No tasks generated yet.</p>
      ) : (
        <div className="space-y-3">
          {tasks.map((t) => (
            <div key={t.id} className="p-4 rounded-xl bg-slate-900 border border-slate-800 flex items-center justify-between">
              <div>
                <div className="font-semibold">{t.task_id}: {t.title}</div>
                <div className="text-xs text-slate-400 mt-1">
                  Category: {t.category} | Model: {t.generated_by} | Mutation Caught: {String(t.mutation_caught)}
                </div>
              </div>
              <button
                onClick={() => api.downloadTaskZip(t.id, t.task_id)}
                className="px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-xs font-medium"
              >
                Download .zip
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

export const EvaluationsPage: React.FC<{ repoId: number | null }> = ({ repoId }) => {
  const [evals, setEvals] = useState<EvaluationRecord[]>([]);
  useEffect(() => {
    if (repoId) api.getEvaluations(repoId).then(setEvals).catch(() => {});
  }, [repoId]);

  if (!repoId) return <p className="text-sm text-slate-400">Select a repository first.</p>;
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold">Harbor Evaluations (NOP & Oracle)</h1>
      {evals.length === 0 ? (
        <p className="text-sm text-slate-400">No evaluations executed yet.</p>
      ) : (
        <table className="w-full text-sm text-left bg-slate-900 border border-slate-800 rounded-xl overflow-hidden">
          <thead className="bg-slate-800/70 text-xs text-slate-300">
            <tr>
              <th className="p-3">Task</th>
              <th className="p-3">NOP Reward</th>
              <th className="p-3">Oracle Reward</th>
              <th className="p-3">Status</th>
            </tr>
          </thead>
          <tbody>
            {evals.map((e) => (
              <tr key={e.id} className="border-t border-slate-800">
                <td className="p-3 font-mono">{e.task_id}</td>
                <td className="p-3">{e.nop_reward ?? "null"} ({e.nop_duration_sec}s)</td>
                <td className="p-3">{e.oracle_reward ?? "null"} ({e.oracle_duration_sec}s)</td>
                <td className="p-3">
                  <span className={e.valid ? "text-emerald-400 font-semibold" : "text-rose-400"}>
                    {e.valid ? "VALID" : "FAILED"}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
};

export const ReportsPage: React.FC<{ repoId: number | null }> = ({ repoId }) => {
  const [report, setReport] = useState<any>(null);
  useEffect(() => {
    if (repoId) api.getReports(repoId).then((r) => setReport(r.available ? r.report : null)).catch(() => {});
  }, [repoId]);

  if (!repoId) return <p className="text-sm text-slate-400">Select a repository first.</p>;
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold">Pipeline Reports</h1>
      {!report ? (
        <p className="text-sm text-slate-400">No pipeline report generated yet.</p>
      ) : (
        <pre className="p-4 rounded-xl bg-slate-900 border border-slate-800 text-xs overflow-auto max-h-[540px]">
          {JSON.stringify(report, null, 2)}
        </pre>
      )}
    </div>
  );
};

export const SettingsPage: React.FC = () => {
  const [cfg, setCfg] = useState<any>(null);
  const [msg, setMsg] = useState("");
  useEffect(() => {
    api.getSettings().then(setCfg).catch(() => {});
  }, []);

  if (!cfg) return <p className="text-sm text-slate-400">Loading settings...</p>;

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    await api.updateSettings(cfg);
    setMsg("Settings saved.");
  };

  return (
    <div className="space-y-5 max-w-xl">
      <h1 className="text-2xl font-bold">AI & Workspace Settings</h1>
      <form onSubmit={save} className="space-y-4 p-5 rounded-xl bg-slate-900 border border-slate-800">
        <div>
          <label className="block text-xs text-slate-400 mb-1">AI Provider</label>
          <select
            value={cfg.ai_provider}
            onChange={(e) => setCfg({ ...cfg, ai_provider: e.target.value })}
            className="w-full px-3 py-2 rounded bg-slate-950 border border-slate-700 text-sm"
          >
            <option value="ollama">Local Ollama (Zero-Cost)</option>
            <option value="hosted">Hosted OpenAI-Compatible (Production)</option>
          </select>
        </div>
        <div>
          <label className="block text-xs text-slate-400 mb-1">Model</label>
          <input
            value={cfg.ai_model}
            onChange={(e) => setCfg({ ...cfg, ai_model: e.target.value })}
            className="w-full px-3 py-2 rounded bg-slate-950 border border-slate-700 text-sm"
          />
        </div>
        <div>
          <label className="block text-xs text-slate-400 mb-1">Ollama Base URL</label>
          <input
            value={cfg.ollama_base_url}
            onChange={(e) => setCfg({ ...cfg, ollama_base_url: e.target.value })}
            className="w-full px-3 py-2 rounded bg-slate-950 border border-slate-700 text-sm"
          />
        </div>
        <button className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-sm font-medium">
          Save Settings
        </button>
        {msg && <span className="ml-3 text-xs text-emerald-400">{msg}</span>}
      </form>
      <div className="p-5 rounded-xl bg-rose-950/30 border border-rose-800/60 flex items-center justify-between">
        <div>
          <div className="text-sm font-semibold text-rose-300">Danger Zone</div>
          <div className="text-xs text-slate-400">Permanently delete your account, workspaces, and generated artifacts.</div>
        </div>
        <button
          type="button"
          onClick={async () => {
            if (!window.confirm("Delete your account and all workspaces permanently?")) return;
            await api.deleteAccount();
            localStorage.removeItem("n01_token");
            window.location.href = "/login";
          }}
          className="px-3 py-2 rounded-lg bg-rose-700 hover:bg-rose-600 text-xs font-medium"
        >
          Delete Account
        </button>
      </div>
    </div>
  );
};
