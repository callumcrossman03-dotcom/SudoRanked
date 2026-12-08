import { useEffect, useState } from "react";
import { api, ApiError } from "../api";
import { formatSolveTime } from "../format";

// Each tab owns its columns, so rows are only ever read the way they're shaped.
const BOARDS = {
  daily: {
    label: "Today",
    load: api.dailyLeaderboard,
    empty: "Nobody has finished today's puzzle yet -- be the first.",
    column: "Time",
    detail: (row) => formatSolveTime(row.elapsed_seconds),
    points: (row) => row.points,
  },
  alltime: {
    label: "All-time",
    load: api.alltimeLeaderboard,
    empty: "No points on the board yet.",
    column: "Days played",
    detail: (row) => row.days_played,
    points: (row) => row.total_points,
  },
};

export default function Leaderboard() {
  const [mode, setMode] = useState("daily");
  const [loaded, setLoaded] = useState(null); // { mode, rows } or { mode, error }

  useEffect(() => {
    // Ignore a slower request for a tab the player has already left.
    let ignore = false;
    BOARDS[mode]
      .load()
      .then((rows) => {
        if (!ignore) setLoaded({ mode, rows });
      })
      .catch((err) => {
        const error = err instanceof ApiError ? err.message : "Couldn't load the leaderboard.";
        if (!ignore) setLoaded({ mode, error });
      });
    return () => {
      ignore = true;
    };
  }, [mode]);

  const board = BOARDS[mode];
  // Data fetched for the other tab counts as still loading.
  const current = loaded?.mode === mode ? loaded : null;

  return (
    <div>
      <h2>Leaderboard</h2>

      <div className="button-row">
        {Object.entries(BOARDS).map(([key, { label }]) => (
          <button key={key} className={mode === key ? "" : "secondary"} onClick={() => setMode(key)}>
            {label}
          </button>
        ))}
      </div>

      {!current && <p className="hint">Loading...</p>}
      {current?.error && <div className="error-banner">{current.error}</div>}
      {current?.rows?.length === 0 && <p className="hint">{board.empty}</p>}

      {current?.rows?.length > 0 && (
        <table className="data-table">
          <thead>
            <tr>
              <th>#</th>
              <th>Player</th>
              <th className="number">{board.column}</th>
              <th className="number">Points</th>
            </tr>
          </thead>
          <tbody>
            {current.rows.map((row) => (
              <tr key={row.username} className={row.rank === 1 ? "leader" : ""}>
                <td className="mono">{row.rank}</td>
                <td>
                  <strong>{row.username}</strong>
                </td>
                <td className="mono number">{board.detail(row)}</td>
                <td className="mono number">{board.points(row)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
