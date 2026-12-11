import { useEffect, useState } from "react";
import SudokuBoard from "./SudokuBoard";
import { api, ApiError } from "../api";
import { withCell } from "../grid";
import { loadPractice, savePractice } from "../progress";

const DIFFICULTIES = ["easy", "medium", "hard"];

function feedbackFor({ is_correct, incorrect_cells, empty_cells }) {
  if (is_correct) return { good: true, text: "Correct -- nice work." };
  if (incorrect_cells.length > 0) {
    const count = incorrect_cells.length;
    return { good: false, text: `${count} ${count === 1 ? "entry doesn't" : "entries don't"} match (shown in red).` };
  }
  return { good: true, text: `No mistakes so far -- ${empty_cells} ${empty_cells === 1 ? "cell" : "cells"} still empty.` };
}

export default function Practice({ userId }) {
  const [saved] = useState(() => loadPractice(userId)); // read once, on arrival
  const [difficulty, setDifficulty] = useState(saved?.puzzle.difficulty ?? "medium");
  const [puzzle, setPuzzle] = useState(saved?.puzzle ?? null); // { id, difficulty, grid }
  const [grid, setGrid] = useState(saved?.grid ?? null);
  const [incorrectCells, setIncorrectCells] = useState([]);
  const [feedback, setFeedback] = useState(null); // { good, text }
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [confirmingNew, setConfirmingNew] = useState(false);

  // Numbers the player has typed in, as opposed to the ones the puzzle came with.
  const hasProgress = Boolean(puzzle && grid && grid.some((value, i) => value !== 0 && puzzle.grid[i] === 0));

  useEffect(() => {
    if (puzzle && grid) savePractice(userId, puzzle, grid);
  }, [userId, puzzle, grid]);

  // Replacing a puzzle with entries on it asks first; an untouched one is replaced at once.
  function handleNewPuzzleClick() {
    if (hasProgress) setConfirmingNew(true);
    else handleNewPuzzle();
  }

  async function handleNewPuzzle() {
    setConfirmingNew(false);
    setLoading(true);
    setError(null);
    setFeedback(null);
    setIncorrectCells([]);
    try {
      const data = await api.newPractice(difficulty);
      setPuzzle(data);
      setGrid([...data.grid]);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Couldn't generate a puzzle.");
    } finally {
      setLoading(false);
    }
  }

  async function handleCheck() {
    setError(null);
    try {
      const result = await api.checkPractice(puzzle.id, grid);
      setIncorrectCells(result.incorrect_cells);
      setFeedback(feedbackFor(result));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Couldn't check your solution.");
    }
  }

  function handleChange(index, value) {
    setGrid((current) => withCell(current, index, value));
    // The last check no longer describes this cell.
    setIncorrectCells((cells) => cells.filter((cell) => cell !== index));
    setFeedback(null);
  }

  return (
    <div>
      <h2>Practice</h2>
      <p className="hint">Unlimited puzzles, no ranking. Good for warming up before the daily.</p>

      <div className="button-row">
        {DIFFICULTIES.map((d) => (
          <button key={d} className={difficulty === d ? "" : "secondary"} onClick={() => { setDifficulty(d); setConfirmingNew(false); }}>
            {d[0].toUpperCase() + d.slice(1)}
          </button>
        ))}
        <button className="secondary" onClick={handleNewPuzzleClick} disabled={loading}>
          {loading ? "Generating..." : puzzle ? "New puzzle" : "Start"}
        </button>
      </div>

      {confirmingNew && (
        <div className="confirm-banner" role="alert">
          <span>Start a new puzzle? What you've entered on this one will be lost.</span>
          <button onClick={handleNewPuzzle}>Start new puzzle</button>
          <button className="secondary" onClick={() => setConfirmingNew(false)}>Keep playing</button>
        </div>
      )}

      {error && <div className="error-banner">{error}</div>}

      {puzzle && (
        <>
          <SudokuBoard givens={puzzle.grid} value={grid} incorrectCells={incorrectCells} onChange={handleChange} />

          {feedback && <p className={`result ${feedback.good ? "good" : "bad"}`}>{feedback.text}</p>}

          <div className="actions">
            <button onClick={handleCheck}>Check solution</button>
          </div>
        </>
      )}
    </div>
  );
}
