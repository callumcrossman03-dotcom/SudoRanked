export function formatElapsed(totalSeconds) {
  const s = Math.max(0, Math.floor(totalSeconds));
  const m = Math.floor(s / 60);
  const sec = s % 60;
  return `${String(m).padStart(2, "0")}:${String(sec).padStart(2, "0")}`;
}

// A puzzle date is a calendar day, so parse it without a timezone shift.
export function formatPuzzleDate(isoDate, options) {
  return new Date(isoDate + "T00:00:00").toLocaleDateString(undefined, options);
}

// A finished time to the hundredth, as the leaderboard ranks it: 03:48.25.
export function formatSolveTime(totalSeconds) {
  const hundredths = Math.round(totalSeconds * 100);
  const minutes = Math.floor(hundredths / 6000);
  const seconds = ((hundredths % 6000) / 100).toFixed(2);
  return `${String(minutes).padStart(2, "0")}:${seconds.padStart(5, "0")}`;
}
