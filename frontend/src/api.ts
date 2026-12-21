// AI生成
import type {
  ApplyTemplateResponse,
  Catalog,
  CliValidationResponse,
  CloudResource,
  DependencyReport,
  GenerateResponse,
  OptionsPayload,
  Project,
  Template,
  ValidationResponse,
} from "./types";

const API_BASE = (import.meta.env.VITE_API_BASE as string | undefined) ?? "http://127.0.0.1:8765";

let sessionToken = (import.meta.env.VITE_SESSION_TOKEN as string | undefined) ?? "";

export function setSessionToken(token: string): void {
  sessionToken = token.trim();
}

export function hasSessionToken(): boolean {
  return sessionToken.length > 0;
}

export function apiBase(): string {
  return API_BASE;
}

export class ApiError extends Error {
  readonly status: number;
  readonly detail: unknown;

  constructor(status: number, detail: unknown) {
    super(`Request failed (${status})`);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

export function describeApiError(error: unknown): string {
  if (error instanceof ApiError) {
    const detail = error.detail;
    if (typeof detail === "string") return detail;
    if (detail && typeof detail === "object") {
      const record = detail as { detail?: unknown; message?: unknown };
      if (typeof record.detail === "string") return record.detail;
      if (typeof record.message === "string") return record.message;
      if (Array.isArray(record.detail)) return JSON.stringify(record.detail);
    }
    return `Request failed (${error.status})`;
  }
  if (error instanceof Error) return error.message;
  return "Unexpected error";
}

async function request(path: string, init: RequestInit = {}): Promise<Response> {
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  if (sessionToken) headers.Authorization = `Bearer ${sessionToken}`;
  if (init.headers) {
    for (const [key, value] of Object.entries(init.headers as Record<string, string>)) {
      headers[key] = value;
    }
  }
  const response = await fetch(`${API_BASE}${path}`, { ...init, headers });
  if (!response.ok) {
    let detail: unknown = null;
    try {
      detail = await response.json();
    } catch {
      detail = await response.text();
    }
    throw new ApiError(response.status, detail);
  }
  return response;
}

export const api = {
  async catalog(provider?: string): Promise<Catalog> {
    const url = provider ? `/api/catalog?provider=${encodeURIComponent(provider)}` : "/api/catalog";
    return (await request(url)).json() as Promise<Catalog>;
  },
  async providers(): Promise<{ providers: string[]; catalogs: Record<string, unknown> }> {
    return (await request("/api/providers")).json() as Promise<{ providers: string[]; catalogs: Record<string, unknown> }>;
  },
  async templates(): Promise<Template[]> {
    const body = (await (await request("/api/templates")).json()) as { templates: Template[] };
    return body.templates;
  },
  async options(provider?: string): Promise<OptionsPayload> {
    const url = provider ? `/api/options?provider=${encodeURIComponent(provider)}` : "/api/options";
    return (await request(url)).json() as Promise<OptionsPayload>;
  },
  async validate(project: Project): Promise<ValidationResponse> {
    return (await request("/api/validate", {
      method: "POST",
      body: JSON.stringify({ project }),
    }).then((response) => response.json())) as ValidationResponse;
  },
  async dependencies(project: Project): Promise<DependencyReport> {
    return (await request("/api/dependencies", {
      method: "POST",
      body: JSON.stringify({ project }),
    }).then((response) => response.json())) as DependencyReport;
  },
  async generate(project: Project): Promise<GenerateResponse> {
    return (await request("/api/generate", {
      method: "POST",
      body: JSON.stringify({ project }),
    }).then((response) => response.json())) as GenerateResponse;
  },
  async validateCli(project: Project): Promise<CliValidationResponse> {
    return (await request("/api/validate-cli", {
      method: "POST",
      body: JSON.stringify({ project }),
    }).then((response) => response.json())) as CliValidationResponse;
  },
  async package(project: Project, lockFile?: string): Promise<Response> {
    const body: Record<string, unknown> = { project };
    if (lockFile) body.lock_file = lockFile;
    return request("/api/package", { method: "POST", body: JSON.stringify(body) });
  },
  async applyTemplate(
    project: Project,
    template: string,
    variant: string,
    options: Record<string, unknown>,
  ): Promise<ApplyTemplateResponse> {
    return (await request("/api/templates/apply", {
      method: "POST",
      body: JSON.stringify({ project, template, variant, options }),
    }).then((response) => response.json())) as ApplyTemplateResponse;
  },
  async cloudImages(provider: string, region: string, ak: string, sk: string, securityToken?: string): Promise<{ items: CloudResource[] }> {
    const body: Record<string, unknown> = { provider, region, ak, sk };
    if (securityToken) body.security_token = securityToken;
    return (await request("/api/cloud/images", { method: "POST", body: JSON.stringify(body) }).then((r) => r.json())) as { items: CloudResource[] };
  },
  async cloudFlavors(provider: string, region: string, ak: string, sk: string, securityToken?: string): Promise<{ items: CloudResource[] }> {
    const body: Record<string, unknown> = { provider, region, ak, sk };
    if (securityToken) body.security_token = securityToken;
    return (await request("/api/cloud/flavors", { method: "POST", body: JSON.stringify(body) }).then((r) => r.json())) as { items: CloudResource[] };
  },
  async cloudAzs(provider: string, region: string, ak: string, sk: string, securityToken?: string): Promise<{ items: CloudResource[] }> {
    const body: Record<string, unknown> = { provider, region, ak, sk };
    if (securityToken) body.security_token = securityToken;
    return (await request("/api/cloud/azs", { method: "POST", body: JSON.stringify(body) }).then((r) => r.json())) as { items: CloudResource[] };
  },
  async uploadTemplate(name: string, description: string, zipBase64: string): Promise<{ template: Record<string, unknown> }> {
    return (await request("/api/templates/upload", {
      method: "POST",
      body: JSON.stringify({ name, description, zip: zipBase64 }),
    }).then((r) => r.json())) as { template: Record<string, unknown> };
  },
  async uploadedTemplates(): Promise<{ templates: Record<string, unknown>[] }> {
    return (await request("/api/templates/uploaded").then((r) => r.json())) as { templates: Record<string, unknown>[] };
  },
  async deleteUploadedTemplate(dirName: string): Promise<{ deleted: string }> {
    return (await request(`/api/templates/uploaded/${encodeURIComponent(dirName)}`, { method: "DELETE" }).then((r) => r.json())) as { deleted: string };
  },
  async manageProjects(): Promise<{ projects: Record<string, unknown>[] }> {
    return (await request("/api/manage/projects").then((r) => r.json())) as { projects: Record<string, unknown>[] };
  },
  async manageGetProject(name: string): Promise<Record<string, unknown>> {
    return (await request(`/api/manage/projects/${encodeURIComponent(name)}`).then((r) => r.json())) as Record<string, unknown>;
  },
  async manageSaveProject(name: string, project: Record<string, unknown>, files?: { path: string; content: string }[]): Promise<Record<string, unknown>> {
    const body: Record<string, unknown> = { project };
    if (files) body.files = files;
    return (await request(`/api/manage/projects/${encodeURIComponent(name)}`, { method: "POST", body: JSON.stringify(body) }).then((r) => r.json())) as Record<string, unknown>;
  },
  async manageDeleteProject(name: string): Promise<void> {
    await request(`/api/manage/projects/${encodeURIComponent(name)}`, { method: "DELETE" });
  },
  async manageArchiveProject(name: string): Promise<Record<string, unknown>> {
    return (await request(`/api/manage/projects/${encodeURIComponent(name)}/archive`, { method: "POST" }).then((r) => r.json())) as Record<string, unknown>;
  },
  async manageHistory(name: string): Promise<{ history: Record<string, unknown>[] }> {
    return (await request(`/api/manage/projects/${encodeURIComponent(name)}/history`).then((r) => r.json())) as { history: Record<string, unknown>[] };
  },
  async manageResources(name: string): Promise<{ resources: Record<string, unknown>[] }> {
    return (await request(`/api/manage/projects/${encodeURIComponent(name)}/resources`).then((r) => r.json())) as { resources: Record<string, unknown>[] };
  },
  async manageFiles(name: string): Promise<{ files: { path: string; content: string }[] }> {
    return (await request(`/api/manage/projects/${encodeURIComponent(name)}/files`).then((r) => r.json())) as { files: { path: string; content: string }[] };
  },
  async manageMetrics(): Promise<Record<string, unknown>> {
    return (await request("/api/manage/metrics").then((r) => r.json())) as Record<string, unknown>;
  },
  async manageDrift(name: string): Promise<{ drifted: boolean; output: string; exit_code: number }> {
    return (await request("/api/manage/drift", { method: "POST", body: JSON.stringify({ name }) }).then((r) => r.json())) as { drifted: boolean; output: string; exit_code: number };
  },
  async manageOutputs(name: string): Promise<{ outputs: { name: string; value: string; type: string; sensitive: boolean }[]; error: string | null }> {
    return (await request(`/api/manage/projects/${encodeURIComponent(name)}/outputs`).then((r) => r.json())) as { outputs: { name: string; value: string; type: string; sensitive: boolean }[]; error: string | null };
  },
  manageDeployUrl(name: string, action: string): string {
    return `${API_BASE}/api/manage/deploy/stream?name=${encodeURIComponent(name)}&action=${encodeURIComponent(action)}`;
  },
};