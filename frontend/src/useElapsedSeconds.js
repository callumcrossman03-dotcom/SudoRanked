import { useEffect, useState } from "react";

// Drives the visible clock. Purely feedback for the player: the server stamps
// and computes the time that actually counts. `startedAtMs` is on this
// computer's clock, worked out from how long the server says it has run.
export function useElapsedSeconds(startedAtMs, running) {
  const [now, setNow] = useState(() => Date.now());

  useEffect(() => {
    if (!running) return;
    const tick = () => setNow(Date.now());
    const first = setTimeout(tick, 0);
    const interval = setInterval(tick, 1000);
    return () => {
      clearTimeout(first);
      clearInterval(interval);
    };
  }, [running, startedAtMs]);

  if (!running || startedAtMs == null) return 0;
  return (now - startedAtMs) / 1000;
}
