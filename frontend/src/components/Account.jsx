import { useState } from "react";
import { api, setToken, ApiError } from "../api";
import "./AuthPanel.css";

const FIELDS = [
  { name: "current", label: "Current password", autoComplete: "current-password" },
  { name: "next", label: "New password", autoComplete: "new-password" },
  { name: "repeat", label: "New password again", autoComplete: "new-password" },
];

const BLANK = { current: "", next: "", repeat: "" };

export default function Account({ username }) {
  const [values, setValues] = useState(BLANK);
  const [outcome, setOutcome] = useState(null); // { ok, text }
  const [busy, setBusy] = useState(false);

  async function handleSubmit(event) {
    event.preventDefault();
    if (values.next !== values.repeat) {
      setOutcome({ ok: false, text: "The two new passwords don't match." });
      return;
    }
    setBusy(true);
    setOutcome(null);
    try {
      const { access_token } = await api.changePassword(values.current, values.next);
      setToken(access_token);
      setValues(BLANK);
      setOutcome({ ok: true, text: "Password changed. Any other signed-in devices have been logged out." });
    } catch (err) {
      setOutcome({ ok: false, text: err instanceof ApiError ? err.message : "Couldn't change your password." });
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      <h2>Account</h2>
      <p className="hint">Signed in as {username}. Change your password here.</p>

      {outcome && !outcome.ok && <div className="error-banner">{outcome.text}</div>}
      {outcome?.ok && <p className="account-success">{outcome.text}</p>}

      <form onSubmit={handleSubmit} className="auth-form">
        {FIELDS.map(({ name, label, autoComplete }) => (
          <label key={name}>
            <div className="hint field-label">{label}</div>
            <input
              name={name}
              type="password"
              value={values[name]}
              onChange={(e) => setValues((v) => ({ ...v, [name]: e.target.value }))}
              required
              minLength={name === "current" ? undefined : 6}
              maxLength={72}
              autoComplete={autoComplete}
            />
          </label>
        ))}
        <button type="submit" disabled={busy}>
          {busy ? "Please wait..." : "Change password"}
        </button>
      </form>
    </div>
  );
}
