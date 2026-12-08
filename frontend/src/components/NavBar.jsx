import ThemeToggle from "./ThemeToggle";
import "./NavBar.css";

const TABS = [
  { id: "daily", label: "Daily" },
  { id: "practice", label: "Practice" },
  { id: "leaderboard", label: "Leaderboard" },
  { id: "stats", label: "My stats" },
];

export default function NavBar({ view, onNavigate, user, onLogout }) {
  return (
    <header className="navbar">
      <div className="navbar-inner">
        <button className="wordmark" onClick={() => onNavigate("daily")}>
          Sudo<span className="wordmark-accent">Rank</span>
        </button>

        <nav className="navbar-tabs">
          {TABS.map((tab) => (
            <button
              key={tab.id}
              className={"tab" + (view === tab.id ? " active" : "")}
              onClick={() => onNavigate(tab.id)}
            >
              {tab.label}
            </button>
          ))}
        </nav>

        <div className="navbar-auth">
          <ThemeToggle />
          {user ? (
            <>
              <button
                className={"tab account-tab" + (view === "account" ? " active" : "")}
                onClick={() => onNavigate("account")}
                title={`Account settings for ${user.username}`}
              >
                {user.username}
              </button>
              <button className="secondary" onClick={onLogout}>
                Log out
              </button>
            </>
          ) : (
            <button className="secondary" onClick={() => onNavigate("auth")}>
              Log in
            </button>
          )}
        </div>
      </div>
    </header>
  );
}
