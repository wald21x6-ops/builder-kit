#!/usr/bin/env node
// research.mjs: run the research router with the right Python on any OS.
//   node research.mjs doctor | status | get <url> | search "<q>" | crawl <url> | apify ... (see SKILL.md)
//   node research.mjs transcript <youtube-url> [--out f.txt]
//   node research.mjs setup        (install the free local engine)
// Uses the private venv from setup_local.py when it exists, else the system Python.
import { spawnSync } from 'node:child_process';
import { existsSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { homedir } from 'node:os';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const home = process.env.CLAUDE_SCRAPE_HOME || join(process.env.CLAUDE_CONFIG_DIR || join(homedir(), '.claude'), 'builder', 'scrape');
const venvPy = join(home, 'venv', process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python');
const sysPy = process.platform === 'win32' ? ['py', '-3'] : ['python3'];
const [cmd, ...rest] = process.argv.slice(2);
const script = cmd === 'setup' ? 'setup_local.py' : cmd === 'transcript' ? 'transcript.py' : 'scrape.py';
const args = cmd === 'setup' || cmd === 'transcript' ? rest : process.argv.slice(2);
const py = cmd !== 'setup' && existsSync(venvPy) ? [venvPy] : sysPy;
const r = spawnSync(py[0], [...py.slice(1), join(here, script), ...args], {
  stdio: 'inherit', env: { ...process.env, PYTHONIOENCODING: 'utf-8' },
});
process.exit(r.status ?? 1);
