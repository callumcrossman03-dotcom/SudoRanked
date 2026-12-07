import { useEffect, useState } from "react";
import { api, ApiError } from "../api";
import { formatElapsed, formatPuzzleDate } from "../format";
import "./Stats.css";

const days = (n) => `${n} ${n === 1 ? "day" : "days"}`;

export default function Stats() {
  const [stats, setStats] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    let ignore = false;
    api
      .myStats()
      .then((data) => {
        if (!ignore) setStats(data);
      })
      .catch((err) => {
        if (!ignore) setError(err instanceof ApiError ? err.message : "Couldn't load your stats.");
      });
    return () => {
      ignore = true;
    };
  }, []);

  if (error) return <div className="error-banner">{error}</div>;
  if (!stats) return <p className="hint">Loading your stats...</p>;

  const tiles = [
    ["Current streak", days(stats.current_streak)],
    ["Longest streak", days(stats.longest_streak)],
    ["Puzzles solved", stats.days_played],
    ["Total points", stats.total_points],
    ["Best time", stats.best_seconds === null ? "--" : formatElapsed(stats.best_seconds)],
    ["Average time", stats.average_seconds === null ? "--" : formatElapsed(stats.average_seconds)],
  ];

  return (
    <div>
      <h2>My stats</h2>

      <dl className="stat-grid">
        {tiles.map(([label, value]) => (
          <div className="stat-tile" key={label}>
            <dt>{label}</dt>
            <dd className="mono">{value}</dd>
          </div>
        ))}
      </dl>

      <h3>History</h3>
      {stats.history.length === 0 ? (
        <p className="hint">No solves yet. Finish today's puzzle to start a streak.</p>
      ) : (
        <table className="data-table">
          <thead>
            <tr>
              <th>Date</th>
              <th className="number">Time</th>
              <th className="number">Rank</th>
              <th className="number">Points</th>
            </tr>
          </thead>
          <tbody>
            {stats.history.map((entry) => (
              <tr key={entry.puzzle_date}>
                <td>{formatPuzzleDate(entry.puzzle_date, { month: "short", day: "numeric", year: "numeric" })}</td>
                <td className="mono number">{formatElapsed(entry.elapsed_seconds)}</td>
                <td className="mono number">
                  {entry.rank} of {entry.finishers}
                </td>
                <td className="mono number">{entry.points}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
