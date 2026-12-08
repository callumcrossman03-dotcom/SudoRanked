import assert from "node:assert/strict";
import { beforeEach, test } from "node:test";
import { loadPractice, restoreGrid, saveGrid, savePractice } from "../src/progress.js";

// Stands in for the browser's storage.
const store = new Map();
globalThis.localStorage = {
  getItem: (key) => store.get(key) ?? null,
  setItem: (key, value) => store.set(key, String(value)),
};
beforeEach(() => store.clear());

const puzzle = [5, ...Array(80).fill(0)];
const typed = [5, 3, ...Array(79).fill(0)];
const today = { puzzle_date: "2026-01-02", grid: puzzle };

test("nothing is shown while the numbers are withheld", () => {
  assert.equal(restoreGrid(1, { puzzle_date: "2026-01-02", grid: null }), null);
});

test("saved entries come back for the same player and day only", () => {
  saveGrid(1, today.puzzle_date, typed);
  assert.deepEqual(restoreGrid(1, today), typed);
  assert.deepEqual(restoreGrid(2, today), puzzle);
  assert.deepEqual(restoreGrid(1, { ...today, puzzle_date: "2026-01-03" }), puzzle);
});

test("a solved puzzle shows the solution over saved entries", () => {
  saveGrid(1, today.puzzle_date, typed);
  const solution = Array(81).fill(1);
  assert.deepEqual(restoreGrid(1, { ...today, solution }), solution);
});

test("damaged or edited daily saves are ignored", () => {
  for (const damaged of ["not json", '"x"', "[1,2,3]", JSON.stringify("5".repeat(81)), JSON.stringify([5, 99, ...Array(79).fill(0)])]) {
    localStorage.setItem("sudorank_progress:1:2026-01-02", damaged);
    assert.deepEqual(restoreGrid(1, today), puzzle, damaged);
  }
});

test("a practice puzzle is restored", () => {
  savePractice(1, { id: 7, difficulty: "easy", grid: puzzle }, typed);
  assert.deepEqual(loadPractice(1).grid, typed);
});

test("a damaged practice save is ignored", () => {
  const junk = "x".repeat(81);
  for (const damaged of ["{", "null", JSON.stringify({ puzzle: { id: 1, grid: junk }, grid: junk })]) {
    localStorage.setItem("sudorank_practice:1", damaged);
    assert.equal(loadPractice(1), null, damaged);
  }
});
