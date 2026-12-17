const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

export function getStoredToken() {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("diffsentry_token");
}

export function setStoredToken(token) {
  if (typeof window === "undefined") return;
  if (token) {
    localStorage.setItem("diffsentry_token", token);
  } else {
    localStorage.removeItem("diffsentry_token");
  }
}

export function getStoredOrgId() {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("diffsentry_org_id");
}

export function setStoredOrgId(orgId) {
  if (typeof window === "undefined") return;
  if (orgId) {
    localStorage.setItem("diffsentry_org_id", orgId);
  } else {
    localStorage.removeItem("diffsentry_org_id");
  }
}

export async function apiRequest(path, options = {}) {
  const token = getStoredToken();
  const orgId = getStoredOrgId();
  const headers = {
    "Content-Type": "application/json",
    ...(options.headers || {}),
  };

  if (token && !headers.Authorization) {
    headers.Authorization = `Bearer ${token}`;
  }
  if (orgId && !headers["X-Organization-ID"]) {
    headers["X-Organization-ID"] = orgId;
  }

  const url = path.startsWith("http") ? path : `${API_BASE}${path}`;
  const res = await fetch(url, {
    ...options,
    headers,
    credentials: "include",
  });

  let payload = null;
  const text = await res.text();
  if (text) {
    try {
      payload = JSON.parse(text);
    } catch {
      payload = { message: text };
    }
  }

  if (!res.ok) {
    const errMsg =
      payload?.error?.message ||
      payload?.detail ||
      payload?.message ||
      `Request failed (${res.status})`;
    const error = new Error(errMsg);
    error.status = res.status;
    error.payload = payload;
    throw error;
  }

  return payload;
}
