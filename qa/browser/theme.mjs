// Dark mode and readability tests. node theme.mjs <screenshot dir>
import { start, sleep } from "./lib.mjs";
const shots = process.argv[2];
const t = await start();
const a = t.tab;
let passed = 0, failed = 0;
async function test(area, name, expected, run) {
  let ok = false, actual;
  try { [ok, actual] = await run(); } catch (e) { actual = "test could not run: " + e.message.split("\n")[0]; }
  ok ? passed++ : failed++;
  console.log(`${ok ? "PASS" : "FAIL"} | ${area} | ${name} | expected: ${expected} | actual: ${actual}`);
}
const system = (tab, scheme) => tab.send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-color-scheme", value: scheme }] });
const theme = (tab = a) => tab.js("document.documentElement.dataset.theme");
const background = (tab = a) => tab.js("getComputedStyle(document.body).backgroundColor");
const toggle = async (tab = a) => { await tab.js(`document.querySelector(".theme-toggle").click()`); await sleep(500); };

// Lowest contrast between any piece of text (or the toggle icon) and what is behind it.
const worstContrast = () => a.js(`(() => {
  const rgba = (c) => { const n = c.match(/[\\d.]+/g).map(Number); return [n[0], n[1], n[2], n[3] ?? 1]; };
  const over = (top, under) => [0, 1, 2].map((i) => top[i] * top[3] + under[i] * (1 - top[3])).concat(1);
  const lum = (c) => [0, 1, 2].map((i) => c[i] / 255).map((v) => v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)
    .reduce((s, v, i) => s + v * [0.2126, 0.7152, 0.0722][i], 0);
  const behind = (el) => { const layers = [];
    for (; el; el = el.parentElement) { const c = rgba(getComputedStyle(el).backgroundColor); if (c[3] > 0) layers.push(c); if (c[3] === 1) break; }
    return layers.reduceRight((under, top) => over(top, under), [255, 255, 255, 1]); };
  let worst = { ratio: 99 };
  for (const el of document.querySelectorAll("body *")) {
    const own = [...el.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim());
    const typed = el.tagName === "INPUT" && el.value;
    if (!(own || typed || el.matches(".theme-toggle")) || el.closest(".wordmark") || el.disabled || !el.getClientRects().length) continue;
    const back = behind(el), front = over(rgba(getComputedStyle(el).color), back);
    const [hi, lo] = [lum(front), lum(back)].sort((x, y) => y - x);
    const ratio = (hi + 0.05) / (lo + 0.05);
    if (ratio < worst.ratio) worst = { ratio, what: (el.textContent || el.value || el.className).trim().slice(0, 30) };
  }
  return worst;
})()`);
const hover = async (selector) => {
  const at = await a.js(`(() => { const r = document.querySelector(${JSON.stringify(selector)}).getBoundingClientRect(); return { x: r.x + r.width / 2, y: r.y + r.height / 2 }; })()`);
  await a.send("Input.dispatchMouseEvent", { type: "mouseMoved", ...at });
  await sleep(450);
};
const away = async () => { await a.send("Input.dispatchMouseEvent", { type: "mouseMoved", x: 2, y: 880 }); await sleep(450); };

await system(a, "light"); await a.fresh();
await test("Dark mode", "first visit on a computer set to dark", "starts dark", async () => {
  await system(a, "dark"); await a.fresh();
  return [(await theme()) === "dark" && (await background()) === "rgb(18, 24, 32)", `${await theme()} theme`];
});
await test("Dark mode", "first visit on a computer set to light", "starts light", async () => {
  await system(a, "light"); await a.fresh();
  return [(await theme()) === "light", `${await theme()} theme`];
});
await test("Dark mode", "press the moon button while logged out, then refresh", "stays dark", async () => {
  await toggle(); const first = await theme(); await a.reload();
  return [first === "dark" && (await theme()) === "dark", `${await theme()} after refresh`];
});
await test("Dark mode", "choice against the computer's setting, after logging in and out", "choice kept", async () => {
  await a.signIn("demo_player"); const inside = await theme(); await a.click("Log out");
  return [inside === "dark" && (await theme()) === "dark", `${inside} logged in, ${await theme()} logged out`];
});
await test("Dark mode", "switch theme with a second tab open", "second tab follows", async () => {
  const b = await t.newTab(); await b.goto();
  await toggle(); await sleep(500);
  const mine = await theme(), theirs = await theme(b);
  await b.close(); await toggle();
  return [mine === theirs, `this tab ${mine}, other tab ${theirs}`];
});

