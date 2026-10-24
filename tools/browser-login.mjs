#!/usr/bin/env node
/* browser-login.mjs: open a normal Chrome window on the kit's saved research profile so the user can sign in
 * once (Instagram, LinkedIn, X, Facebook…) with a SPARE account. After they close the window, the free
 * local scraper reads pages through that profile (shot.mjs --profile), so sites that block logged-out
 * visitors become readable without paid APIs.
 *
 * Use a spare account, never the user's main one: automated reading can get an account flagged.
 *
 *   node browser-login.mjs                       # opens the default sign-in pages
 *   node browser-login.mjs https://x.com/login   # or any pages you name
 */
import { spawn } from 'node:child_process';
import { existsSync, mkdirSync } from 'node:fs';
import { join } from 'node:path';
import { homedir } from 'node:os';

const configDir = process.env.CLAUDE_CONFIG_DIR || join(homedir(), '.claude');
export const PROFILE = join(configDir, 'builder', 'browser-profile');

const CANDIDATES = [
  process.env.CHROME_PATH,
  process.env.LOCALAPPDATA && `${process.env.LOCALAPPDATA}/Google/Chrome/Application/chrome.exe`,
  'C:/Program Files/Google/Chrome/Application/chrome.exe',
  'C:/Program Files (x86)/Google/Chrome/Application/chrome.exe',
  'C:/Program Files/Microsoft/Edge/Application/msedge.exe',
  'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge',
  '/usr/bin/google-chrome', '/usr/bin/chromium', '/usr/bin/chromium-browser',
].filter(Boolean);

const browser = CANDIDATES.find((p) => existsSync(p));
if (!browser) { console.error('No Chrome or Edge found. Install Google Chrome, or set CHROME_PATH.'); process.exit(3); }

const urls = process.argv.slice(2).length ? process.argv.slice(2) : [
  'https://www.instagram.com/accounts/login/',
  'https://www.linkedin.com/login',
  'https://x.com/i/flow/login',
];
mkdirSync(PROFILE, { recursive: true });
console.log(`Opening Chrome with the research profile:\n  ${PROFILE}\nSign in with a SPARE account on each tab, then close the window.`);
const child = spawn(browser, [`--user-data-dir=${PROFILE}`, '--no-first-run', '--no-default-browser-check', ...urls], { stdio: 'ignore' });
child.on('exit', () => { console.log('Browser closed. Sign-ins are saved in the research profile.'); process.exit(0); });
