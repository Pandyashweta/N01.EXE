import React, { useCallback, useEffect, useState } from "react";
import { api, EvaluationRecord, Job, Repository, TaskRecord } from "../api/client";

type ReportTab = "all" | "analysis" | "discovery" | "tasks" | "evaluations" | "json";

const ACCENT_PRESETS = [
  "#e0f2fe",
  "#d5ffdd",
  "#7df9ff",
  "#ffd166",
  "#ff6b9d",
  "#c77dff",
  "#b8ff57",
  "#ff9f43",
];

export const WorkspacePage: React.FC = () => {
  const [repos, setRepos] = useState<Repository[]>([]);
  const [selectedRepoId, setSelectedRepoId] = useState<number | null>(null);
  const [jobs, setJobs] = useState<Job[]>([]);
  const [accent, setAccent] = useState("#e0f2fe");
  const [showPalette, setShowPalette] = useState(false);
  const [view, setView] = useState<"workspace" | "history">("workspace");

  // Repo Box form
  const [url, setUrl] = useState("");
  const [ref, setRef] = useState("");
  const [repoMsg, setRepoMsg] = useState("");
  const [busy, setBusy] = useState(false);

  // Report Box state
  const [tab, setTab] = useState<ReportTab>("all");
  const [analysis, setAnalysis] = useState<any>(null);
  const [discovery, setDiscovery] = useState<any[]>([]);
  const [tasks, setTasks] = useState<TaskRecord[]>([]);
  const [evals, setEvals] = useState<EvaluationRecord[]>([]);
  const [report, setReport] = useState<any>(null);

  // Chat Box state
  const [messages, setMessages] = useState<{ role: "user" | "assistant"; text: string; model?: string }[]>([
    {
      role: "assistant",
      text: "N01.EXE online. Add a GitHub repository in REPO_BOX.EXE, run the pipeline, and query me about analysis, discovery, or Harbor evaluations.",
      model: "qwen2.5-coder:3b",
    },
  ]);
  const [chatInput, setChatInput] = useState("");
  const [chatBusy, setChatBusy] = useState(false);

  useEffect(() => {
    document.documentElement.style.setProperty("--accent", accent);
    document.documentElement.style.setProperty("--mint", accent);
  }, [accent]);

  const loadRepoData = useCallback(async (repoId: number) => {
    const [an, di, ta, ev, rp] = await Promise.all([
      api.getAnalysis(repoId).catch(() => ({ available: false, data: undefined })),
      api.getDiscovery(repoId).catch(() => ({ available: false, items: [] })),
      api.getTasks(repoId).catch(() => []),
      api.getEvaluations(repoId).catch(() => []),
      api.getReports(repoId).catch(() => ({ available: false, report: undefined })),
    ]);
    setAnalysis(an.available ? an.data : null);
    setDiscovery(di.items || []);
    setTasks(ta);
    setEvals(ev);
    setReport(rp.available ? rp.report : null);
  }, []);

  const refresh = useCallback(
    async (overrideRepoId?: number) => {
      const [rList, jList] = await Promise.all([api.listRepos(), api.listJobs()]);
      setRepos(rList);
      setJobs(jList);
      const activeId = overrideRepoId ?? selectedRepoId;
      if (activeId !== null) {
        setSelectedRepoId(activeId);
        await loadRepoData(activeId);
      }
    },
    [loadRepoData, selectedRepoId]
  );

  useEffect(() => {
    refresh().catch(() => {});
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Auto-poll every 3s while any job is queued or running
  useEffect(() => {
    const hasActive = jobs.some((j) => j.status === "queued" || j.status === "running");
    if (!hasActive) return;
    const timer = setInterval(() => {
      refresh().catch(() => {});
    }, 3000);
    return () => clearInterval(timer);
  }, [jobs, refresh]);

  const handleAddAndRun = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setRepoMsg("");
    try {
      const created = await api.createRepo(url, ref);
      setSelectedRepoId(created.id);
      const job = await api.triggerAction(created.id, "run_all");
      setUrl("");
      setRef("");
      setRepoMsg(`QUEUED JOB #${job.job_id} FOR ${created.name.toUpperCase()}`);
      await refresh(created.id);
    } catch (err: any) {
      setRepoMsg(err.message || "FAILED TO START PIPELINE");
    } finally {
      setBusy(false);
    }
  };

  const handleAction = async (action: string) => {
    if (!selectedRepoId) return;
    setBusy(true);
    setRepoMsg("");
    try {
      const res = await api.triggerAction(selectedRepoId, action);
      setRepoMsg(`STARTED ${action.toUpperCase()} (JOB #${res.job_id})`);
      await refresh(selectedRepoId);
    } catch (err: any) {
      setRepoMsg(err.message || "ACTION FAILED");
    } finally {
      setBusy(false);
    }
  };

  const handleDeleteRepo = async (id: number) => {
    await api.deleteRepo(id);
    if (selectedRepoId === id) {
      setSelectedRepoId(null);
      setAnalysis(null);
      setDiscovery([]);
      setTasks([]);
      setEvals([]);
      setReport(null);
    }
    await refresh();
  };

  const handleChat = async (e: React.FormEvent) => {
    e.preventDefault();
    const q = chatInput.trim();
    if (!q || chatBusy) return;
    setChatInput("");
    setMessages((prev) => [...prev, { role: "user", text: q }]);
    setChatBusy(true);
    try {
      const res = await api.chat(selectedRepoId, q);
      setMessages((prev) => [...prev, { role: "assistant", text: res.reply, model: res.model }]);
    } catch (err: any) {
      setMessages((prev) => [...prev, { role: "assistant", text: err.message || "CHAT ERROR" }]);
    } finally {
      setChatBusy(false);
    }
  };

  const latestJob = selectedRepoId !== null ? jobs.find((j) => j.repo_id === selectedRepoId) : undefined;

  return (
    <div className="min-h-screen lg:h-screen lg:overflow-hidden flex flex-col bg-[var(--bg)] text-[var(--mint)] px-4 md:px-8">
      {/* STICKY NAVBAR */}
      <header className="shrink-0 w-full max-w-[1240px] mx-auto h-14 flex items-center justify-between border-b border-[var(--border)] bg-[var(--bg)]">
        <div className="flex items-center gap-4">
          <h3 className="preset-h3 text-[var(--mint)]">N01.EXE</h3>
        </div>

        <div className="flex items-center gap-3 relative">
          <button
            onClick={() => setView((v) => (v === "history" ? "workspace" : "history"))}
            className={`px-3 py-1.5 border preset-ui ${
              view === "history"
                ? "bg-[var(--accent)] text-[var(--on-accent)] border-[var(--accent)]"
                : "bg-[var(--surface)] text-[var(--mint)] border-[var(--border)] hover:border-[var(--mint)]"
            }`}
          >
            {view === "history" ? "WORKSPACE" : `HISTORY (${repos.length})`}
          </button>
          <button
            onClick={() => setShowPalette((s) => !s)}
            className="flex items-center gap-2 px-3 py-1.5 border border-[var(--border)] hover:border-[var(--mint)] bg-[var(--surface)] preset-ui"
          >
            <span className="w-3 h-3 border border-[var(--mint)]" style={{ backgroundColor: accent }} />
            Color
          </button>
          {showPalette && (
            <div className="absolute right-0 top-12 w-56 bg-[var(--surface)] border border-[var(--border)] p-3 z-50">
              <div className="preset-micro text-[var(--sage)] mb-2">ACCENT PRESETS</div>
              <div className="grid grid-cols-4 gap-2">
                {ACCENT_PRESETS.map((c) => (
                  <button
                    key={c}
                    onClick={() => {
                      setAccent(c);
                      setShowPalette(false);
                    }}
                    className="h-6 border border-[var(--border)] hover:border-white"
                    style={{ backgroundColor: c }}
                  />
                ))}
              </div>
            </div>
          )}
          <button
            onClick={() => {
              setUrl("");
              setRef("");
              setRepoMsg("");
              setSelectedRepoId(null);
              setAnalysis(null);
              setDiscovery([]);
              setTasks([]);
              setEvals([]);
              setReport(null);
              refresh();
            }}
            className="px-4 py-1.5 bg-[var(--accent)] text-[var(--on-accent)] border border-[var(--accent)] hover:brightness-110 preset-ui"
          >
            REFRESH ↻
          </button>
        </div>
      </header>

      {/* MAIN VIEW: HISTORY PAGE OR 3-BOX WORKSPACE */}
      {view === "history" ? (
        <main className="flex-1 min-h-0 w-full max-w-[1240px] mx-auto py-4 flex flex-col">
          <section className="flex-1 min-h-0 bg-[var(--surface)] border border-[var(--border)] flex flex-col">
            <div className="shrink-0 border-b border-[var(--border)] px-3.5 py-2 flex items-center justify-between preset-micro">
              <span className="text-[var(--mint)]">HISTORY.EXE — SAVED_REPOSITORIES</span>
              <div className="flex items-center gap-3">
                <span className="text-[var(--amber)]">{repos.length} TOTAL</span>
                {repos.length > 0 && (
                  <button
                    onClick={async () => {
                      await api.clearRepos();
                      setSelectedRepoId(null);
                      setAnalysis(null);
                      setDiscovery([]);
                      setTasks([]);
                      setEvals([]);
                      setReport(null);
                      await refresh();
                    }}
                    className="px-2.5 py-0.5 bg-[var(--bg)] border border-rose-700 hover:border-rose-400 text-rose-300 preset-micro"
                  >
                    CLEAR ALL
                  </button>
                )}
              </div>
            </div>
            <div className="p-4 flex-1 min-h-0 overflow-y-auto space-y-2">
              {repos.length === 0 ? (
                <p className="preset-ui text-[var(--sage)]">No repositories in history yet.</p>
              ) : (
                repos.map((r) => (
                  <div
                    key={r.id}
                    className={`p-3 bg-[var(--bg)] border flex flex-wrap items-center justify-between gap-3 preset-mono ${
                      selectedRepoId === r.id ? "border-[var(--mint)]" : "border-[var(--border)]"
                    }`}
                  >
                    <div className="min-w-0">
                      <div className="text-[var(--mint)] truncate">
                        #{r.id} {r.name} ({r.preferred_ref || "HEAD"})
                      </div>
                      <div className="text-[var(--sage)] truncate">{r.url}</div>
                    </div>
                    <div className="flex items-center gap-2 shrink-0">
                      <span className="text-[var(--amber)] uppercase mr-2">{r.status}</span>
                      <button
                        onClick={() => {
                          setSelectedRepoId(r.id);
                          loadRepoData(r.id);
                          setView("workspace");
                        }}
                        className="px-3 py-1 bg-[var(--accent)] text-[var(--on-accent)] border border-[var(--accent)] hover:brightness-110 preset-micro"
                      >
                        OPEN
                      </button>
                      <button
                        disabled={busy}
                        onClick={() => {
                          setSelectedRepoId(r.id);
                          handleAction("run_all");
                          setView("workspace");
                        }}
                        className="px-3 py-1 bg-[var(--surface)] border border-[var(--border)] hover:border-[var(--mint)] text-[var(--mint)] preset-micro disabled:opacity-50"
                      >
                        RE-RUN
                      </button>
                      <button
                        onClick={() => handleDeleteRepo(r.id)}
                        className="px-2.5 py-1 bg-[var(--surface)] border border-[var(--border)] hover:border-rose-400 text-rose-300 preset-micro"
                      >
                        ×
                      </button>
                    </div>
                  </div>
                ))
              )}
            </div>
          </section>
        </main>
      ) : (
      <main className="flex-1 min-h-0 w-full max-w-[1240px] mx-auto py-4 grid grid-cols-1 lg:grid-cols-12 gap-4">
        {/* LEFT COLUMN: REPO BOX + CHAT BOX */}
        <div className="lg:col-span-5 flex flex-col gap-4 min-h-0">
          {/* 01 / REPO BOX */}
          <section className="shrink-0 bg-[var(--surface)] border border-[var(--border)] flex flex-col">
            <div className="bg-[var(--accent)] text-[var(--on-accent)] px-3 py-1.5 flex items-center justify-between preset-micro">
              <span>01 / REPO_BOX.EXE</span>
              <span>[ o_o ]</span>
            </div>
            <div className="p-3 space-y-2.5">
              <form onSubmit={handleAddAndRun} className="space-y-2">
                <div>
                  <label className="block preset-micro text-[var(--sage)] mb-1">GITHUB_URL</label>
                  <div className="flex gap-2">
                    <input
                      value={url}
                      onChange={(e) => setUrl(e.target.value)}
                      placeholder="https://github.com/owner/repo"
                      required
                      className="flex-1 px-2.5 py-1.5 bg-[var(--bg)] border border-[var(--border)] focus:border-[var(--mint)] focus:outline-none preset-mono text-[var(--mint)]"
                    />
                    <button
                      disabled={busy}
                      className="px-3.5 py-1 bg-[var(--accent)] text-[var(--on-accent)] border border-[var(--accent)] hover:brightness-110 preset-ui disabled:opacity-60"
                    >
                      {busy ? "RUNNING..." : "RUN ↗"}
                    </button>
                  </div>
                </div>
              </form>

              {repoMsg && (
                <div className="p-2 bg-[var(--bg)] border border-dashed border-[var(--amber)] preset-mono text-[var(--amber)]">
                  &gt; {repoMsg}
                </div>
              )}
            </div>
          </section>

          {/* 02 / CHAT BOX */}
          <section className="flex-1 min-h-[220px] bg-[var(--surface)] border border-[var(--border)] flex flex-col">
            <div className="shrink-0 border-b border-[var(--border)] px-3 py-1.5 flex items-center justify-between preset-micro">
              <span className="text-[var(--mint)]">02 / CHAT_BOX.EXE</span>
              <span className="text-[var(--amber)]">OLLAMA:3B</span>
            </div>
            <div className="flex-1 min-h-0 overflow-y-auto p-3 space-y-2">
              {messages.map((m, idx) => (
                <div
                  key={idx}
                  className={`p-3 border ${
                    m.role === "user"
                      ? "bg-[var(--bg)] border-[var(--mint)] ml-6 text-[var(--mint)]"
                      : "bg-[var(--bg)] border-dashed border-[var(--border)] mr-4 text-[var(--sage)]"
                  }`}
                >
                  <div className="preset-ui text-[var(--mint)] whitespace-pre-wrap">{m.text}</div>
                  {m.model && <div className="preset-micro text-[var(--amber)] mt-1">[{m.model}]</div>}
                </div>
              ))}
              {chatBusy && (
                <div className="p-3 border border-dashed border-[var(--amber)] mr-4 preset-mono text-[var(--amber)]">
                  Thinking via local Ollama (CPU ~10-25s)...
                </div>
              )}
            </div>
            <form onSubmit={handleChat} className="p-3 border-t border-dashed border-[var(--border)] flex gap-2">
              <input
                value={chatInput}
                onChange={(e) => setChatInput(e.target.value)}
                placeholder="Ask N01 about analysis, discovery, or evaluations..."
                className="flex-1 px-3 py-1.5 bg-[var(--bg)] border border-[var(--border)] focus:border-[var(--mint)] focus:outline-none preset-mono text-[var(--mint)]"
              />
              <button
                disabled={chatBusy}
                className="px-4 py-1 bg-[var(--accent)] text-[var(--on-accent)] border border-[var(--accent)] hover:brightness-110 preset-ui disabled:opacity-50"
              >
                {chatBusy ? "..." : "SEND"}
              </button>
            </form>
          </section>
        </div>

        {/* RIGHT COLUMN: 03 / REPORT BOX */}
        <section className="lg:col-span-7 bg-[var(--surface)] border border-[var(--border)] flex flex-col min-h-0">
          <div className="shrink-0 border-b border-[var(--border)] px-3.5 py-2 flex flex-wrap items-center justify-between gap-2">
            <span className="preset-micro text-[var(--mint)]">03 / REPORT_BOX.EXE</span>
            <div className="flex flex-wrap gap-1">
              {(["all", "analysis", "discovery", "tasks", "evaluations", "json"] as ReportTab[]).map((t) => (
                <button
                  key={t}
                  onClick={() => setTab(t)}
                  className={`px-2.5 py-0.5 border preset-micro uppercase ${
                    tab === t
                      ? "bg-[var(--accent)] text-[var(--on-accent)] border-[var(--accent)]"
                      : "bg-[var(--bg)] text-[var(--sage)] border-[var(--border)] hover:border-[var(--mint)]"
                  }`}
                >
                  {t}
                </button>
              ))}
            </div>
          </div>

          <div className="p-3.5 flex-1 min-h-0 overflow-y-auto space-y-3">
            {latestJob && (
              <div className="p-3 bg-[var(--bg)] border border-dashed border-[var(--border)] flex items-center justify-between preset-mono">
                <div className="truncate">
                  <span className="text-[var(--amber)]">{latestJob.job_type.toUpperCase()}</span>
                  <span className="text-[var(--mint)] ml-3">{latestJob.message}</span>
                </div>
                <span className="inline-flex items-center gap-2 text-[var(--amber)] uppercase">
                  {(latestJob.status === "running" || latestJob.status === "queued") && <span className="status-dot" />}
                  {latestJob.status}
                </span>
              </div>
            )}

            {tab === "all" && (
              <div className="space-y-2.5">
                <div className="p-3 bg-[var(--bg)] border border-[var(--border)] flex items-center justify-between gap-3 preset-mono">
                  <span className="text-[var(--amber)] shrink-0">01 / ANALYSIS</span>
                  <span className="text-[var(--mint)] truncate">
                    {analysis
                      ? `${analysis.source_files_count} source files, ${analysis.test_files_count} test files, ${analysis.workspace_packages?.length || 0} packages (${analysis.package_manager}/${analysis.test_runner})`
                      : "Pending — waiting for repository analysis."}
                  </span>
                </div>
                <div className="p-3 bg-[var(--bg)] border border-[var(--border)] flex items-center justify-between gap-3 preset-mono">
                  <span className="text-[var(--amber)] shrink-0">02 / DISCOVERY</span>
                  <span className="text-[var(--mint)] truncate">
                    {discovery.length > 0
                      ? `${discovery.length} features discovered: ${discovery.map((d) => d.title).join(" | ")}`
                      : "Pending — waiting for Ollama feature discovery."}
                  </span>
                </div>
                <div className="p-3 bg-[var(--bg)] border border-[var(--border)] flex items-center justify-between gap-3 preset-mono">
                  <span className="text-[var(--amber)] shrink-0">03 / TASKS</span>
                  <span className="text-[var(--mint)] truncate">
                    {tasks.length > 0
                      ? `${tasks.length} task packages generated (${tasks.filter((t) => t.solution_verified).length} solution-verified)`
                      : "Pending — waiting for task generation."}
                  </span>
                </div>
                <div className="p-3 bg-[var(--bg)] border border-[var(--border)] flex items-center justify-between gap-3 preset-mono">
                  <span className="text-[var(--amber)] shrink-0">04 / EVALUATIONS</span>
                  <span className="text-[var(--mint)] truncate">
                    {evals.length > 0
                      ? `${evals.filter((e) => e.valid).length}/${evals.length} Harbor evaluations valid (NOP=0.0, Oracle=1.0)`
                      : "Pending — waiting for Harbor validation."}
                  </span>
                </div>
              </div>
            )}

            {tab === "analysis" && (
              <div className="p-4 bg-[var(--bg)] border border-[var(--border)] space-y-3">
                <div className="preset-micro text-[var(--amber)]">01 / REPOSITORY_ANALYSIS</div>
                {!analysis ? (
                  <p className="preset-ui text-[var(--sage)]">No analysis data yet.</p>
                ) : (
                  <>
                    <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                      <div className="p-2 bg-[var(--surface)] border border-[var(--border)]">
                        <div className="preset-micro text-[var(--sage)]">SOURCE_FILES</div>
                        <div className="preset-ui text-2xl">{analysis.source_files_count}</div>
                      </div>
                      <div className="p-2 bg-[var(--surface)] border border-[var(--border)]">
                        <div className="preset-micro text-[var(--sage)]">TEST_FILES</div>
                        <div className="preset-ui text-2xl">{analysis.test_files_count}</div>
                      </div>
                      <div className="p-2 bg-[var(--surface)] border border-[var(--border)]">
                        <div className="preset-micro text-[var(--sage)]">PACKAGES</div>
                        <div className="preset-ui text-2xl">{analysis.workspace_packages?.length || 0}</div>
                      </div>
                      <div className="p-2 bg-[var(--surface)] border border-[var(--border)]">
                        <div className="preset-micro text-[var(--sage)]">EXPORTS</div>
                        <div className="preset-ui text-2xl">{analysis.public_exports?.length || 0}</div>
                      </div>
                    </div>
                    <ul className="space-y-1 pt-2 border-t border-dashed border-[var(--border)] preset-mono text-[var(--sage)]">
                      {(analysis.architectural_patterns || []).map((p: string, i: number) => (
                        <li key={i}>- {p}</li>
                      ))}
                    </ul>
                  </>
                )}
              </div>
            )}

            {tab === "discovery" && (
              <div className="p-4 bg-[var(--bg)] border border-[var(--border)] space-y-3">
                <div className="preset-micro text-[var(--amber)]">02 / FEATURE_DISCOVERY</div>
                {discovery.length === 0 ? (
                  <p className="preset-ui text-[var(--sage)]">No feature opportunities discovered yet.</p>
                ) : (
                  <div className="space-y-2">
                    {discovery.map((d) => (
                      <div key={d.id} className="p-3 bg-[var(--surface)] border border-dashed border-[var(--border)]">
                        <div className="flex justify-between preset-mono text-[var(--mint)]">
                          <span>{d.title}</span>
                          <span className="text-[var(--amber)]">{d.category}</span>
                        </div>
                        <p className="preset-ui text-[var(--sage)] mt-1">{d.rationale}</p>
                        <div className="preset-micro text-[var(--sage)] mt-1">
                          FEASIBILITY={d.feasibility_score} · NOVELTY={d.novelty_score}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {tab === "tasks" && (
              <div className="p-4 bg-[var(--bg)] border border-[var(--border)] space-y-3">
                <div className="preset-micro text-[var(--amber)]">03 / GENERATED_HARBOR_TASKS</div>
                {tasks.length === 0 ? (
                  <p className="preset-ui text-[var(--sage)]">No tasks generated yet.</p>
                ) : (
                  <div className="space-y-2">
                    {tasks.map((t) => (
                      <div
                        key={t.id}
                        className="p-3 bg-[var(--surface)] border border-[var(--border)] flex items-center justify-between gap-3"
                      >
                        <div>
                          <div className="preset-mono text-[var(--mint)]">
                            {t.task_id}: {t.title}
                          </div>
                          <div className="preset-micro text-[var(--sage)] mt-0.5">
                            {t.category} · {t.generated_by} · MUTATION_CAUGHT={String(t.mutation_caught)}
                          </div>
                        </div>
                        <button
                          onClick={() => api.downloadTaskZip(t.id, t.task_id)}
                          className="px-3 py-1 bg-[var(--accent)] text-[var(--on-accent)] border border-[var(--accent)] hover:brightness-110 preset-micro"
                        >
                          DOWNLOAD .ZIP
                        </button>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {tab === "evaluations" && (
              <div className="p-4 bg-[var(--bg)] border border-[var(--border)] space-y-3">
                <div className="preset-micro text-[var(--amber)]">04 / HARBOR_EVALUATIONS (NOP &amp; ORACLE)</div>
                {evals.length === 0 ? (
                  <p className="preset-ui text-[var(--sage)]">No Harbor evaluations executed yet.</p>
                ) : (
                  <table className="w-full preset-mono text-left">
                    <thead className="text-[var(--sage)] border-b border-[var(--border)]">
                      <tr>
                        <th className="py-1.5">TASK</th>
                        <th className="py-1.5">NOP</th>
                        <th className="py-1.5">ORACLE</th>
                        <th className="py-1.5">STATUS</th>
                      </tr>
                    </thead>
                    <tbody>
                      {evals.map((ev) => (
                        <tr key={ev.id} className="border-b border-dashed border-[var(--border)]">
                          <td className="py-1.5 text-[var(--mint)]">{ev.task_id}</td>
                          <td className="py-1.5 text-[var(--sage)]">
                            {ev.nop_reward ?? "null"} ({ev.nop_duration_sec}s)
                          </td>
                          <td className="py-1.5 text-[var(--sage)]">
                            {ev.oracle_reward ?? "null"} ({ev.oracle_duration_sec}s)
                          </td>
                          <td className="py-1.5 text-[var(--amber)]">{ev.valid ? "VALID" : "FAILED"}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
              </div>
            )}

            {tab === "json" && (
              <div className="p-4 bg-[var(--bg)] border border-[var(--border)]">
                <div className="preset-micro text-[var(--amber)] mb-2">PIPELINE_REPORT.JSON</div>
                <pre className="preset-mono text-[var(--sage)] overflow-auto max-h-[450px]">
                  {report ? JSON.stringify(report, null, 2) : "No pipeline report generated yet."}
                </pre>
              </div>
            )}
          </div>
        </section>
      </main>
      )}
    </div>
  );
};
