import { useCallback, useEffect, useState } from "react";
import CurtainStage from "./CurtainStage";
import SudokuBoard from "./SudokuBoard";
import { api, ApiError } from "../api";
import { formatElapsed, formatPuzzleDate } from "../format";
import { withCell } from "../grid";
import { restoreGrid, saveGrid } from "../progress";
import { useElapsedSeconds } from "../useElapsedSeconds";
import "./DailyPuzzle.css";

const errorText = (err, fallback) => (err instanceof ApiError ? err.message : fallback);

function Standing({ stats }) {
  if (!stats?.today) return null;
  const { rank, finishers, points } = stats.today;
  const days = stats.current_streak === 1 ? "day" : "days";
  return ` You're #${rank} of ${finishers} today (${points} points). Streak: ${stats.current_streak} ${days}.`;
}

export default function DailyPuzzle({ userId }) {
  const [daily, setDaily] = useState(null); // the server's view of today's puzzle
  const [clockStart, setClockStart] = useState(null); // when it started, by this computer's clock
  const [grid, setGrid] = useState(null); // the player's working entries
  const [error, setError] = useState(null);
  const [rejection, setRejection] = useState(null); // "not quite" after a wrong submit
  const [submitting, setSubmitting] = useState(false);
  const [opening, setOpening] = useState(false);
  const [stats, setStats] = useState(null);

  const status = daily?.attempt_status;
  const completed = status === "completed";
  const liveSeconds = useElapsedSeconds(clockStart, status === "in_progress");

  const show = useCallback(
    (data) => {
      setDaily(data);
      setGrid(restoreGrid(userId, data));
      setClockStart(data.running_seconds == null ? null : Date.now() - data.running_seconds * 1000);
    },
    [userId],
  );

  useEffect(() => {
    let ignore = false;
    api
      .getDailyPuzzle()
      .then((data) => {
        if (!ignore) show(data);
      })
      .catch((err) => {
        if (!ignore) setError(errorText(err, "Couldn't load today's puzzle."));
      });
    return () => {
      ignore = true;
    };
  }, [show]);

  useEffect(() => {
    if (daily && grid) saveGrid(userId, daily.puzzle_date, grid);
  }, [userId, daily, grid]);

  // Once solved, show where the player stands without leaving the page.
  useEffect(() => {
    if (!completed) return;
    let ignore = false;
    api
      .myStats()
      .then((data) => {
        if (!ignore) setStats(data);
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
    // Open the curtains on the click itself; the board appears when the server
    // answers. Scoring uses the server's start time either way.
    setOpening(true);
    try {
      show(await api.startDailyPuzzle());
    } catch (err) {
      // It may already be solved in another tab or on another device.
      const latest = await api.getDailyPuzzle().catch(() => null);
      if (latest?.attempt_status === "completed") {
        show(latest);
        return;
      }
      setError(errorText(err, "Couldn't start the puzzle."));
      setOpening(false);
    }
  }

  async function handleSubmit() {
    setSubmitting(true);
    setError(null);
    setRejection(null);
    try {
      const result = await api.submitDailyPuzzle(grid, daily.puzzle_date);
      if (result.is_correct) {
        setDaily((d) => ({ ...d, attempt_status: "completed", elapsed_seconds: result.elapsed_seconds }));
        // The accepted answer may have come from another tab, so show the
        // server's solution rather than whatever is typed here. The solve is
        // already recorded, so a failure to fetch it can be ignored.
        const latest = await api.getDailyPuzzle().catch(() => null);
        if (latest?.puzzle_date === daily.puzzle_date) show(latest);
      } else {
        setRejection(result.message);
      }
    } catch (err) {
      setError(errorText(err, "Couldn't submit your solution."));
    } finally {
      setSubmitting(false);
    }
  }

  function handleChange(index, value) {
    setGrid((current) => withCell(current, index, value));
    setRejection(null);
  }

  if (!daily) {
    return error ? <div className="error-banner">{error}</div> : <p className="hint">Loading today's puzzle...</p>;
  }

  return (
    <div>
      <h2>{formatPuzzleDate(daily.puzzle_date, { weekday: "long", month: "long", day: "numeric" })}</h2>
      <p className="hint">
        Everyone plays the same puzzle today. Fastest correct solve wins the day. A new puzzle arrives at midnight UTC.
      </p>

      <div className="daily-timer mono">{formatElapsed(completed ? daily.elapsed_seconds : liveSeconds)}</div>

      <CurtainStage open={opening || status !== "not_started"}>
        {grid && (
          <SudokuBoard givens={daily.grid} value={grid} onChange={handleChange} locked={status !== "in_progress"} />
        )}
      </CurtainStage>

      {status === "in_progress" && <p className="hint board-hint">Type 1-9, move with the arrow keys.</p>}
      {error && <div className="error-banner daily-message">{error}</div>}
      {rejection && <div className="error-banner daily-message">{rejection}</div>}
      {completed && (
        <p className="result good">
          Solved in {formatElapsed(daily.elapsed_seconds)}.
          <Standing stats={stats} />
        </p>
      )}

      <div className="actions">
        {status === "not_started" && <button onClick={handleStart}>Start today's puzzle</button>}
        {status === "in_progress" && (
          <button onClick={handleSubmit} disabled={submitting}>
            {submitting ? "Checking..." : "Submit solution"}
          </button>
        )}
      </div>
    </div>
  );
}
