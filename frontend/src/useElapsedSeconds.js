import { useEffect, useState } from "react";
import { parseUtc } from "./format";

// Drives the visible clock. Purely feedback for the player: the server stamps
// and computes the time that actually counts.
export function useElapsedSeconds(startedAt, running) {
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
  }, [running, startedAt]);

  if (!running || !startedAt) return 0;
  return (now - parseUtc(startedAt).getTime()) / 1000;
}