// A solved day and a practice board with a wrong entry, so every colour is on screen.
await a.fresh(); await a.signUp("theme_tester");
for (const mode of ["light", "dark"]) {
  if ((await theme()) !== mode) await toggle();
  await test("Readability", `text contrast on every page, ${mode} mode`, "at least 4.5 to 1", async () => {
    const results = [];
    const measure = async (name) => {
      await away(); results.push({ name, ...(await worstContrast()) });
      if (shots) await a.shot(`${shots}/${mode}-${name}.png`);
    };
    await a.click("SudoRank");
    if (mode === "light") { await a.click("Start today's puzzle"); await sleep(1000); await a.fill(Array(81).fill(1)); await a.click("Submit solution"); }
    await measure("daily");
    if (mode === "light") { await a.click("Submit solution").catch(() => {}); await a.fill(t.solution()); await a.click("Submit solution"); await sleep(500); await measure("daily-solved"); }
    await a.click("Practice");
    if (!(await a.js(`!!document.querySelector(".sudoku-board")`))) { await a.click("Start"); await sleep(1200); }
    // one entry that is certainly wrong: a digit already given in the same row
    await a.js(`(() => { const cells = [...document.querySelectorAll(".sudoku-cell")];
      const i = cells.findIndex((c) => c.tagName === "INPUT"), row = cells.slice(i - i % 9, i - i % 9 + 9);
      const given = row.find((c) => c.tagName !== "INPUT").textContent;
      cells[i].dispatchEvent(new KeyboardEvent("keydown", { key: given, bubbles: true, cancelable: true })); })()`);
    await a.click("Check solution"); await measure("practice");
    await a.click("Leaderboard"); await measure("leaderboard");
    await a.click("My stats"); await measure("stats");
    await a.click("theme_tester");
    await a.setValue('input[name="current"]', "not-it-at-all"); await a.setValue('input[name="next"]', "abcdefgh"); await a.setValue('input[name="repeat"]', "abcdefgh");
    await a.submitForm(); await measure("account-error");
    const low = results.reduce((x, y) => (y.ratio < x.ratio ? y : x));
    return [low.ratio >= 4.5, `lowest ${low.ratio.toFixed(1)} to 1 ("${low.what}" on ${low.name}), ${results.length} screens`];
  });
  await test("Readability", `mouse over each header and page button, ${mode} mode`, "labels stay readable", async () => {
    await a.click("Leaderboard");
    const low = { ratio: 99 };
    const count = await a.js(`(() => { const b = [...document.querySelectorAll("button:not(.wordmark)")]; b.forEach((el, i) => el.dataset.probe = i); return b.length; })()`);
    for (let i = 0; i < count; i++) {
      await hover(`[data-probe="${i}"]`);
      const worst = await worstContrast();
      if (worst.ratio < low.ratio) Object.assign(low, worst);
    }
    if (shots) { await hover(`[data-probe="2"]`); await a.shot(`${shots}/${mode}-hover.png`); }
    await away();
    return [low.ratio >= 4.5, `lowest ${low.ratio.toFixed(1)} to 1 ("${low.what}"), ${count} buttons`];
  });
}

await test("Layout", "header with the new button, ordinary and 32-character names", "fits at every width", async () => {
  const problems = [];
  for (const name of ["demo_player", "a_very_long_username_of_32_chars"]) {
    await a.fresh();
    if (name === "demo_player") await a.signIn(name); else await a.signUp(name);
    for (const width of [1200, 900, 861, 860, 800, 761, 600, 480, 375, 320]) {
      await a.size(width); await sleep(300);
      const found = await a.js(`(() => {
        const out = [];
        if (document.documentElement.scrollWidth > ${width}) out.push("sideways scroll");
        const buttons = [...document.querySelectorAll(".navbar button")];
        for (const b of buttons) {
          const r = b.getBoundingClientRect();
          if (r.right > ${width} + 0.5 || r.left < -0.5) out.push((b.textContent || "toggle") + " off screen");
          if (b.scrollWidth > b.clientWidth + 1 && !b.matches(".account-tab")) out.push((b.textContent || "toggle") + " clipped");
          if (r.height > 48) out.push((b.textContent || "toggle") + " wraps");
        }
        const account = document.querySelector(".account-tab");
        if (account.textContent === "demo_player" && account.scrollWidth > account.clientWidth + 1) out.push("demo_player shortened");
        const tabs = document.querySelector(".navbar-tabs").getBoundingClientRect();
        const auth = document.querySelector(".navbar-auth").getBoundingClientRect();
        const sameRow = Math.abs((tabs.top + tabs.bottom) / 2 - (auth.top + auth.bottom) / 2) < 12;
        if (sameRow && auth.left < tabs.left) out.push("account controls before the tabs");
        return out;
      })()`);
      if (found.length) problems.push(`${width}px (${name.slice(0, 8)}): ${found.join(", ")}`);
      if (shots && name === "demo_player" && (width === 320 || width === 800 || width === 861)) await a.shot(`${shots}/header-${width}.png`);
    }
    await a.size(900);
  }
  return [problems.length === 0, problems.length ? problems.join("; ") : "20 width/name combinations fit"];
});
await test("Whole run", "errors in the browser console", "none", async () => [t.errors.length === 0, t.errors.length ? t.errors[0].split("\n")[0] : "none"]);
console.log(`\n${passed} passed, ${failed} failed, ${passed + failed} total`);
process.exit(0);
