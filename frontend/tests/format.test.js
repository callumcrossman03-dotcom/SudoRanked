import assert from "node:assert/strict";
import { test } from "node:test";
import { formatElapsed, formatSolveTime } from "../src/format.js";

test("the running clock shows whole minutes and seconds", () => {
  assert.equal(formatElapsed(0), "00:00");
  assert.equal(formatElapsed(59.9), "00:59");
  assert.equal(formatElapsed(4000), "66:40");
  assert.equal(formatElapsed(-5), "00:00");
});

test("a finished time is written to the hundredth", () => {
  assert.equal(formatSolveTime(8.96), "00:08.96");
  assert.equal(formatSolveTime(228), "03:48.00");
  assert.equal(formatSolveTime(59.999), "01:00.00"); // never "00:60.00"
});
