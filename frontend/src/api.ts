import { QueuedOperation } from "./types";

const TOKEN_KEY = "suape.rdo.token";
const API_URL_KEY = "suape.rdo.apiUrl";
const QUEUE_KEY = "suape.rdo.queue";
const DEVICE_KEY = "suape.rdo.deviceId";

function resolveDefaultApiUrl(): string {
  if (import.meta.env.VITE_API_URL) return import.meta.env.VITE_API_URL;
  // Sem VITE_API_URL definido: assume API na mesma máquina/host do frontend,
  // na porta 8000 — evita "localhost" fixo quando acessado via preview/túnel
  // remoto, onde "localhost" no navegador não é o host que serve a API.
  if (typeof window !== "undefined" && window.location.hostname) {
    return `${window.location.protocol}//${window.location.hostname}:8000`;
  }
  return "http://localhost:8000";
}

export const defaultApiUrl = resolveDefaultApiUrl();

export function getApiUrl() {
  return localStorage.getItem(API_URL_KEY) || defaultApiUrl;
}

export function setApiUrl(url: string) {
  localStorage.setItem(API_URL_KEY, url.replace(/\/$/, ""));
}

export function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string) {
  localStorage.setItem(TOKEN_KEY, token);
}

export function clearToken() {
  localStorage.removeItem(TOKEN_KEY);
}

export function getDeviceId() {
  const saved = localStorage.getItem(DEVICE_KEY);
  if (saved) return saved;
  const id = crypto.randomUUID();
  localStorage.setItem(DEVICE_KEY, id);
  return id;
}

export function getQueue(): QueuedOperation[] {
  try {
    return JSON.parse(localStorage.getItem(QUEUE_KEY) || "[]");
  } catch {
    return [];
  }
}

export function queueOperation(operation: Omit<QueuedOperation, "local_id" | "dispositivo_id" | "timestamp_local">) {
  const queued: QueuedOperation = {
    ...operation,
    local_id: crypto.randomUUID(),
    dispositivo_id: getDeviceId(),
    timestamp_local: new Date().toISOString()
  };
  localStorage.setItem(QUEUE_KEY, JSON.stringify([...getQueue(), queued]));
  return queued;
}

export function clearQueue() {
  localStorage.setItem(QUEUE_KEY, "[]");
}

type RequestOptions = RequestInit & {
  authenticated?: boolean;
};

export class ApiClient {
  async request<T>(path: string, options: RequestOptions = {}): Promise<T> {
    const headers = new Headers(options.headers);
    const token = getToken();

    if (!headers.has("Content-Type") && !(options.body instanceof FormData)) {
      headers.set("Content-Type", "application/json");
    }
    if (token && options.authenticated !== false) {
      headers.set("Authorization", `Bearer ${token}`);
    }

    const response = await fetch(`${getApiUrl()}${path}`, {
      ...options,
      headers,
      credentials: "include"
    });

    const renewedToken = response.headers.get("X-New-Token");
    if (renewedToken) setToken(renewedToken);

    if (!response.ok) {
      const message = await response.text();
      throw new Error(message || `HTTP ${response.status}`);
    }

    if (response.status === 204) return undefined as T;
    const contentType = response.headers.get("content-type") || "";
    if (contentType.includes("application/json")) return response.json();
    return response.blob() as T;
  }

  get<T>(path: string) {
    return this.request<T>(path);
  }

  post<T>(path: string, body?: unknown) {
    return this.request<T>(path, {
      method: "POST",
      body: body instanceof FormData ? body : JSON.stringify(body ?? {})
    });
  }

  patch<T>(path: string, body?: unknown) {
    return this.request<T>(path, {
      method: "PATCH",
      body: JSON.stringify(body ?? {})
    });
  }

  delete<T>(path: string) {
    return this.request<T>(path, { method: "DELETE" });
  }
}

export const api = new ApiClient();
