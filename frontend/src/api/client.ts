// Fetch wrapper: adds the sign in token, turns errors into ApiError, and
// signs the user out when the server says the session is no longer valid.

const BASE = (import.meta.env.VITE_API_URL as string | undefined) ?? "";
const TOKEN_KEY = "jobmatch.token";

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

export const tokenStore = {
  get: () => localStorage.getItem(TOKEN_KEY),
  set: (token: string) => localStorage.setItem(TOKEN_KEY, token),
  clear: () => localStorage.removeItem(TOKEN_KEY),
};

let onUnauthorized: (() => void) | null = null;
export function setUnauthorizedHandler(handler: () => void) {
  onUnauthorized = handler;
}

export async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  const token = tokenStore.get();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  const res = await fetch(`${BASE}${path}`, { ...init, headers });
  if (!res.ok) {
    let message = `${res.status} ${res.statusText}`;
    try {
      const body = await res.json();
      if (typeof body.detail === "string") message = body.detail;
      else if (Array.isArray(body.detail))
        message = body.detail.map((d: { msg: string; loc?: string[] }) => d.msg.replace(/^Value error, /, "")).join("; ");
    } catch {
      /* no JSON body */
    }
    if (res.status === 401 && token && !path.startsWith("/api/auth/")) onUnauthorized?.();
    throw new ApiError(res.status, message);
  }
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

const body = (method: string, data?: unknown): RequestInit => ({
  method,
  headers: data === undefined ? undefined : { "Content-Type": "application/json" },
  body: data === undefined ? undefined : JSON.stringify(data),
});
export const post = <T>(path: string, data?: unknown) => request<T>(path, body("POST", data));
export const patch = <T>(path: string, data: unknown) => request<T>(path, body("PATCH", data));
export const put = <T>(path: string, data: unknown) => request<T>(path, body("PUT", data));
export const del = <T>(path: string) => request<T>(path, { method: "DELETE" });
export const get = <T>(path: string, params?: Record<string, string | number | boolean | undefined | null>) =>
  request<T>(params ? `${path}?${query(params)}` : path);

export function query(params: Record<string, string | number | boolean | undefined | null>): string {
  const out = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) if (v !== undefined && v !== null && v !== "") out.set(k, String(v));
  return out.toString();
}
