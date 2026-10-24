#!/usr/bin/env node
/* shot.mjs — screenshot and inspect any page, headlessly, from the CLI.
 *
 * WHY THIS EXISTS
 * Verifying front-end work through an embedded browser pane fails whenever the
 * pane is hidden, collapsed, or not compositing — and a hidden pane produces no
 * frames, so screenshots time out and requestAnimationFrame never ticks, which
 * makes any animated work impossible to check. This does not depend on a pane,
 * a window, or anything being visible. It drives Chrome directly.
 *
 * ZERO DEPENDENCIES, ON PURPOSE. Node 22+ ships a global WebSocket and fetch,
 * and Chrome speaks the DevTools Protocol over exactly those. So there is no
 * puppeteer, no playwright, no node_modules, and nothing to reinstall or keep
 * in step with a browser version. It uses the Chrome or Edge already installed.
 *
 * USAGE
 *   node shot.mjs --url <url> [options]
 *
 *   --url <url>        page to open (http://, https://, or file://)
 *   --out <path>       output png; with several sizes the size is appended.
 *                      default: ./shot.png
 *   --size 375x812     one or more, comma separated: 375x812,768x1024,1440x900
 *   --dpr 2            device pixel ratio (default 2)
 *   --wait 2500        ms to settle after load, for fonts/animation (default 1200)
 *   --full             capture the whole scrollable page, not just the viewport
 *   --dark             emulate prefers-color-scheme: dark
 *   --motion reduce    emulate prefers-reduced-motion
 *   --scroll 900       scroll down this many px before shooting
 *   --eval "<expr>"    run JS in the page after the wait and print the result as
 *                      JSON. Combine with --size to probe one viewport at a time.
 *   --console          print console messages and page errors
 *   --keep             leave the browser open (debugging this script)
 *   --steps <json|file> interact before the final capture, one action per object, e.g.
 *                      '[{"click":"#menu"},{"expect":"nav a[href=\"/contact\"]"},{"shot":"menu-open"},
 *                        {"type":"input[name=email]","text":"test@example.com"},{"press":"Enter"},
 *                        {"wait":800},{"hover":".card"},{"scroll":1200},{"eval":"document.title"}]'
 *                      Each step prints PASS/FAIL/WARN. Clicks are real mouse events at the element's centre,
 *                      so a button covered by something else is reported. Runs at every --size.
 *   --profile <dir>    use (and keep) a saved browser profile, e.g. one the user signed in to with
 *                      tools/browser-login.mjs, so pages that need a login can be read. Default: a
 *                      throwaway profile, deleted after the run.
 *
 * EXAMPLES
 *   node shot.mjs --url http://localhost:4321/ --size 375x812 --out phone.png
 *   node shot.mjs --url http://localhost:4321/ --size 375x812,768x1024 --full
 *   node shot.mjs --url http://localhost:4321/ --eval "document.title"
 */

import { spawn } from 'node:child_process';
import { mkdtemp, readFile, writeFile, rm } from 'node:fs/promises';
import { existsSync, mkdirSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, dirname, basename, extname, resolve } from 'node:path';

/* ── args ──────────────────────────────────────────────────────────────── */

const argv = process.argv.slice(2);
const arg = (name, fallback = null) => {
  const i = argv.indexOf('--' + name);
  return i === -1 ? fallback : (argv[i + 1]?.startsWith('--') ? true : argv[i + 1] ?? true);
};
const flag = (name) => argv.includes('--' + name);

const url = arg('url');
if (!url) {
  console.error('shot.mjs: --url is required. See the header of this file for usage.');
  process.exit(2);
}

const outArg   = arg('out', './shot.png');
const sizes    = String(arg('size', '375x812')).split(',').map((s) => {
  const [w, h] = s.trim().toLowerCase().split('x').map(Number);
  if (!w || !h) { console.error(`shot.mjs: bad --size "${s}"`); process.exit(2); }
  return { w, h, label: `${w}x${h}` };
});
const dpr      = Number(arg('dpr', 2));
const settle   = Number(arg('wait', 1200));
const scrollBy = Number(arg('scroll', 0));
const evalExpr = arg('eval', null);
const wantFull = flag('full');
const wantDark = flag('dark');
const reduce   = arg('motion', null) === 'reduce';
const showLog  = flag('console');
const keepOpen = flag('keep');
const profileArg = arg('profile', null);
const stepsArg = arg('steps', null);
let steps = [];
if (stepsArg) {
  try {
    const raw = existsSync(String(stepsArg)) ? await readFile(String(stepsArg), 'utf8') : String(stepsArg);
    steps = JSON.parse(raw);
    if (!Array.isArray(steps)) throw new Error('steps must be a JSON array');
  } catch (e) { console.error(`shot.mjs: bad --steps (${e.message})`); process.exit(2); }
}

