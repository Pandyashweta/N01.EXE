export interface User {
  id: number;
  email: string;
  full_name: string;
}

export interface Repository {
  id: number;
  name: string;
  url: string;
  commit_hash: string;
  preferred_ref: string;
  status: string;
  baseline_tests_ok: boolean;
}

export interface Job {
  id: number;
  repo_id: number;
  job_type: string;
  status: string;
  message: string;
  created_at: string;
}

export interface TaskRecord {
  id: number;
  task_id: string;
  title: string;
  category: string;
  generated_by: string;
  baseline_failed: boolean;
  regression_passed: boolean;
  mutation_caught: boolean;
  solution_verified: boolean;
  instruction_md: string;
}

export interface EvaluationRecord {
  id: number;
  task_id: string;
  nop_reward: number | null;
  oracle_reward: number | null;
  nop_duration_sec: number;
  oracle_duration_sec: number;
  valid: boolean;
}

export function getToken(): string | null {
  return localStorage.getItem("n01_token");
}

export function setToken(token: string | null): void {
  if (token) localStorage.setItem("n01_token", token);
  else localStorage.removeItem("n01_token");
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(init.headers as Record<string, string> | undefined),
  };

  const res = await fetch(path, { ...init, headers });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail || `Request failed (${res.status})`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  register: (email: string, password: string, full_name: string) =>
    request<{ access_token: string; user: User }>("/api/auth/register", {
      method: "POST",
      body: JSON.stringify({ email, password, full_name }),
    }),
  login: (email: string, password: string) =>
    request<{ access_token: string; user: User }>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  me: () => request<User>("/api/auth/me"),
  listRepos: () => request<Repository[]>("/api/repositories"),
  createRepo: (url: string, preferred_ref: string) =>
    request<Repository>("/api/repositories", {
      method: "POST",
      body: JSON.stringify({ url, preferred_ref }),
    }),
  deleteRepo: (repoId: number) =>
    request<{ status: string }>(`/api/repositories/${repoId}`, { method: "DELETE" }),
  clearRepos: () =>
    request<{ status: string }>("/api/repositories", { method: "DELETE" }),
  triggerAction: (repoId: number, action: string) =>
    request<{ job_id: number; status: string; deduplicated?: boolean }>(`/api/repositories/${repoId}/${action}`, {
      method: "POST",
      headers: { "Idempotency-Key": crypto.randomUUID() },
    }),
  deleteAccount: () => request<{ status: string }>("/api/auth/me", { method: "DELETE" }),
  getAnalysis: (repoId: number) => request<{ available: boolean; data?: any }>(`/api/repositories/${repoId}/analysis`),
  getDiscovery: (repoId: number) => request<{ available: boolean; items: any[] }>(`/api/repositories/${repoId}/discovery`),
  getTasks: (repoId: number) => request<TaskRecord[]>(`/api/repositories/${repoId}/tasks`),
  getEvaluations: (repoId: number) => request<EvaluationRecord[]>(`/api/repositories/${repoId}/evaluations`),
  getReports: (repoId: number) => request<{ available: boolean; report?: any }>(`/api/repositories/${repoId}/reports`),
  listJobs: () => request<Job[]>("/api/jobs"),
  chat: (repoId: number | null, message: string) => {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 45000);
    return request<{ reply: string; model: string }>("/api/chat", {
      method: "POST",
      body: JSON.stringify({ repo_id: repoId, message }),
      signal: controller.signal,
    }).finally(() => clearTimeout(timer));
  },
  getSettings: () => request<any>("/api/settings"),
  updateSettings: (payload: any) =>
    request<{ status: string }>("/api/settings", { method: "PUT", body: JSON.stringify(payload) }),
  downloadTaskZip: async (taskRecordId: number, taskId: string) => {
    const res = await fetch(`/api/downloads/tasks/${taskRecordId}`);
    if (!res.ok) throw new Error("Download failed");
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${taskId}.zip`;
    a.click();
    URL.revokeObjectURL(url);
  },
};
