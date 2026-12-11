import { Fragment, useEffect, useState } from "react";
import NavBar from "./components/NavBar";
import Account from "./components/Account";
import AuthPanel from "./components/AuthPanel";
import DailyPuzzle from "./components/DailyPuzzle";
import Leaderboard from "./components/Leaderboard";
import Practice from "./components/Practice";
import Stats from "./components/Stats";
import { api, getToken, onSessionExpired, onTokenChangedElsewhere, setToken } from "./api";

// Every page needs a logged-in user; logged-out visitors see the login form.
const PAGES = {
  daily: (user) => <DailyPuzzle userId={user.id} />,
  practice: (user) => <Practice userId={user.id} />,
  leaderboard: () => <Leaderboard />,
  stats: () => <Stats />,
  account: (user) => <Account username={user.username} />,
};

// The page is kept in the address (#leaderboard), so Back and refresh work.
function pageFromAddress() {
  const page = window.location.hash.slice(1);
  return Object.hasOwn(PAGES, page) ? page : "daily";
}

const TITLES = { daily: "Daily puzzle", practice: "Practice", leaderboard: "Leaderboard", stats: "My stats", account: "Account" };

export default function App() {
  const [user, setUser] = useState(null);
  const [view, setView] = useState(pageFromAddress);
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

  useEffect(() => {
    const showAddressedPage = () => setView(pageFromAddress());
    window.addEventListener("popstate", showAddressedPage);
    return () => window.removeEventListener("popstate", showAddressedPage);
  }, []);

  // Follow a login or logout made in another tab, so this one never shows one
  // player while acting as another.
  useEffect(
    () =>
      onTokenChangedElsewhere((token) => {
        if (!token) {
          setUser(null);
          return;
        }
        api
          .me()
          .then((current) => {
            if (token !== getToken()) return; // changed again while we asked
            setUser(current);
            setNotice(null);
          })
          .catch((err) => {
            if (err.status !== 401) setNotice(err.message);
          });
      }),
    [],
  );

  // "auth" is the header's login button; the login form is already showing.
  function navigate(page) {
    const next = page === "auth" ? "daily" : page;
    if (next !== pageFromAddress()) {
      window.history.pushState(null, "", next === "daily" ? window.location.pathname : `#${next}`);
    }
    setView(next);
  }

  function handleAuthenticated(loggedInUser) {
    setUser(loggedInUser);
    setNotice(null);
  }

  function handleLogout() {
    setToken(null);
    setUser(null);
    navigate("daily");
  }

  // The tab and the browser's history list say which page this is.
  const pageTitle = user ? TITLES[view] : "Log in";
  useEffect(() => {
    document.title = `${pageTitle} - SudoRank`;
  }, [pageTitle]);

  if (checkingSession) {
    return null;
  }

  return (
    <div className="app-shell">
      <NavBar view={user ? view : "auth"} onNavigate={navigate} user={user} onLogout={handleLogout} />
      <main className="app-main">
        {user ? (
          // Keyed by player, so nothing carries over from one account to another.
          <Fragment key={user.id}>{PAGES[view](user)}</Fragment>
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
