import { useEffect, useState } from "react";
import NavBar from "./components/NavBar";
import Account from "./components/Account";
import AuthPanel from "./components/AuthPanel";
import DailyPuzzle from "./components/DailyPuzzle";
import Leaderboard from "./components/Leaderboard";
import Practice from "./components/Practice";
import Stats from "./components/Stats";
import { api, getToken, onSessionExpired, setToken } from "./api";

// Every page needs a logged-in user; logged-out visitors see the login form.
const PAGES = {
  daily: (user) => <DailyPuzzle userId={user.id} />,
  practice: (user) => <Practice userId={user.id} />,
  leaderboard: () => <Leaderboard />,
  stats: () => <Stats />,
  account: (user) => <Account username={user.username} />,
};

export default function App() {
  const [user, setUser] = useState(null);
  const [view, setView] = useState("daily");
  const [checkingSession, setCheckingSession] = useState(() => Boolean(getToken()));
  const [notice, setNotice] = useState(null);

  useEffect(() => {
    onSessionExpired(() => {
      setUser(null);
      setNotice("Your session expired. Log in again to carry on.");
    });
    if (!getToken()) return;
    api
      .me()
      .then(setUser)
      .catch((err) => {
        // An expired login is handled above. Anything else (server down) keeps
        // the saved login so that a refresh can recover it.
        if (err.status !== 401) setNotice(err.message);
      })
      .finally(() => setCheckingSession(false));
  }, []);

  function handleAuthenticated(loggedInUser) {
    setUser(loggedInUser);
    setNotice(null);
    // Return to the page they were on, unless they came from the login button.
    setView((current) => (current === "auth" ? "daily" : current));
  }

  function handleLogout() {
    setToken(null);
    setUser(null);
    setView("daily");
  }

  if (checkingSession) {
    return null;
  }

  return (
    <div className="app-shell">
      <NavBar view={user ? view : "auth"} onNavigate={setView} user={user} onLogout={handleLogout} />
      <main className="app-main">
        {user ? (
          PAGES[view]?.(user)
        ) : (
          <>
            {notice && <div className="error-banner">{notice}</div>}
            <AuthPanel onAuthenticated={handleAuthenticated} />
          </>
        )}
      </main>
    </div>
  );
}
