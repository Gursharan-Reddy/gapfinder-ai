const API_BASE = import.meta.env.VITE_API_URL
  ? `${import.meta.env.VITE_API_URL.replace(/\/$/, "")}/api`
  : "/api";

export function getToken() {
  return localStorage.getItem("gf_token") || "";
}

export function setAuth(token, user) {
  localStorage.setItem("gf_token", token);
  localStorage.setItem("gf_user", JSON.stringify(user));
}

export function clearAuth() {
  localStorage.removeItem("gf_token");
  localStorage.removeItem("gf_user");
}

export function getStoredUser() {
  try {
    return JSON.parse(localStorage.getItem("gf_user") || "null");
  } catch {
    return null;
  }
}

export async function apiRequest(path, options = {}) {
  const token = getToken();
  const headers = { ...(options.headers || {}) };

  if (!(options.body instanceof FormData)) {
    headers["Content-Type"] = "application/json";
  }
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers
  });

  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || "Request failed");
  }
  return data;
}