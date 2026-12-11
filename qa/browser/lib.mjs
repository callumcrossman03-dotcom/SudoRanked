// Starts a throwaway backend + frontend + headless Chrome, and stops them on exit.
import { spawn, execFileSync } from "node:child_process";
import { writeFileSync, rmSync, openSync, mkdirSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

export const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
// Normally the scripts start their own backend and frontend. To test a copy that is
// already running (for example the unzipped release), set SUDORANK_QA_TARGET to its
// address and SUDORANK_QA_DATABASE_URL to its database file.
const TARGET = process.env.SUDORANK_QA_TARGET;
export const APP = TARGET ?? "http://localhost:5174";
export const API = TARGET ?? "http://127.0.0.1:8001";
const REPO = process.env.SUDORANK_REPO ?? path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
const HERE = path.join(tmpdir(), "sudorank-qa");
mkdirSync(HERE, { recursive: true });
const PYTHON = process.env.SUDORANK_PYTHON ?? `${REPO}/backend/venv/bin/python`;
const CHROME = process.env.CHROME_PATH ?? "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
// Database for the throwaway backend (erased first). Default: a temporary SQLite file.
const DB_ENV = { ...process.env, SUDORANK_QA_DATABASE_URL: process.env.SUDORANK_QA_DATABASE_URL ?? `sqlite:///${HERE}/ui.db` };
const up = (url) => fetch(url).then(() => true).catch(() => false);

export async function start() {
  for (const url of TARGET ? ["http://127.0.0.1:9333/json"] : [`${API}/api/health`, APP, "http://127.0.0.1:9333/json"]) {
    if (await up(url)) throw new Error(`${url} is already in use; refusing to test against it.`);
  }
  if (TARGET && !(await up(`${TARGET}/api/health`))) throw new Error(`Nothing is running at ${TARGET}.`);
  if (!TARGET) execFileSync(PYTHON, [`${REPO}/qa/db_tool.py`, "reset"], { env: DB_ENV });
  rmSync(`${HERE}/profile`, { recursive: true, force: true });
  const log = openSync(`${HERE}/servers.log`, "w");
  const children = [
    ...(TARGET ? [] : [
      spawn(PYTHON, [`${REPO}/qa/browser/server.py`], { env: DB_ENV, stdio: ["ignore", log, log] }),
      spawn(`${REPO}/frontend/node_modules/.bin/vite`, ["--port", "5174", "--strictPort"],
        { cwd: `${REPO}/frontend`, env: { ...process.env, VITE_API_BASE_URL: API }, stdio: ["ignore", log, log] }),
    ]),
    spawn(CHROME,
      ["--headless=new", "--remote-debugging-port=9333", `--user-data-dir=${HERE}/profile`, "--hide-scrollbars", "about:blank"], { stdio: "ignore" }),
  ];
  const stop = () => children.forEach((c) => c.kill());
  process.on("exit", stop);
  for (let i = 0; i < 100; i++) {
    if ((await up(`${API}/api/health`)) && (await up(APP)) && (await up("http://127.0.0.1:9333/json"))) break;
    await sleep(200);
  }
  const errors = [];
  const first = (await fetch("http://127.0.0.1:9333/json").then((r) => r.json())).find((t) => t.type === "page");
  const tab = await attach(first, errors);
  const newTab = async (before) => {
    const { result } = await tab.send("Target.createTarget", { url: "about:blank" });
    const list = await fetch("http://127.0.0.1:9333/json").then((r) => r.json());
    const other = await attach(list.find((t) => t.id === result.targetId), errors);
    if (before) await other.send("Page.addScriptToEvaluateOnNewDocument", { source: before });
    return other;
  };
  const solution = () => JSON.parse(execFileSync(PYTHON, [`${REPO}/qa/db_tool.py`, "solution"], { env: DB_ENV, encoding: "utf8" }));
  return { tab, newTab, errors, solution, stop };
}

async function attach(target, errors) {
  const ws = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((r) => (ws.onopen = r));
  let id = 0;
  const pending = new Map();
  ws.onmessage = (m) => {
    const d = JSON.parse(m.data);
    if (d.id) pending.get(d.id)?.(d);
    if (d.method === "Runtime.exceptionThrown") errors.push(d.params.exceptionDetails.exception?.description ?? d.params.exceptionDetails.text);
  };
  const send = (method, params = {}) => new Promise((r) => { pending.set(++id, r); ws.send(JSON.stringify({ id, method, params })); });
  const js = async (expression) => {
    const r = await send("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true });
    if (r.result.exceptionDetails) throw new Error(r.result.exceptionDetails.exception?.description);
    return r.result.result.value;
  };
  const size = (w, h = 900) => send("Emulation.setDeviceMetricsOverride", { width: w, height: h, deviceScaleFactor: 2, mobile: w < 500 });
  const shot = async (path) => {
    await sleep(600);
    const r = await send("Page.captureScreenshot", { format: "png", captureBeyondViewport: true });
    writeFileSync(path, Buffer.from(r.result.data, "base64"));
  };
  const goto = async (url = APP) => { await send("Page.navigate", { url }); await sleep(1800); };
  const reload = async () => { await send("Page.reload"); await sleep(1800); };
  const click = async (text) => {
    await js(`(() => { const b = [...document.querySelectorAll("button")].find(b => b.textContent.trim() === ${JSON.stringify(text)});
      if (!b) throw new Error("No button " + ${JSON.stringify(text)}); b.click(); })()`);
    await sleep(1300);
  };
  const setValue = (selector, value) => js(`(() => { const el = document.querySelector(${JSON.stringify(selector)});
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set.call(el, ${JSON.stringify(value)});
    el.dispatchEvent(new Event("input", { bubbles: true })); })()`);
  const text = (selector = "main") => js(`document.querySelector(${JSON.stringify(selector)})?.innerText ?? ""`);
  const heading = () => js(`document.querySelector("main h2")?.innerText ?? ""`);
  const submitForm = async () => { await js(`document.querySelector("form").requestSubmit()`); await sleep(1700); };
  const signIn = async (username, password = "demo-pass-123") => {
    await setValue('input[autocomplete="username"]', username);
    await setValue('input[type="password"]', password);
    await submitForm();
  };
  const signUp = async (username, password = "demo-pass-123") => { await click("Create an account"); await signIn(username, password); };
  // Forget any saved login and show the app logged out.
  const fresh = async () => { await goto(); await js("localStorage.clear()"); await reload(); };
  const board = () => js(`[...document.querySelectorAll(".sudoku-cell")].map(c => Number(c.tagName === "INPUT" ? c.value : c.textContent) || 0)`);
  // Send the key to each cell that can be typed in, as a player would.
  const fill = async (values) => {
    await js(`(() => { const values = ${JSON.stringify(values)};
      [...document.querySelectorAll(".sudoku-cell")].forEach((c, i) => { if (c.tagName === "INPUT")
        c.dispatchEvent(new KeyboardEvent("keydown", { key: String(values[i]), bubbles: true, cancelable: true })); }); })()`);
    await sleep(500);
  };
  const online = async (yes) => {
    await send("Network.enable");
    await send("Network.emulateNetworkConditions", { offline: !yes, latency: 0, downloadThroughput: -1, uploadThroughput: -1 });
  };
  await send("Runtime.enable"); await send("Page.enable"); await size(900);
  if (process.env.SCHEME) await send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-color-scheme", value: process.env.SCHEME }] });
  const close = async () => { await send("Page.close"); ws.close(); };
  return { close, send, js, size, shot, goto, reload, click, setValue, text, heading, submitForm, signIn, signUp, fresh, board, fill, online };
}
