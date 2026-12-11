// Browser tests of workflows and unexpected situations. node ui.mjs <screenshot dir>
import { start, sleep, API } from "./lib.mjs";

const shots = process.argv[2];
const t = await start();
const a = t.tab;
let passed = 0, failed = 0;
const extra = [];
const openTab = async (before) => { const tab = await t.newTab(before); extra.push(tab); return tab; };
async function test(area, name, expected, run) {
  let ok = false, actual;
  try { [ok, actual] = await run(); } catch (e) { actual = "test could not run: " + e.message.split("\n")[0]; }
  for (const tab of extra.splice(0)) await tab.close();
  ok ? passed++ : failed++;
  console.log(`${ok ? "PASS" : "FAIL"} | ${area} | ${name} | expected: ${expected} | actual: ${actual}`);
}
const secondsShown = async (tab) => {
  const [m, s] = (await tab.text(".daily-timer")).split(":").map(Number);
  return m * 60 + s;
};
const complete = (cells) => cells.length === 81 && cells.every(Boolean);

await test("Sign-up and login", "create an account in the form", "lands on today's puzzle", async () => {
  await a.fresh(); await a.signUp("tester_one");
  return [/Everyone plays/.test(await a.text()), await a.heading()];
});
await test("Sign-up and login", "wrong password", "message, still on the form", async () => {
  await a.fresh(); await a.signIn("tester_one", "not-the-password");
  const shown = await a.text();
  return [/Incorrect username or password/.test(shown), shown.split("\n").find((l) => /Incorrect/.test(l)) ?? shown.slice(0, 60)];
});
await test("Sign-up and login", "six wrong passwords in a row", "told to wait, and the right password is refused too", async () => {
  await fetch(API + "/api/auth/register", { method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username: "lockout_victim", password: "correct-horse-1" }) });
  for (let i = 0; i < 6; i++) { await a.fresh(); await a.signIn("lockout_victim", `wrong-guess-${i}`); }
  const wrongNow = await a.text();
  await a.fresh(); await a.signIn("lockout_victim", "correct-horse-1");
  const rightNow = await a.text();
  if (shots) await a.shot(`${shots}/lockout.png`);
  const wait = rightNow.split("\n").find((l) => /Too many/.test(l)) ?? rightNow.slice(0, 60);
  return [/Too many login attempts/.test(wrongNow) && /Too many login attempts/.test(rightNow) && /Log in|Sign in/i.test(await a.heading()), wait];
});
await test("Sign-up and login", "two-character username in the form", "browser blocks it", async () => {
  await a.fresh(); await a.click("Create an account");
  for (const [field, typed] of [["username", "ab"], ["new-password", "demo-pass-123"]]) {  // real typing
    await a.js(`document.querySelector('input[autocomplete="${field}"]').focus()`);
    await a.send("Input.insertText", { text: typed });
  }
  await a.submitForm();
  const valid = await a.js(`document.querySelector("form").checkValidity()`);
  return [!valid && /Create an account/.test(await a.heading()), valid ? "submitted" : "form refused to submit"];
});