/* ── find a browser ────────────────────────────────────────────────────── */

const CANDIDATES = [
  process.env.CHROME_PATH,
  process.env.LOCALAPPDATA && `${process.env.LOCALAPPDATA}/Google/Chrome/Application/chrome.exe`,
  'C:/Program Files/Google/Chrome/Application/chrome.exe',
  'C:/Program Files (x86)/Google/Chrome/Application/chrome.exe',
  'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
  'C:/Program Files/Microsoft/Edge/Application/msedge.exe',
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge',
  '/usr/bin/google-chrome',
  '/usr/bin/chromium',
  '/usr/bin/chromium-browser',
].filter(Boolean);

const browserPath = CANDIDATES.find((p) => existsSync(p));
if (!browserPath) {
  console.error('shot.mjs: no Chrome or Edge found. Set CHROME_PATH to the executable.');
  process.exit(3);
}

/* ── launch ────────────────────────────────────────────────────────────── */

const profile = profileArg ? resolve(String(profileArg)) : await mkdtemp(join(tmpdir(), 'shot-'));
if (profileArg) {
  mkdirSync(profile, { recursive: true });
  try { rmSync(join(profile, 'DevToolsActivePort')); } catch {}   // a stale port file from the last run would mislead us
}

const flags = [
  '--headless=new',
  '--remote-debugging-port=0',        // 0 = pick a free port, reported in a file
  `--user-data-dir=${profile}`,
  '--no-first-run', '--no-default-browser-check',
  '--disable-extensions', '--disable-sync', '--disable-translate',
  '--hide-scrollbars',
  '--mute-audio',
  '--autoplay-policy=no-user-gesture-required',

  /* Headless Chrome throttles or freezes work it thinks nobody is watching.
     Every one of these is required or requestAnimationFrame stops and any
     animated page screenshots as a blank or half-built frame. */
  '--disable-background-timer-throttling',
  '--disable-renderer-backgrounding',
  '--disable-backgrounding-occluded-windows',
  '--disable-features=CalculateNativeWinOcclusion',

  /* WebGL. The real GPU is used when there is one; SwiftShader is the software
     fallback so shader work still renders on a machine without one. Deliberately
     NOT passing --disable-gpu, which would kill WebGL outright. */
  '--enable-unsafe-swiftshader',

  '--allow-file-access-from-files',
  'about:blank',
];

const chrome = spawn(browserPath, flags, { stdio: ['ignore', 'ignore', 'pipe'] });
let chromeErr = '';
chrome.stderr.on('data', (d) => { chromeErr += d.toString(); });

/* Watchdog: a hung page or CDP call would otherwise leave this process and its
   headless Chrome alive forever (5 orphans, days old, found on 2026-10-19). */
if (!keepOpen) setTimeout(() => { console.error('shot.mjs: watchdog, gave up after 3 min'); cleanup(4); }, 180000).unref();

/* Chrome writes the chosen port to DevToolsActivePort in the profile once it is
   listening. Polling that file is more reliable than parsing stderr. */
const portFile = join(profile, 'DevToolsActivePort');
let port = null;
for (let i = 0; i < 200; i++) {
  if (existsSync(portFile)) {
    const txt = await readFile(portFile, 'utf8');
    const line = txt.split('\n')[0]?.trim();
    if (line) { port = Number(line); break; }
  }
  if (chrome.exitCode !== null) break;
  await new Promise((r) => setTimeout(r, 50));
}
if (!port) {
  console.error('shot.mjs: browser never started listening.\n' + chromeErr.slice(-800));
  await cleanup(4);
}

/* ── CDP over the built-in WebSocket ───────────────────────────────────── */

const targetRes = await fetch(`http://127.0.0.1:${port}/json/new?${encodeURIComponent('about:blank')}`, { method: 'PUT' });
const target = await targetRes.json();

const ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });

let nextId = 1;
const pending = new Map();
const listeners = new Map();

