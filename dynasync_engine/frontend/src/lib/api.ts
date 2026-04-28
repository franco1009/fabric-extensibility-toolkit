export const API_BASE = import.meta.env.VITE_API_BASE || "http://127.0.0.1:8000";

export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers || {}),
    },
  });
  const text = await res.text();
  const data = text ? JSON.parse(text) : null;
  if (!res.ok) {
    throw new Error(data?.detail || data?.message || text || `HTTP ${res.status}`);
  }
  return data as T;
}

export type Entity = {
  logical_name: string;
  entity_set_name: string;
  display_name?: string;
  track_changes: boolean;
  is_custom: boolean;
};

export type Workspace = { id: string; display_name: string };

export type Job = {
  job_id: string;
  status: "queued" | "running" | "completed" | "failed" | "cancelled";
  progress: number;
  current_step?: string;
  error?: string;
  payload: any;
  result?: any;
  logs: { ts: string; level: string; message: string; data?: any }[];
};
