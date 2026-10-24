#!/usr/bin/env node
// check-env.mjs: what this computer has, and the exact command to fix anything missing.
//   node check-env.mjs          human-readable
//   node check-env.mjs --json   for scripts
import { execSync } from 'node:child_process';
import { existsSync } from 'node:fs';
import { join } from 'node:path';
import { homedir, platform, release } from 'node:os';

const os = platform();                       // win32 | darwin | linux
const has = (cmd) => { try { return execSync(cmd, { stdio: ['ignore', 'pipe', 'ignore'], timeout: 8000 }).toString().trim(); } catch { return null; } };
const fix = (win, mac, linux) => (os === 'win32' ? win : os === 'darwin' ? mac : linux);

const nodeMajor = Number(process.versions.node.split('.')[0]);
const chromePaths = [process.env.CHROME_PATH,
  process.env.LOCALAPPDATA && `${process.env.LOCALAPPDATA}/Google/Chrome/Application/chrome.exe`,
  'C:/Program Files/Google/Chrome/Application/chrome.exe', 'C:/Program Files (x86)/Google/Chrome/Application/chrome.exe',
  'C:/Program Files/Microsoft/Edge/Application/msedge.exe', 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge',
  '/usr/bin/google-chrome', '/usr/bin/chromium', '/usr/bin/chromium-browser'].filter(Boolean);
const chrome = chromePaths.find((p) => existsSync(p));
const py = has(os === 'win32' ? 'py -3 --version' : 'python3 --version') || has('python --version');
const configDir = process.env.CLAUDE_CONFIG_DIR || join(homedir(), '.claude');

const checks = [
  { name: 'Node.js 22+', ok: nodeMajor >= 22, have: `v${process.versions.node}`, need: 'screenshots and the automatic checks',
    fix: fix('winget install -e --id OpenJS.NodeJS.LTS', 'brew install node', 'see https://nodejs.org (install the LTS version)') },
  { name: 'Git', ok: !!has('git --version'), have: has('git --version'), need: 'undo points and safe parallel work',
    fix: fix('winget install -e --id Git.Git', 'xcode-select --install', 'sudo apt install git') },
  { name: 'Chrome or Edge', ok: !!chrome, have: chrome, need: 'screenshots and reading JavaScript pages',
    fix: fix('winget install -e --id Google.Chrome', 'brew install --cask google-chrome', 'install Google Chrome from google.com/chrome') },
  { name: 'Python 3', ok: !!py, have: py, need: 'the research router',
    fix: fix('winget install -e --id Python.Python.3.12', 'brew install python@3.12', 'sudo apt install python3 python3-venv') },
  { name: 'GitHub CLI (optional)', ok: !!has('gh --version'), have: (has('gh --version') || '').split('\n')[0], need: 'publishing code to GitHub',
    fix: fix('winget install -e --id GitHub.cli', 'brew install gh', 'see https://cli.github.com'), optional: true },
];
const kit = {
  profile: existsSync(join(configDir, 'builder', 'profile.md')),
  researchEngine: existsSync(join(configDir, 'builder', 'scrape', 'venv')),
  researchKeys: existsSync(join(configDir, 'builder', 'scrape', '.env')),
  browserProfile: existsSync(join(configDir, 'builder', 'browser-profile')),
};

if (process.argv.includes('--json')) {
  console.log(JSON.stringify({ os, release: release(), checks, kit }, null, 2));
} else {
  console.log(`Computer: ${os} ${release()}\n`);
  for (const c of checks) {
    console.log(`${c.ok ? '✅' : c.optional ? '➖' : '❌'} ${c.name.padEnd(22)} ${c.ok ? c.have : `missing (needed for ${c.need})`}`);
    if (!c.ok) console.log(`   fix: ${c.fix}`);
  }
  console.log('\nBuilder Kit set-up:');
  console.log(`${kit.profile ? '✅' : '❌'} profile            ${kit.profile ? 'done' : 'not yet (builder-setup step 2)'}`);
  console.log(`${kit.researchEngine || kit.researchKeys ? '✅' : '❌'} research reader    ${kit.researchEngine ? 'free local engine installed' : ''}${kit.researchKeys ? ' + keys file' : ''}${!kit.researchEngine && !kit.researchKeys ? 'not yet (builder-setup step 3)' : ''}`);
  console.log(`${kit.browserProfile ? '✅' : '➖'} sign-in profile    ${kit.browserProfile ? 'saved' : 'optional (step 4)'}`);
}
process.exit(checks.every((c) => c.ok || c.optional) ? 0 : 1);