ws.onmessage = (ev) => {
  const msg = JSON.parse(ev.data);
  if (msg.id && pending.has(msg.id)) {
    const { resolve, reject } = pending.get(msg.id);
    pending.delete(msg.id);
    msg.error ? reject(new Error(msg.error.message)) : resolve(msg.result);
  } else if (msg.method) {
    (listeners.get(msg.method) || []).forEach((fn) => fn(msg.params));
  }
};

const send = (method, params = {}) => new Promise((resolve, reject) => {
  const id = nextId++;
  pending.set(id, { resolve, reject });
  ws.send(JSON.stringify({ id, method, params }));
});
const on = (method, fn) => {
  if (!listeners.has(method)) listeners.set(method, []);
  listeners.get(method).push(fn);
};

await send('Page.enable');
await send('Runtime.enable');
await send('Log.enable');

const logs = [];
on('Runtime.consoleAPICalled', (p) => {
  logs.push(`[${p.type}] ` + p.args.map((a) => a.value ?? a.description ?? a.type).join(' '));
});
on('Runtime.exceptionThrown', (p) => {
  logs.push('[pageerror] ' + (p.exceptionDetails?.exception?.description || p.exceptionDetails?.text));
});
on('Log.entryAdded', (p) => {
  if (p.entry.level === 'error') logs.push(`[${p.entry.source}] ${p.entry.text}`);
});

if (wantDark || reduce) {
  const features = [];
  if (wantDark) features.push({ name: 'prefers-color-scheme', value: 'dark' });
  if (reduce)   features.push({ name: 'prefers-reduced-motion', value: 'reduce' });
  await send('Emulation.setEmulatedMedia', { features });
}

/* ── interaction steps (--steps) ───────────────────────────────────────── */

async function locate(sel) {
  const res = await send('Runtime.evaluate', { returnByValue: true, expression: `(() => {
    const el = document.querySelector(${JSON.stringify(sel)});
    if (!el) return { found: false };
    el.scrollIntoView({ block: 'center', inline: 'center' });
    const r = el.getBoundingClientRect(), s = getComputedStyle(el);
    const x = r.left + r.width / 2, y = r.top + r.height / 2;
    const top = document.elementFromPoint(x, y);
    const name = (n) => n ? n.tagName.toLowerCase() + (n.id ? '#' + n.id : '') + (n.className && typeof n.className === 'string' ? '.' + n.className.trim().split(/\\s+/)[0] : '') : 'nothing';
    return { found: true, x, y, visible: r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none',
             covered: !!top && top !== el && !el.contains(top), hit: name(top) };
  })()` });
  return res.result?.value || { found: false };
}

async function runSteps(size) {
  const dir = dirname(outArg), ext = extname(outArg) || '.png', stem = basename(outArg, ext);
  let i = 0;
  for (const st of steps) {
    i++;
    const [action] = Object.keys(st).filter((k) => k !== 'text');
    const arg = st[action];
    let note = 'ok';
    try {
      if (action === 'click' || action === 'hover') {
        const at = await locate(arg);
        if (!at.found) note = 'FAIL: not found';
        else if (!at.visible) note = 'FAIL: found but not visible';
        else {
          if (at.covered) note = `WARN: covered by ${at.hit}, a real tap would hit that instead`;
          await send('Input.dispatchMouseEvent', { type: 'mouseMoved', x: at.x, y: at.y });
          if (action === 'click') {
            await send('Input.dispatchMouseEvent', { type: 'mousePressed', x: at.x, y: at.y, button: 'left', clickCount: 1 });
            await send('Input.dispatchMouseEvent', { type: 'mouseReleased', x: at.x, y: at.y, button: 'left', clickCount: 1 });
          }
        }
      } else if (action === 'type') {
        const at = await locate(arg);
        if (!at.found) note = 'FAIL: field not found';
        else {
          await send('Runtime.evaluate', { expression: `document.querySelector(${JSON.stringify(arg)}).focus()` });
          await send('Input.insertText', { text: String(st.text ?? '') });
        }
      } else if (action === 'press') {
        const vk = { Enter: 13, Escape: 27, Tab: 9, Space: 32 }[arg] || 0;
        const text = arg === 'Enter' ? '\r' : arg === 'Space' ? ' ' : undefined;   // Enter needs its character to submit a form
        await send('Input.dispatchKeyEvent', { type: text ? 'keyDown' : 'rawKeyDown', key: arg, code: arg, windowsVirtualKeyCode: vk, ...(text ? { text, unmodifiedText: text } : {}) });
        await send('Input.dispatchKeyEvent', { type: 'keyUp', key: arg, code: arg, windowsVirtualKeyCode: vk });
      } else if (action === 'wait') {
        await new Promise((r) => setTimeout(r, Number(arg) || 500));
      } else if (action === 'scroll') {
        await send('Runtime.evaluate', { expression: `scrollTo(0, ${Number(arg) || 0})` });
      } else if (action === 'expect') {
        const at = await locate(arg);
        note = at.found && at.visible ? 'PASS: visible' : at.found ? 'FAIL: present but not visible' : 'FAIL: not on the page';
      } else if (action === 'eval') {
        const res = await send('Runtime.evaluate', { expression: `(async () => JSON.stringify(await (${arg})))()`, awaitPromise: true, returnByValue: true });
        note = res.result?.value ?? res.exceptionDetails?.text ?? '(no value)';
      } else if (action === 'shot') {
        const p = join(dir, `${stem}-${size.label}-${String(arg).replace(/[^\w-]+/g, '_')}${ext}`);
        const img = await send('Page.captureScreenshot', { format: 'png', captureBeyondViewport: wantFull });
        await writeFile(p, Buffer.from(img.data, 'base64'));
        results.push(p);
        note = 'wrote ' + p;
      } else note = `FAIL: unknown action "${action}"`;
    } catch (e) { note = 'FAIL: ' + e.message; }
    if (action !== 'wait') await new Promise((r) => setTimeout(r, 400));   // let the page react before the next step
    console.log(`step ${i} [${size.label}] ${action} ${typeof arg === 'string' ? arg : ''} → ${note}`);
  }
}

