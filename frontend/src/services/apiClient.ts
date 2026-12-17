import { env } from "../config/env";

export interface HealthPayload {
  status: "ok";
  app_name: string;
  tagline: string;
  version: string;
  phase: string;
  deployment_mode: "local" | "server";
}

export interface SystemInfoPayload {
  app_name: string;
  version: string;
  environment: string;
  deployment_mode: "local" | "server";
  inference_provider: "ollama" | "llamacpp";
  inference_device: "cpu" | "gpu";
  inference_threads: number;
  inference_context_length: number;
  inference_gpu_layers: number;
  default_model: string;
  server_token_configured: boolean;
  database_ready: boolean;
  python_version: string;
  platform: string;
}

export interface ProjectItem {
  id: string;
  name: string;
  description: string;
  genre: string;
  status: "active" | "archived";
  created_at: string;
  updated_at: string;
}

export interface ProjectCreateInput {
  name: string;
  description: string;
  genre: string;
}

export type MemoryCategory = "architecture" | "mechanics" | "economy" | "security" | "constraint";

export interface ProjectMemoryItem {
  id: string;
  project_id: string;
  category: MemoryCategory;
  title: string;
  content: string;
  created_at: string;
  updated_at: string;
}

export interface ProjectMemoryCreateInput {
  category: MemoryCategory;
  title: string;
  content: string;
}

export interface SettingsMapPayload {
  settings: Record<string, string>;
}

export class ApiClientError extends Error {
  readonly status: number;
  readonly code: string;

  constructor(message: string, status: number, code = "api_error") {
    super(message);
    this.name = "ApiClientError";
    this.status = status;
    this.code = code;
  }
}

async function requestJson<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const headers = new Headers(options.headers);
  headers.set("Accept", "application/json");
  if (options.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const response = await fetch(`${env.apiBaseUrl}${path}`, {
    ...options,
    headers,
  });

  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    let code = `http_${response.status}`;
    try {
      const body = (await response.json()) as { error?: { message?: string; code?: string } };
      if (body.error?.message) message = body.error.message;
      if (body.error?.code) code = body.error.code;
    } catch {
      // Non-JSON error body; keep fallback status message.
    }
    throw new ApiClientError(message, response.status, code);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}

export const apiClient = {
  getHealth: (signal?: AbortSignal) => requestJson<HealthPayload>("/api/v1/health", { signal }),
  getSystemInfo: (signal?: AbortSignal) =>
    requestJson<SystemInfoPayload>("/api/v1/system/info", { signal }),
  listProjects: (signal?: AbortSignal) =>
    requestJson<ProjectItem[]>("/api/v1/projects", { signal }),
  createProject: (payload: ProjectCreateInput) =>
    requestJson<ProjectItem>("/api/v1/projects", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  deleteProject: (projectId: string) =>
    requestJson<void>(`/api/v1/projects/${projectId}`, { method: "DELETE" }),
  listProjectMemories: (projectId: string, signal?: AbortSignal) =>
    requestJson<ProjectMemoryItem[]>(`/api/v1/projects/${projectId}/memories`, { signal }),
  createProjectMemory: (projectId: string, payload: ProjectMemoryCreateInput) =>
    requestJson<ProjectMemoryItem>(`/api/v1/projects/${projectId}/memories`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  deleteProjectMemory: (projectId: string, memoryId: string) =>
    requestJson<void>(`/api/v1/projects/${projectId}/memories/${memoryId}`, {
      method: "DELETE",
    }),
  getSettings: (signal?: AbortSignal) =>
    requestJson<SettingsMapPayload>("/api/v1/settings", { signal }),
  updateSettings: (settings: Record<string, string>) =>
    requestJson<SettingsMapPayload>("/api/v1/settings", {
      method: "PUT",
      body: JSON.stringify({ settings }),
    }),
};
