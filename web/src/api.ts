function csrf(): string {
  const m = document.cookie.match(/(?:^|; )copilot_csrf=([^;]+)/);
  return m ? decodeURIComponent(m[1]) : "";
}

export class ApiError extends Error {
  constructor(public status: number, public code: string, message: string) { super(message); }
}

async function handle(r: Response) {
  const body = await r.json().catch(() => ({}));
  if (!r.ok) {
    const e = body?.error ?? {};
    throw new ApiError(r.status, e.code ?? String(r.status), e.message ?? e.code ?? r.statusText);
  }
  return body;
}

export const api = {
  get: (path: string) => fetch(`/api/v1${path}`, { credentials: "same-origin" }).then(handle),
  post: (path: string, body: unknown = {}) =>
    fetch(`/api/v1${path}`, {
      method: "POST", credentials: "same-origin",
      headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf() },
      body: JSON.stringify(body),
    }).then(handle),
};

export type Json = Record<string, any>;