/* ── one capture per requested size ────────────────────────────────────── */

const results = [];

for (const size of sizes) {
  await send('Emulation.setDeviceMetricsOverride', {
    width: size.w,
    height: size.h,
    deviceScaleFactor: dpr,
    mobile: size.w <= 820,
    screenWidth: size.w,
    screenHeight: size.h,
  });
  /* Touch, not mouse — otherwise (hover:hover) matches and a phone viewport
     gets desktop hover behaviour, which is exactly the bug worth catching. */
  await send('Emulation.setTouchEmulationEnabled', {
    enabled: size.w <= 820, maxTouchPoints: 5,
  });

  const loaded = new Promise((res) => on('Page.loadEventFired', res));
  await send('Page.navigate', { url });
  await Promise.race([loaded, new Promise((r) => setTimeout(r, 30000))]);

  await new Promise((r) => setTimeout(r, settle));

  if (scrollBy) {
    await send('Runtime.evaluate', { expression: `scrollTo(0, ${scrollBy})` });
    await new Promise((r) => setTimeout(r, 600));
  }

  if (steps.length) await runSteps(size);

  if (evalExpr) {
    const res = await send('Runtime.evaluate', {
      expression: `(async () => { const v = await (${evalExpr}); return JSON.stringify(v, null, 2); })()`,
      awaitPromise: true, returnByValue: true,
    });
    const val = res.result?.value ?? res.exceptionDetails?.text ?? '(no value)';
    console.log(sizes.length > 1 ? `\n── ${size.label} ──\n${val}` : val);
  }

  const shot = await send('Page.captureScreenshot', {
    format: 'png',
    captureBeyondViewport: wantFull,
    ...(wantFull ? {} : { clip: undefined }),
  });

  const dir  = dirname(outArg);
  const ext  = extname(outArg) || '.png';
  const stem = basename(outArg, ext);
  const path = sizes.length > 1 ? join(dir, `${stem}-${size.label}${ext}`) : outArg;

  await writeFile(path, Buffer.from(shot.data, 'base64'));
  results.push(path);
}

if (showLog || logs.length) {
  const errors = logs.filter((l) => l.startsWith('[error]') || l.startsWith('[pageerror]'));
  if (showLog) { console.log('\n── console ──'); logs.forEach((l) => console.log(l)); }
  else if (errors.length) { console.log('\n── page errors ──'); errors.forEach((l) => console.log(l)); }
}

results.forEach((p) => console.log('wrote ' + p));
await cleanup(0);

async function cleanup(code) {
  if (!keepOpen) {
    try { chrome.kill(); } catch {}
    await new Promise((r) => setTimeout(r, 150));
    if (!profileArg) { try { await rm(profile, { recursive: true, force: true }); } catch {} }
  }
  process.exit(code);
}