await a.fresh(); await a.signIn("tester_one");
await test("Daily puzzle", "press Start", "curtains open on a playable board", async () => {
  await a.click("Start today's puzzle"); await sleep(1200);
  const inputs = await a.js(`document.querySelectorAll("input.sudoku-cell:not(:disabled)").length`);
  return [inputs > 0, `${inputs} cells to fill`];
});
await test("Daily puzzle", "type letters and symbols into a cell", "ignored", async () => {
  await a.js(`document.querySelector("input.sudoku-cell").focus()`);
  for (const key of ["a", "-", "!"]) await a.send("Input.insertText", { text: key });
  await sleep(300);
  const value = await a.js(`document.querySelector("input.sudoku-cell").value`);
  return [value === "", `cell holds "${value}"`];
});
await test("Daily puzzle", "submit with the wrong numbers", "told a number is wrong", async () => {
  await a.fill(Array(81).fill(1)); await a.click("Submit solution");
  const shown = await a.text();
  return [/at least one number is wrong/.test(shown), /Not quite[^\n]*/.exec(shown)?.[0] ?? "no message"];
});
await test("Daily puzzle", "submit with one square left empty", "told the board is not full, not that it is wrong", async () => {
  const unfinished = t.solution();
  const editable = await a.js(`[...document.querySelectorAll(".sudoku-cell")].findIndex(c => c.tagName === "INPUT")`);
  unfinished[editable] = 0; await a.fill(unfinished); await a.click("Submit solution");
  const shown = await a.text();
  return [/1 square is still empty/.test(shown) && !/number is wrong/.test(shown), /The board isn't full[^\n]*/.exec(shown)?.[0] ?? "no message"];
});
await test("Daily puzzle", "refresh in the middle of a solve", "entries and clock kept", async () => {
  const before = await a.board(), seconds = await secondsShown(a);
  await a.reload();
  const same = JSON.stringify(before) === JSON.stringify(await a.board());
  return [same && (await secondsShown(a)) >= seconds, `entries ${same ? "kept" : "lost"}, clock ${await a.text(".daily-timer")}`];
});
await test("Error handling", "connection lost when submitting", "clear message, entries kept", async () => {
  const before = await a.board();
  await a.online(false); await a.click("Submit solution");
  const shown = await a.text();
  if (shots) await a.shot(`${shots}/offline-submit.png`);
  const kept = JSON.stringify(before) === JSON.stringify(await a.board());
  await a.online(true);
  return [/Can't reach the server/.test(shown) && kept, `${/Can't reach/.test(shown) ? "\"Can't reach the server\"" : "no message"}, entries ${kept ? "kept" : "lost"}`];
});
await test("Error handling", "submit again once reconnected", "accepted", async () => {
  await a.fill(t.solution()); await a.click("Submit solution");
  return [/Solved in/.test(await a.text()), /Solved in [\d:]+/.exec(await a.text())?.[0] ?? "not accepted"];
});

await test("Navigation", "tab title names the page", "changes with the page", async () => {
  const titles = [];
  for (const button of ["Practice", "Leaderboard", "My stats"]) { await a.click(button); titles.push(await a.js("document.title")); }
  return [titles.join("|") === "Practice - SudoRank|Leaderboard - SudoRank|My stats - SudoRank", titles.join(" | ")];
});
await test("Navigation", "open every page from the header", "each page loads", async () => {
  const seen = [];
  for (const [button, title] of [["Practice", "Practice"], ["Leaderboard", "Leaderboard"], ["My stats", "My stats"], ["tester_one", "Account"]]) {
    await a.click(button); seen.push((await a.heading()) === title);
  }
  await a.click("SudoRank"); seen.push(/Everyone plays/.test(await a.text()));
  return [seen.every(Boolean), `${seen.filter(Boolean).length} of ${seen.length} loaded`];
});
await test("Navigation", "switch Today, All-time, Today, then leave", "no blank screen", async () => {
  await a.click("Leaderboard"); await a.click("All-time"); await a.click("Today"); await a.click("My stats");
  return [(await a.heading()) === "My stats", (await a.heading()) || "blank screen"];
});
await test("Navigation", "refresh while on the leaderboard", "stays on the leaderboard", async () => {
  await a.click("Leaderboard"); await a.reload();
  const title = await a.heading();
  return [title === "Leaderboard", title === "Leaderboard" ? "stayed" : `sent to "${title}"`];
});
await test("Navigation", "browser Back button", "returns to the previous page", async () => {
  await a.fresh(); await a.signIn("tester_one");
  await a.click("Leaderboard"); await a.click("My stats");
  await a.js("history.back()"); await sleep(1500);
  const url = await a.js("location.href"), title = url.startsWith("http") ? await a.heading() : "";
  return [title === "Leaderboard", title ? `showed "${title}"` : "left the app completely"];
});
await test("Leaderboard", "how solve times are written", "minutes and seconds, like the rest of the app", async () => {
  await a.goto(); await a.click("Leaderboard");
  const times = await a.js(`[...document.querySelectorAll(".data-table tbody tr td:nth-child(3)")].map(td => td.innerText)`);
  if (shots) await a.shot(`${shots}/leaderboard-times.png`);
  return [times.length > 0 && times.every((x) => x.includes(":")), times.join(", ")];
});

await test("Two tabs", "solve in one tab, then submit in the other", "second tab shows the finished board", async () => {
  await a.fresh(); await a.signUp("tester_two"); await a.click("Start today's puzzle"); await sleep(1000);
  const b = await openTab(); await b.goto();
  await b.fill(t.solution()); await b.click("Submit solution");
  await a.click("Submit solution");
  const cells = await a.board(), solved = /Solved in/.test(await a.text());
  if (shots) await a.shot(`${shots}/two-tabs-submit.png`);
  return [solved && complete(cells), `${solved ? "says Solved" : "not marked solved"} with ${cells.filter((c) => !c).length} cells empty`];
});
await test("Two tabs", "solve in one tab, then press Start in the other", "second tab shows the finished board", async () => {
  await a.fresh(); await a.signUp("tester_three");
  const b = await openTab(); await b.goto();
  await b.click("Start today's puzzle"); await sleep(1000); await b.fill(t.solution()); await b.click("Submit solution");
  await a.click("Start today's puzzle");
  const shown = await a.text(), solved = /Solved in/.test(shown);
  if (shots) await a.shot(`${shots}/two-tabs-start.png`);
  return [solved && complete(await a.board()), solved ? "shows the solved board" : `error "${shown.split("\n").find((l) => /already/.test(l)) ?? "?"}" with the Start button still there`];
});
await test("Two tabs", "log in as someone else in another tab", "first tab stops showing the old player", async () => {
  await a.fresh(); await a.signIn("tester_one");
  const b = await openTab(); await b.goto(); await b.click("Log out"); await b.signIn("maya");
  await sleep(1500);
  const header = await a.text(".navbar-auth");
  await a.click("My stats");
  const rows = await a.js(`document.querySelectorAll(".data-table tbody tr").length`);
  if (shots) await a.shot(`${shots}/two-tabs-account.png`);
  const stale = header.includes("tester_one") && rows > 1;
  return [!stale, stale ? `header says tester_one but shows maya's ${rows} solves` : `header shows "${header.split("\n")[0]}"`];
});

await test("Timer", "player's computer clock is 5 minutes fast", "timer starts near 00:00", async () => {
  await a.fresh(); await a.signUp("tester_four");
  const b = await openTab("const real = Date.now.bind(Date); Date.now = () => real() + 300000;");
  await b.goto(); await b.click("Start today's puzzle"); await sleep(1200);
  const seconds = await secondsShown(b);
  if (shots) await b.shot(`${shots}/clock-skew.png`);
  return [seconds < 15, `showed ${await b.text(".daily-timer")} a few seconds after Start`];
});

await test("Practice", "check an unfinished puzzle", "blank cells not marked wrong", async () => {
  await a.fresh(); await a.signIn("tester_one"); await a.click("Practice"); await a.click("Start"); await sleep(1200);
  await a.click("Check solution");
  const red = await a.js(`document.querySelectorAll(".sudoku-cell.incorrect").length`);
  return [red === 0 && /still empty/.test(await a.text()), `${red} cells marked red`];
});
await test("Practice", "new puzzle while one has entries", "asks first; Keep playing changes nothing; confirming replaces it", async () => {
  await a.fresh(); await a.signIn("tester_one"); await a.click("Practice");
  await a.click((await a.text()).includes("New puzzle") ? "New puzzle" : "Start"); await sleep(1200);
  const original = await a.board(); const mine = [...original]; mine[original.findIndex((v, i) => v === 0)] = 5; await a.fill(mine);
  const withEntry = JSON.stringify(await a.board());
  await a.click("New puzzle"); const asked = /will be lost/.test(await a.text());
  await a.click("Keep playing"); const unchanged = JSON.stringify(await a.board()) === withEntry && !/will be lost/.test(await a.text());
  await a.click("New puzzle"); await a.click("Start new puzzle"); await sleep(1200);
  const replaced = JSON.stringify(await a.board()) !== withEntry;
  await a.click("New puzzle"); await sleep(1200);  // nothing entered now: no question
  const noQuestion = !/will be lost/.test(await a.text());
  return [asked && unchanged && replaced && noQuestion, `asked ${asked}, kept on Keep playing ${unchanged}, replaced on confirm ${replaced}, no question when empty ${noQuestion}`];
});
await test("Practice", "damaged saved data in the browser", "page still works", async () => {
  await a.js(`(() => { const id = Object.keys(localStorage).find(k => k.startsWith("sudorank_practice:"));
    const junk = "x".repeat(81); localStorage.setItem(id, JSON.stringify({ puzzle: { id: 1, difficulty: "easy", grid: junk }, grid: junk })); })()`);
  const before = t.errors.length;
  await a.goto(); await a.click("Practice");
  const title = await a.heading().catch(() => "");
  const crashed = t.errors.length > before;
  t.errors.splice(before); // counted by this test, not by the final one
  return [title === "Practice" && !crashed, title === "Practice" ? "page shown" : "blank screen"];
});

await test("Readability", "mouse over a header tab", "label stays readable (4.5 to 1 or better)", async () => {
  await a.fresh(); await a.signIn("demo_player");
  const at = await a.js(`(() => { const r = [...document.querySelectorAll(".navbar button")].find(b => b.textContent.trim() === "Practice").getBoundingClientRect(); return { x: r.x + r.width / 2, y: r.y + r.height / 2 }; })()`);
  await a.send("Input.dispatchMouseEvent", { type: "mouseMoved", ...at }); await sleep(600);
  const ratio = await a.js(`(() => {
    const rgb = (c) => c.match(/[\\d.]+/g).map(Number);
    const lum = (c) => c.slice(0, 3).map((v) => v / 255).map((v) => v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)
      .reduce((s, v, i) => s + v * [0.2126, 0.7152, 0.0722][i], 0);
    const el = [...document.querySelectorAll(".navbar button")].find(b => b.textContent.trim() === "Practice");
    const front = rgb(getComputedStyle(el).color);
    let back = rgb(getComputedStyle(el).backgroundColor);
    const alpha = back[3] ?? 1, under = rgb(getComputedStyle(el.closest(".navbar")).backgroundColor);
    back = [0, 1, 2].map((i) => back[i] * alpha + under[i] * (1 - alpha));
    const [hi, lo] = [lum(front), lum(back)].sort((x, y) => y - x);
    return (hi + 0.05) / (lo + 0.05);
  })()`);
  if (shots) await a.shot(`${shots}/hover.png`);
  await a.send("Input.dispatchMouseEvent", { type: "mouseMoved", x: 2, y: 880 });
  return [ratio >= 4.5, `contrast ${ratio.toFixed(1)} to 1`];
});

await test("Layout", "narrow phone widths", "no sideways scrolling", async () => {
  await a.js("localStorage.clear()"); await a.fresh(); await a.signIn("demo_player");
  const wide = [];
  for (const width of [900, 760, 600, 375, 320]) {
    await a.size(width);
    for (const page of ["SudoRank", "Practice", "Leaderboard", "My stats", "demo_player"]) {
      await a.click(page);
      if (await a.js(`document.documentElement.scrollWidth > ${width}`)) wide.push(`${page}@${width}`);
    }
  }
  await a.size(900);
  return [wide.length === 0, wide.length ? `overflow: ${wide.join(", ")}` : "25 page/width combinations fit"];
});
// Earlier features, to catch anything this sprint's changes broke.
await test("Earlier features", "arrow keys and typing over a digit", "moves between cells and replaces", async () => {
  await a.fresh(); await a.signUp("tester_five"); await a.click("Practice"); await a.click("Start"); await sleep(1200);
  const press = async (key) => {
    await a.send("Input.dispatchKeyEvent", { type: key.length === 1 ? "keyDown" : "rawKeyDown", key, text: key.length === 1 ? key : undefined,
      windowsVirtualKeyCode: { ArrowRight: 39, ArrowLeft: 37 }[key] ?? key.charCodeAt(0) });
    await a.send("Input.dispatchKeyEvent", { type: "keyUp", key }); await sleep(150);
  };
  await a.js(`document.querySelector("input.sudoku-cell").focus()`);
  await press("4"); await press("7");
  const replaced = await a.js(`document.querySelector("input.sudoku-cell").value`);
  await press("ArrowRight");
  const moved = await a.js(`document.activeElement !== document.querySelector("input.sudoku-cell")`);
  return [replaced === "7" && moved, `typed 4 then 7, cell shows ${replaced}; arrow ${moved ? "moved" : "did not move"}`];
});
await test("Earlier features", "practice puzzle after a refresh", "kept", async () => {
  const before = await a.board(); await a.reload();
  if ((await a.heading()) !== "Practice") await a.click("Practice");
  const same = JSON.stringify(before) === JSON.stringify(await a.board());
  return [same, same ? "kept" : "lost"];
});
await test("Earlier features", "change password, then use the old one", "old password refused", async () => {
  await a.click("tester_five");
  await a.setValue('input[name="current"]', "demo-pass-123");
  await a.setValue('input[name="next"]', "second-pass-456"); await a.setValue('input[name="repeat"]', "second-pass-456");
  await a.submitForm();
  const changed = /Password changed/.test(await a.text());
  await a.click("Log out"); await a.signIn("tester_five", "demo-pass-123");
  const refused = /Incorrect username or password/.test(await a.text());
  await a.signIn("tester_five", "second-pass-456");
  const accepted = !/Incorrect/.test(await a.text());
  return [changed && refused && accepted, `changed ${changed}, old refused ${refused}, new accepted ${accepted}`];
});
await test("Error handling", "login expires while playing", "explained, back to the login form", async () => {
  await a.goto(); await a.js(`localStorage.setItem("sudorank_token", "expired.or.invalid")`);
  await a.click("My stats");
  const shown = await a.text();
  return [/session expired/i.test(shown), /session expired/i.test(shown) ? "\"Your session expired\"" : shown.slice(0, 60)];
});

await test("Whole run", "errors in the browser console", "none", async () => [t.errors.length === 0, t.errors.length ? t.errors[0].split("\n")[0] : "none"]);

console.log(`\n${passed} passed, ${failed} failed, ${passed + failed} total`);
process.exit(0);
