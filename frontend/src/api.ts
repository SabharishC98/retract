import type {
  AnalyzeResponse,
  CaseDetail,
  CaseListItem,
  CaseRecord,
  ChangeRecord,
  ChatResponse,
  Customer,
  EvalResults,
  HealthStatus,
  Hit,
  Policy,
  Timeline,
} from "./types";

const API_URL = (import.meta.env.VITE_API_URL as string | undefined) || "http://localhost:8000/api";
const APP_KEY = (import.meta.env.VITE_APP_KEY as string | undefined) || "change-me-app";

export class ApiError extends Error {
  code: string;
  status: number;

  constructor(code: string, message: string, status: number) {
    super(message);
    this.code = code;
    this.status = status;
  }
}

const ALLOWED_API_PREFIXES = [
  "/health",
  "/customers",
  "/chat",
  "/policies",
  "/changes",
  "/cases",
  "/memory",
  "/eval",
] as const;

function buildApiUrl(path: string): string {
  if (!path.startsWith("/") || path.includes("..") || path.startsWith("//")) {
    throw new ApiError("INVALID_PATH", "Invalid API path", 400);
  }
  const [rawPathname, rawQuery] = path.split("?", 2);
  if (!ALLOWED_API_PREFIXES.some((prefix) => rawPathname === prefix || rawPathname.startsWith(`${prefix}/`))) {
    throw new ApiError("INVALID_PATH", "Disallowed API route", 400);
  }
  const safeSegments = rawPathname
    .split("/")
    .filter((seg) => seg.length > 0)
    .map((seg) => encodeURIComponent(decodeURIComponent(seg)));
  const safeQuery = rawQuery !== undefined ? `?${new URLSearchParams(rawQuery).toString()}` : "";
  const safePath = `/${safeSegments.join("/")}${safeQuery}`;
  const base = API_URL.endsWith("/") ? API_URL.slice(0, -1) : API_URL;
  const origin = typeof window !== "undefined" ? window.location.origin : "http://localhost";
  const url = new URL(`${base}${safePath}`, origin);
  if (base.startsWith("http://") || base.startsWith("https://")) {
    const baseUrl = new URL(base);
    if (url.origin !== baseUrl.origin) {
      throw new ApiError("INVALID_URL", "Disallowed request origin", 400);
    }
  }
  return url.toString();
}

async function request<T>(path: string, init: RequestInit = {}, skipAuth = false): Promise<T> {
  const headers = new Headers(init.headers);
  if (!headers.has("Content-Type") && init.body) {
    headers.set("Content-Type", "application/json");
  }
  if (!skipAuth) {
    headers.set("X-App-Key", APP_KEY);
  }

  const res = await fetch(buildApiUrl(path), {
    ...init,
    headers,
  });

  if (!res.ok) {
    let code = `HTTP_${res.status}`;
    let message = res.statusText || "Request failed";
    try {
      const data = await res.json();
      if (data?.error) {
        code = data.error.code || code;
        message = data.error.message || message;
      }
    } catch {
      // ignore json parse failure
    }
    throw new ApiError(code, message, res.status);
  }

  return res.json() as Promise<T>;
}

export const api = {
  health: () => request<HealthStatus>("/health", {}, true),

  listCustomers: () => request<Customer[]>("/customers"),
  getCustomerTimeline: (id: number) => request<Timeline>(`/customers/${id}/timeline`),

  chat: (payload: {
    customer_id: number;
    conversation_id: string;
    text: string;
    use_memory: boolean;
  }) =>
    request<ChatResponse>("/chat", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  retryCapture: (messageId: number) =>
    request<{ message: ChatResponse["reply"]; promises: ChatResponse["promises"] }>(
      `/chat/${messageId}/retry-capture`,
      { method: "POST" }
    ),

  listPolicies: () => request<Policy[]>("/policies"),
  createPolicy: (payload: { key: string; text: string; effective_at: string }) =>
    request<Policy>("/policies", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  publishChange: (key: string, payload: { new_text: string; effective_at: string }) =>
    request<ChangeRecord>(`/policies/${encodeURIComponent(key)}/changes`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  listChanges: () => request<ChangeRecord[]>("/changes"),
  getChange: (id: number) => request<ChangeRecord>(`/changes/${id}`),
  analyzeChange: (id: number, use_memory: boolean) =>
    request<AnalyzeResponse>(`/changes/${id}/analyze`, {
      method: "POST",
      body: JSON.stringify({ use_memory }),
    }),
  listChangeCases: (id: number, params?: { verdict?: string; status?: string }) => {
    const qs = new URLSearchParams();
    if (params?.verdict) qs.set("verdict", params.verdict);
    if (params?.status) qs.set("status", params.status);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request<CaseListItem[]>(`/changes/${id}/cases${suffix}`);
  },

  getCase: (id: number) => request<CaseDetail>(`/cases/${id}`),
  updateDraft: (id: number, text: string) =>
    request<CaseRecord>(`/cases/${id}/draft`, {
      method: "PATCH",
      body: JSON.stringify({ text }),
    }),
  applySuggestion: (id: number) =>
    request<CaseRecord>(`/cases/${id}/apply-suggestion`, {
      method: "POST",
    }),
  decideCase: (id: number, payload: { action: "approve" | "reject"; reason: string; actor: string }) =>
    request<CaseRecord>(`/cases/${id}/decision`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  sendCase: (id: number) =>
    request<{ case: CaseRecord; simulated: boolean; message: string }>(`/cases/${id}/send`, {
      method: "POST",
    }),

  searchMemory: (q: string, kind?: string) => {
    const qs = new URLSearchParams({ q });
    if (kind) qs.set("kind", kind);
    return request<{ hits: Hit[] }>(`/memory/search?${qs.toString()}`);
  },

  getEvalResults: () => request<EvalResults>("/eval/results"),
};
