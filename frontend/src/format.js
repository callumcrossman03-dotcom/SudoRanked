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

// The backend sends UTC timestamps without a trailing "Z"; add it so the
// browser doesn't read them as local time.
export function parseUtc(isoString) {
  return new Date(isoString.endsWith("Z") ? isoString : isoString + "Z");
}
