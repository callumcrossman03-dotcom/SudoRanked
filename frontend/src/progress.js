// In-progress entries are kept in this browser so switching tabs or refreshing
// doesn't wipe them while the server's clock keeps running.

const keyFor = (userId, puzzleDate) => `sudorank_progress:${userId}:${puzzleDate}`;

// Saved data can be damaged or edited, so check its shape before showing it.
const isGrid = (value) =>
  Array.isArray(value) && value.length === 81 && value.every((n) => Number.isInteger(n) && n >= 0 && n <= 9);

// The grid to show for a daily puzzle response: the solution once solved, else
// saved entries if there are any, else the bare puzzle. Null while the numbers
// are still withheld.
export function restoreGrid(userId, { puzzle_date, grid, solution }) {
  if (!grid) return null;
  if (solution) return [...solution];
  try {
    const saved = JSON.parse(localStorage.getItem(keyFor(userId, puzzle_date)));
    // Only trust a save that matches this puzzle's givens.
    if (isGrid(saved) && grid.every((given, i) => given === 0 || saved[i] === given)) {
      return saved;
    }
  } catch {
    // Unreadable save: fall back to the bare puzzle.
  }
  return [...grid];
}

export function saveGrid(userId, puzzleDate, grid) {
  localStorage.setItem(keyFor(userId, puzzleDate), JSON.stringify(grid));
}

const practiceKey = (userId) => `sudorank_practice:${userId}`;

// The practice puzzle in progress, as { puzzle, grid }, or null.
export function loadPractice(userId) {
  try {
    const saved = JSON.parse(localStorage.getItem(practiceKey(userId)));
    if (Number.isInteger(saved?.puzzle?.id) && isGrid(saved.puzzle.grid) && isGrid(saved.grid)) return saved;
  } catch {
    // Unreadable save: start fresh.
  }
  return null;
}

export function savePractice(userId, puzzle, grid) {
  localStorage.setItem(practiceKey(userId), JSON.stringify({ puzzle, grid }));
}
