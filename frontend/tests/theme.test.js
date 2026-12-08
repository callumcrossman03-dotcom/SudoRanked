import assert from "node:assert/strict";
import { test } from "node:test";
import { chooseTheme } from "../src/theme.js";

test("follows the computer's setting until the player chooses", () => {
  assert.equal(chooseTheme(null, true), "dark");
  assert.equal(chooseTheme(null, false), "light");
});

test("the player's choice wins over the computer's setting", () => {
  assert.equal(chooseTheme("light", true), "light");
  assert.equal(chooseTheme("dark", false), "dark");
});

test("an unrecognised saved value is ignored", () => {
  assert.equal(chooseTheme("purple", true), "dark");
});
