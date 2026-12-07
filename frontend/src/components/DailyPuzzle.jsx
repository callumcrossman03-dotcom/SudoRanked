import { useEffect, useState } from "react";
import SudokuBoard from "./SudokuBoard";
import { api, ApiError } from "../api";
import { formatElapsed, formatPuzzleDate } from "../format";

// Backend sends naive UTC timestamps (no trailing "Z"); make sure the
// browser parses them as UTC rather than local time.
function parseUtc(isoString) {
  if (!isoString) return null;
  return new Date(isoString.endsWith("Z") ? isoString : isoString + "Z");
}

// In-progress entries are kept in this browser so switching tabs or refreshing
// doesn't wipe them while the server's clock keeps running.
function progressKey(userId, puzzleDate) {
  return `sudorank_progress:${userId}:${puzzleDate}`;
}

function restoreGrid(userId, data) {
  if (!data.grid) return null;
  try {
    const saved = JSON.parse(localStorage.getItem(progressKey(userId, data.puzzle_date)));
    // Only trust a save that matches this puzzle's givens.
    if (Array.isArray(saved) && saved.length === 81 && data.grid.every((g, i) => g === 0 || saved[i] === g)) {
      return saved;
    }
  } catch {
    // Unreadable save: fall back to the blank puzzle.
  }
  return [...data.grid];
}

export default function DailyPuzzle({ userId }) {
  const [daily, setDaily] = useState(null);
  const [grid, setGrid] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [result, setResult] = useState(null);
  const [submitting, setSubmitting] = useState(false);
  const [startedAt, setStartedAt] = useState(null);
  const [liveElapsed, setLiveElapsed] = useState(null);
  const [opening, setOpening] = useState(false);
  const [standing, setStanding] = useState(null); // { today, current_streak }

  useEffect(() => {
    let cancelled = false;
    api
      .getDailyPuzzle()
      .then((data) => {
        if (cancelled) return;
        setDaily(data);
        setGrid(restoreGrid(userId, data));
        setStartedAt(parseUtc(data.started_at));
      })
      .catch((err) => setError(err instanceof ApiError ? err.message : "Couldn't load today's puzzle."))
      .finally(() => setLoading(false));
    return () => {
      cancelled = true;
    };
  }, [userId]);

  useEffect(() => {
    if (!daily || !grid) return;
    localStorage.setItem(progressKey(userId, daily.puzzle_date), JSON.stringify(grid));
  }, [userId, daily, grid]);

  // Drives the visible clock while a puzzle is in progress. This is purely
  // cosmetic feedback for the player -- the server independently stamps and
  // computes the authoritative elapsed time when the solution is submitted.
  useEffect(() => {
    if (!daily || daily.attempt_status !== "in_progress" || !startedAt) {
      setLiveElapsed(null);
      return;
    }
    const update = () => setLiveElapsed((Date.now() - startedAt.getTime()) / 1000);
    update();
    const id = setInterval(update, 1000);
    return () => clearInterval(id);
  }, [daily, startedAt]);

  // Once solved, show where the player stands without leaving the page.
  const completed = daily?.attempt_status === "completed";
  useEffect(() => {
    if (!completed) return;
    let ignore = false;
    api
      .myStats()
      .then((data) => {
        if (!ignore) setStanding(data);
      })
      .catch(() => {
        // A nice-to-have: the solve is already recorded, so stay quiet.
      });
    return () => {
      ignore = true;
    };
  }, [completed]);

  async function handleStart() {
    setError(null);
    // Open the curtains the instant the button is pressed rather than
    // waiting on the network round-trip -- the reveal should feel
    // immediate, and the server's own start-timestamp is still what
    // actually governs scoring regardless of when the animation plays.
    setOpening(true);
    try {
      const data = await api.startDailyPuzzle();
      setDaily(data);
      setGrid(restoreGrid(userId, data));
      setStartedAt(parseUtc(data.started_at) || new Date());
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Couldn't start the puzzle.");
      setOpening(false);
    }
  }

  async function handleSubmit() {
    setSubmitting(true);
    setError(null);
    setResult(null);
    try {
      const res = await api.submitDailyPuzzle(grid, daily.puzzle_date);
      setResult(res);
      if (res.is_correct) {
        setDaily((d) => ({ ...d, attempt_status: "completed", elapsed_seconds: res.elapsed_seconds }));
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Couldn't submit your solution.");
    } finally {
      setSubmitting(false);
    }
  }

  if (loading) return <p className="hint">Loading today's puzzle...</p>;
  if (error && !daily) return <div className="error-banner">{error}</div>;
  if (!daily) return null;

  return (
    <div>
      <h2>{formatPuzzleDate(daily.puzzle_date, { weekday: "long", month: "long", day: "numeric" })}</h2>
      <p className="hint">Everyone plays the same puzzle today. Fastest correct solve wins the day. A new puzzle arrives at midnight UTC.</p>

      <div style={{ display: "flex", justifyContent: "center", margin: "1rem 0 1.5rem" }}>
        <span className="mono" style={{ fontSize: "1.6rem", fontWeight: 600 }}>
          {daily.attempt_status === "completed"
            ? formatElapsed(daily.elapsed_seconds)
            : daily.attempt_status === "in_progress"
            ? formatElapsed(liveElapsed ?? 0)
            : "00:00"}
        </span>
      </div>

      {(() => {
        // The server doesn't send the numbers until the clock has started, so
        // there is nothing behind the closed curtain to peek at. The curtain
        // opens on click; the board mounts as soon as /start responds.
        const revealed = opening || daily.attempt_status !== "not_started";
        return (
          <div className={"curtain-stage" + (revealed ? " open" : "")}>
            {daily.grid && grid ? (
              <SudokuBoard
                givens={daily.grid}
                value={grid}
                onChange={(i, v) =>
                  setGrid((g) => {
                    const next = [...g];
                    next[i] = v;
                    return next;
                  })
                }
                locked={daily.attempt_status !== "in_progress"}
              />
            ) : (
              <div className="sudoku-board curtain-placeholder" aria-hidden="true" />
            )}
            <div className="curtain-panel curtain-left" aria-hidden="true" />
            <div className="curtain-panel curtain-right" aria-hidden="true" />
          </div>
        );
      })()}

      {error && (
        <div className="error-banner" style={{ marginTop: "1.2rem" }}>
          {error}
        </div>
      )}

      {result && !result.is_correct && (
        <div className="error-banner" style={{ marginTop: "1.2rem" }}>
          {result.message}
        </div>
      )}

      {daily.attempt_status === "completed" && (
        <p style={{ marginTop: "1.2rem", color: "var(--good)", fontWeight: 600 }}>
          Solved in {formatElapsed(daily.elapsed_seconds)}.
          {standing?.today &&
            ` You're #${standing.today.rank} of ${standing.today.finishers} today (${standing.today.points} points). Streak: ${standing.current_streak} ${standing.current_streak === 1 ? "day" : "days"}.`}
        </p>
      )}

      <div style={{ display: "flex", justifyContent: "center", marginTop: "1.5rem" }}>
        {daily.attempt_status === "not_started" && <button onClick={handleStart}>Start today's puzzle</button>}
        {daily.attempt_status === "in_progress" && (
          <button onClick={handleSubmit} disabled={submitting}>
            {submitting ? "Checking..." : "Submit solution"}
          </button>
        )}
      </div>
    </div>
  );
}
