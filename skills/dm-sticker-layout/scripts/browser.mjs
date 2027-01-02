#!/usr/bin/env node
import { spawn } from "node:child_process";
import { existsSync, mkdirSync, readdirSync, readFileSync, realpathSync, rmSync, writeFileSync } from "node:fs";
import { homedir } from "node:os";
import { basename, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const START_URL = "https://foto.dm.de/onsite/freiform-sticker-konfigurator.html";
const EDITOR_PAGE = "/onsite/editor.html";
const STORE_PAGE = "/checkout.html#/on-site";
const SHEET_RATIO = (152.125 + 4) / (100.987 + 4);
const EDITOR_SCRIPT = fileURLToPath(new URL("./editor.js", import.meta.url));
const PROFILE = process.env.DM_BROWSER_PROFILE || join(homedir(), ".cache", "dm-sticker-layout", "browser");
const PORT_FILE = join(PROFILE, "DevToolsActivePort");
const UPLOAD_INPUTS = [".panel-toolbar-button.ed-cw-file-select input[type=file]", "input[type=file]"];
const START_TIMEOUT_MS = 20000;
const LOAD_TIMEOUT_MS = 45000;
const COMMAND_TIMEOUT_MS = 120000;
const CLOSE_TIMEOUT_MS = 10000;
const CHOOSE_STORE = {
  next: "Send tellUser to the user in their language. After they answer, run the same place command again. It continues in that window.",
  tellUser: "A separate dm window is open and asks for your store. Please choose it there and click Übernehmen, then tell me. dm remembers it for the next sheets.",
};
const SHEET_READY = {
  next: "Compare the saved picture with the sheet preview from compose.py. Report everything in problems. Once all sheets are placed, end your answer with tellUser in the user's language, also when this was only a test.",
  tellUser: [
    "Your sheet is waiting in the separate dm window. Keep that window open, because the draft exists only there. To order:",
    "1. Check the picture and click In den Warenkorb. With several sheets, do this in every tab.",
    "2. In Warenkorb, set the number of copies under Menge.",
    "3. Click Zur Kasse and sign in or register.",
    "4. Check the store, the total and that it still says Express, then order and pay.",
    "5. Use the code from dm's confirmation at the photo station in the store.",
  ],
};
const BLANK_DRAFT = "!document.querySelector('.sg-cw-select-photo-itembox, cw-preview')";
const USAGE = `Drive a separate Chrome window for dm's sticker editor. Needs Node 22 or newer and Chrome, Edge, Brave or Chromium.

  node browser.mjs place LAYERS VORSCHAU.png
                                            put one packed sheet into a new dm draft, put back the artwork dm
                                            damages, open Vorschau and save a picture of it
  node browser.mjs open [URL]               open the window, or a new tab in it, and print the tab id
  node browser.mjs tabs                     list the open tabs
  node browser.mjs run TAB 'EXPRESSION'     run JavaScript in the page, with editor.js loaded as dmSticker
  node browser.mjs upload TAB FILE...       add files to the page's photo upload
  node browser.mjs screenshot TAB OUT.png   save what the tab shows
  node browser.mjs close                    close the window

LAYERS is the *-layers folder from compose.py. place orders nothing and adds nothing to the basket.
Add --allow-rectangles A.png,B.png only for stickers whose solid background the user confirmed.
The commands only work on dm.de pages. Set CHROME_PATH if no browser is found.`;

const commands = { place, open, tabs, run, upload, screenshot, close };

export function isDmPage(url) {
  const { protocol, hostname } = new URL(url);
  return /^https?:$/.test(protocol) && (hostname === "dm.de" || hostname.endsWith(".dm.de"));
}

async function place(folder, output, option, names = "") {
  if (!folder || !output || (option && option !== "--allow-rectangles")) throw new Error("Use: place LAYERS VORSCHAU.png");
  const layers = readdirSync(folder).filter(name => /\.png$/i.test(name)).sort().map(name => resolve(folder, name));
  checkLayers(layers);
  const filenames = layers.map(path => basename(path));
  const allowRectangles = names.split(",").filter(Boolean);
  const unfinished = await findUnfinishedDraft();
  const tab = unfinished || (await open()).tab;
  return withPage(tab, async send => {
    await send("Page.bringToFront");
    if (!unfinished) {
      await loadEditorScript(send);
      await evaluate(send, "await dmSticker.continueToEditor()");
    }
    if (await waitForEditorOrStore(send) === STORE_PAGE) return { tab, placed: false, problems: ["dm asks for a store first."], ...CHOOSE_STORE };
    await evaluate(send, "await dmSticker.waitUntilReady()");
    const { method, canRestoreArtwork, stateMissing } = await evaluate(send, "await dmSticker.preflight()");
    if (method !== "state" || !canRestoreArtwork) {
      return { tab, placed: false, problems: [`dm changed its editor, so damaged artwork cannot be put back. Missing: ${stateMissing.join(", ")}`] };
    }
    await uploadFiles(send, layers);
    const sheet = await evaluate(send, `await dmSticker.placeSheet(${JSON.stringify(filenames)}, ${JSON.stringify({ method, allowRectangles })})`);
    await evaluate(send, "await dmSticker.openPreview()");
    return { tab, placed: true, problems: sheetProblems(sheet), artworkChecks: sheet.artworkChecks, ...await capture(send, output), ...SHEET_READY };
  });
}

async function open(url = START_URL) {
  if (!isDmPage(url)) throw new Error("Only dm.de pages can be opened.");
  if (!await isRunning()) await launch();
  const tab = await request(`/json/new?${encodeURIComponent(url)}`, "PUT");
  const blank = (await pages()).filter(page => page.url === "about:blank" && page.id !== tab.id);
  await withSocket(tab.webSocketDebuggerUrl, async send => {
    for (const { id } of blank) await send("Target.closeTarget", { targetId: id });
    await waitUntilLoaded(send);
  });
  return { tab: tab.id, url };
}

async function tabs() {
  return (await pages()).map(({ id, title, url }) => ({ tab: id, title, url }));
}

async function run(id, expression) {
  if (!expression) throw new Error("Pass the JavaScript to run.");
  return withPage(id, async send => {
    await loadEditorScript(send);
    return evaluate(send, expression);
  });
}

async function upload(id, ...files) {
  const paths = files.map(file => resolve(file));
  const missing = paths.filter(path => !existsSync(path));
  if (!paths.length || missing.length) throw new Error(`Pass existing files to upload. Missing: ${missing.join(", ")}`);
  return withPage(id, send => uploadFiles(send, paths));
}

async function screenshot(id, output) {
  if (!output) throw new Error("Pass the PNG file to write.");
  return withPage(id, send => capture(send, output));
}

async function close() {
  if (!await isRunning()) return { closed: false };
  const { webSocketDebuggerUrl } = await request("/json/version");
  const pid = await withSocket(webSocketDebuggerUrl, async send => {
    const { processInfo } = await send("SystemInfo.getProcessInfo");
    await send("Browser.close");
    return processInfo.find(({ type }) => type === "browser").id;
  });
  for (const signal of ["SIGTERM", "SIGKILL"]) {
    if (await hasExited(pid)) return { closed: true };
    process.kill(pid, signal);
  }
  return { closed: await hasExited(pid) };
}

function checkLayers(layers) {
  const sizes = layers.map(path => {
    const header = readFileSync(path);
    return [header.readUInt32BE(16), header.readUInt32BE(20)];
  });
  const packed = sizes.every(([width, height]) =>
    width === sizes[0][0] && height === sizes[0][1] && Math.abs(width / height / SHEET_RATIO - 1) < 0.01);
  if (!layers.length || !packed) {
    throw new Error("This is not a packed Express sheet. Clean and pack the stickers first, then pass the *-layers folder from compose.py --bleed 2 --layers.");
  }
}

function sheetProblems({ artworkChecks, artworkVerified, contours, expectedContours, cutsUpdated }) {
  const problems = [];
  if (!artworkVerified) {
    const failed = artworkChecks.filter(({ status }) => !["intact", "original", "restored"].includes(status));
    problems.push(...failed.map(({ filename, status }) => `${filename}: ${status}`));
  }
  if (contours !== expectedContours) problems.push(`dm draws ${contours} cut lines for ${expectedContours} stickers. Find the extra or missing one in the picture.`);
  if (!cutsUpdated) problems.push("dm may not have redrawn the cut lines. Check that they follow the stickers in the picture.");
  return problems;
}

async function loadEditorScript(send) {
  if (await evaluate(send, "Boolean(window.dmSticker)")) return;
  await evaluate(send, `${readFileSync(EDITOR_SCRIPT, "utf8")}\n;true`);
}

async function uploadFiles(send, files) {
  const { root } = await send("DOM.getDocument");
  for (const selector of UPLOAD_INPUTS) {
    const { nodeId } = await send("DOM.querySelector", { nodeId: root.nodeId, selector });
    if (!nodeId) continue;
    await send("DOM.setFileInputFiles", { nodeId, files });
    return { uploaded: files.length };
  }
  throw new Error("No upload field found. Open Fotos in the editor first.");
}

async function capture(send, output) {
  const { data } = await send("Page.captureScreenshot", { format: "png" });
  writeFileSync(output, Buffer.from(data, "base64"));
  return { saved: resolve(output) };
}

async function findUnfinishedDraft() {
  if (!await isRunning()) return null;
  for (const { id, url } of await pages()) {
    if (url.includes(STORE_PAGE)) return id;
    if (url.includes(EDITOR_PAGE) && await withPage(id, send => evaluate(send, BLANK_DRAFT))) return id;
  }
  return null;
}

async function waitForEditorOrStore(send) {
  const deadline = Date.now() + LOAD_TIMEOUT_MS;
  while (Date.now() < deadline) {
    const url = await evaluate(send, "document.readyState === 'complete' && location.href").catch(() => null);
    const page = [EDITOR_PAGE, STORE_PAGE].find(path => url && url.includes(path));
    if (page) {
      await loadEditorScript(send);
      if (page === STORE_PAGE) await evaluate(send, "dmSticker.declineCookies()");
      return page;
    }
    await pause(200);
  }
  throw new Error("dm did not open its editor. Take a screenshot of the tab.");
}

async function launch() {
  mkdirSync(PROFILE, { recursive: true, mode: 0o700 });
  rmSync(PORT_FILE, { force: true });
  const browser = spawn(findBrowser(), [
    `--user-data-dir=${PROFILE}`, "--remote-debugging-port=0", "--no-first-run", "--no-default-browser-check",
    "--window-size=1500,1000", ...(process.env.DM_BROWSER_ARGS || "").split(" ").filter(Boolean), "about:blank",
  ], { detached: true, stdio: "ignore" });
  let failure;
  browser.on("error", error => { failure = error; });
  browser.on("exit", (code, signal) => { failure ||= new Error(`The browser closed with ${signal || `code ${code}`}.`); });
  browser.unref();
  const deadline = Date.now() + START_TIMEOUT_MS;
  while (!await isRunning()) {
    if (failure || Date.now() > deadline) {
      throw new Error(`The browser did not start. ${failure?.message || ""} A sandboxed assistant needs permission to start it.`);
    }
    await pause(200);
  }
}

async function hasExited(pid) {
  const deadline = Date.now() + CLOSE_TIMEOUT_MS;
  while (Date.now() < deadline) {
    try {
      process.kill(pid, 0);
    } catch {
      return true;
    }
    await pause(100);
  }
  return false;
}

async function waitUntilLoaded(send) {
  const deadline = Date.now() + LOAD_TIMEOUT_MS;
  while (Date.now() < deadline) {
    const { protocol, state } = await evaluate(send, "({ protocol: location.protocol, state: document.readyState })").catch(() => ({}));
    if (protocol === "chrome-error:") throw new Error("The page could not be loaded. Check the internet connection.");
    if (/^https?:$/.test(protocol) && state === "complete") return;
    await pause(200);
  }
  throw new Error("The page did not finish loading. Run tabs, then check the tab.");
}

function findBrowser() {
  const programs = [process.env.PROGRAMFILES, process.env["PROGRAMFILES(X86)"], process.env.LOCALAPPDATA].filter(Boolean);
  const candidates = {
    darwin: ["Google Chrome", "Microsoft Edge", "Chromium", "Brave Browser"]
      .map(name => `/Applications/${name}.app/Contents/MacOS/${name}`),
    win32: programs.flatMap(folder => ["Google\\Chrome\\Application\\chrome.exe", "Microsoft\\Edge\\Application\\msedge.exe"]
      .map(path => join(folder, path))),
  }[process.platform] || ["google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge"]
    .map(name => `/usr/bin/${name}`);
  const found = [process.env.CHROME_PATH, ...candidates].filter(Boolean).find(path => existsSync(path));
  if (!found) throw new Error("No Chrome, Edge, Brave or Chromium found. Set CHROME_PATH to the browser's program file.");
  return found;
}

async function isRunning() {
  return request("/json/version").then(() => true, () => false);
}

async function request(path, method = "GET") {
  const port = readFileSync(PORT_FILE, "utf8").split("\n")[0];
  const response = await fetch(`http://127.0.0.1:${port}${path}`, { method });
  if (!response.ok) throw new Error(`The browser answered ${response.status}.`);
  return response.json();
}

async function pages() {
  if (!await isRunning()) throw new Error("The dm window is not reachable. Run open first, with permission for local network access.");
  return (await request("/json/list")).filter(target => target.type === "page");
}

async function withPage(id, task) {
  const target = (await pages()).find(page => page.id === id);
  if (!target) throw new Error("Unknown tab. Run tabs to list them.");
  if (!isDmPage(target.url)) throw new Error("This tab is not on dm.de.");
  return withSocket(target.webSocketDebuggerUrl, task);
}

async function withSocket(url, task) {
  const socket = new WebSocket(url);
  const pending = new Map();
  let lastId = 0;
  await new Promise((done, fail) => {
    socket.onopen = done;
    socket.onerror = () => fail(new Error("Could not connect to the tab."));
  });
  socket.onmessage = ({ data }) => {
    const { id, result, error } = JSON.parse(data);
    const call = pending.get(id);
    if (!call) return;
    pending.delete(id);
    if (error) call.fail(new Error(error.message));
    else call.done(result);
  };
  socket.onclose = () => pending.forEach(call => call.fail(new Error("The tab closed.")));
  const send = (method, params = {}) => new Promise((done, fail) => {
    const timer = setTimeout(() => fail(new Error(`${method} timed out.`)), COMMAND_TIMEOUT_MS);
    const settle = callback => value => { clearTimeout(timer); callback(value); };
    pending.set(++lastId, { done: settle(done), fail: settle(fail) });
    socket.send(JSON.stringify({ id: lastId, method, params }));
  });
  try {
    return await task(send);
  } finally {
    socket.onclose = null;
    socket.close();
  }
}

async function evaluate(send, expression) {
  const { result, exceptionDetails } = await send("Runtime.evaluate", {
    expression, awaitPromise: true, returnByValue: true, replMode: true, userGesture: true,
  });
  if (exceptionDetails) throw new Error(exceptionDetails.exception?.description || exceptionDetails.text);
  return result.value ?? null;
}

function pause(ms) {
  return new Promise(done => setTimeout(done, ms));
}

async function main([name, ...args]) {
  if (!Object.hasOwn(commands, name ?? "")) {
    console.log(USAGE);
    process.exitCode = ["--help", "-h"].includes(name) ? 0 : 2;
    return;
  }
  try {
    if (typeof WebSocket === "undefined") throw new Error("Node 22 or newer is needed.");
    console.log(JSON.stringify(await commands[name](...args), null, 2));
  } catch (error) {
    console.error(error.message);
    process.exitCode = 1;
  }
}

if (process.argv[1] && realpathSync(process.argv[1]) === fileURLToPath(import.meta.url)) await main(process.argv.slice(2));
