// Production builds are served by the backend itself, so they call the same address.
// To host the page and the API separately, build with VITE_API_BASE_URL set.
// `npm run dev` talks to the backend on this computer's port 8000.
const BASE_URL = import.meta.env.VITE_API_BASE_URL ?? (import.meta.env.PROD ? "" : "http://127.0.0.1:8000");

const TOKEN_KEY = "sudorank_token";

export function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token) {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_KEY);
  }
}

// Run `handler` when another tab of this browser logs in or out.
export function onTokenChangedElsewhere(handler) {
  const listener = (event) => {
    if (event.key === TOKEN_KEY || event.key === null) handler(getToken());
  };
  window.addEventListener("storage", listener);
  return () => window.removeEventListener("storage", listener);
}

// The app registers what to do when a saved login stops being accepted.
let handleSessionExpired = () => {};

export function onSessionExpired(handler) {
  handleSessionExpired = handler;
}

class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

// The server sends either a sentence, or a list of validation problems.
function errorMessage(data, status) {
  const detail = data?.detail;
  if (Array.isArray(detail)) return detail.map((d) => d.msg.replace(/^Value error, /, "")).join(" ");
  return detail || `Request failed (${status})`;
}

async function request(path, { method = "GET", body, auth = false, form = false } = {}) {
  const headers = {};
  const token = auth ? getToken() : null;
  if (body && !form) headers["Content-Type"] = "application/json";
  if (form) headers["Content-Type"] = "application/x-www-form-urlencoded";
  if (token) headers["Authorization"] = `Bearer ${token}`;

  let res;
  try {
    res = await fetch(`${BASE_URL}${path}`, {
      method,
      headers,
      body: form ? body : body ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new ApiError("Can't reach the server. Check your connection and try again.", 0);
  }

  let data = null;
  const text = await res.text();
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = text;
    }
  }

  if (!res.ok) {
    // A reply about an older login must not throw away a newer one.
    if (res.status === 401 && auth && token === getToken()) {
      setToken(null);
      handleSessionExpired();
    }
    throw new ApiError(errorMessage(data, res.status), res.status);
  }

  return data;
}

export const api = {
  register: (username, password) =>
    request("/api/auth/register", { method: "POST", body: { username, password } }),

  login: (username, password) =>
    request("/api/auth/login", {
      method: "POST",
      form: true,
      body: new URLSearchParams({ username, password }).toString(),
    }),

  me: () => request("/api/auth/me", { auth: true }),
  changePassword: (currentPassword, newPassword) =>
    request("/api/auth/password", {
      method: "POST",
      auth: true,
      body: { current_password: currentPassword, new_password: newPassword },
    }),

  getDailyPuzzle: () => request("/api/puzzle/daily", { auth: true }),
  startDailyPuzzle: () => request("/api/puzzle/daily/start", { method: "POST", auth: true }),
  submitDailyPuzzle: (grid, puzzleDate) =>
    request("/api/puzzle/daily/submit", { method: "POST", auth: true, body: { grid, puzzle_date: puzzleDate } }),

  dailyLeaderboard: () => request("/api/leaderboard/daily"),
  alltimeLeaderboard: () => request("/api/leaderboard/alltime"),

  myStats: () => request("/api/stats/me", { auth: true }),

  newPractice: (difficulty) =>
    request(`/api/practice/new?difficulty=${difficulty}`, { method: "POST", auth: true }),
  checkPractice: (id, grid) =>
    request(`/api/practice/${id}/check`, { method: "POST", auth: true, body: { grid } }),
};

export { ApiError };
