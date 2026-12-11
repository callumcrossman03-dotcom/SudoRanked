import { useState } from "react";
import { api, setToken, ApiError } from "../api";
import "./AuthPanel.css";

export default function AuthPanel({ onAuthenticated }) {
  const [mode, setMode] = useState("login"); // "login" | "register"
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  async function handleSubmit(e) {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      if (mode === "register") {
        await api.register(username, password);
      }
      const { access_token } = await api.login(username, password);
      setToken(access_token);
      const user = await api.me();
      onAuthenticated(user);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Something went wrong. Try again.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      <h2>{mode === "login" ? "Log in" : "Create an account"}</h2>
      <p className="hint">
        {mode === "login"
          ? "Log in to play today's puzzle and appear on the leaderboard."
          : "SudoRank is one shared Sudoku puzzle a day, ranked by how fast you solve it. Pick a username -- other players will see it on the leaderboard. Letters, numbers, spaces and . _ - only."}
      </p>

      {error && <div className="error-banner">{error}</div>}

      <form onSubmit={handleSubmit} className="auth-form">
        <label>
          <div className="hint field-label">
            Username
          </div>
          <input
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            required
            minLength={3}
            maxLength={32}
            autoComplete="username"
          />
        </label>

        <label>
          <div className="hint field-label">
            Password
          </div>
          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
            minLength={6}
            maxLength={72}
            autoComplete={mode === "login" ? "current-password" : "new-password"}
          />
        </label>

        <button type="submit" disabled={busy}>
          {busy ? "Please wait..." : mode === "login" ? "Log in" : "Create account"}
        </button>
      </form>

      <p className="hint auth-switch">
        {mode === "login" ? "New here? " : "Already have an account? "}
        <button
          className="secondary small"
          onClick={() => {
            setMode(mode === "login" ? "register" : "login");
            setError(null);
          }}
        >
          {mode === "login" ? "Create an account" : "Log in"}
        </button>
      </p>
    </div>
  );
}
