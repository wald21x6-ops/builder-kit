// Shared helpers for Builder Kit hooks. Zero dependencies; Node 18+.
// Every hook must fail open: if anything goes wrong, exit 0 and let Claude carry on.
import { readFileSync, existsSync, mkdirSync, writeFileSync, appendFileSync } from 'node:fs';
import { join, dirname, resolve } from 'node:path';
import { homedir, tmpdir } from 'node:os';
import { createHash } from 'node:crypto';
import { execSync } from 'node:child_process';

export function readEvent() {
  try { return JSON.parse(readFileSync(0, 'utf8') || '{}'); } catch { return {}; }
}
export const pass = () => process.exit(0);
export function emit(obj) { process.stdout.write(JSON.stringify(obj)); process.exit(0); }

export function deny(reason) {
  emit({ hookSpecificOutput: { hookEventName: 'PreToolUse', permissionDecision: 'deny', permissionDecisionReason: reason } });
}
export function ask(reason) {
  emit({ hookSpecificOutput: { hookEventName: 'PreToolUse', permissionDecision: 'ask', permissionDecisionReason: reason } });
}
export function context(event, text) {
  emit({ hookSpecificOutput: { hookEventName: event, additionalContext: text } });
}

export const configDir = () => process.env.CLAUDE_CONFIG_DIR || join(homedir(), '.claude');
export const profilePath = () => join(configDir(), 'builder', 'profile.md');

export function readText(p, max = 1e6) {
  try { return readFileSync(p, 'utf8').slice(0, max); } catch { return null; }
}

// Walk up from cwd to find the project's .builder folder (stop at the home folder).
export function findBuilderDir(start) {
  let dir = resolve(start || process.cwd());
  const home = resolve(homedir());
  for (let i = 0; i < 25; i++) {
    const cand = join(dir, '.builder');
    if (existsSync(cand)) return cand;
    const up = dirname(dir);
    if (up === dir || dir === home) break;
    dir = up;
  }
  return null;
}

// Per-project scratch state lives in the OS temp folder, never in the user's project.
export function stateDir(projectRoot) {
  const h = createHash('sha1').update(resolve(projectRoot || process.cwd()).toLowerCase()).digest('hex').slice(0, 12);
  const d = join(tmpdir(), 'builder-kit', h);
  try { mkdirSync(d, { recursive: true }); } catch {}
  return d;
}

export function readJSON(p, fallback) { try { return JSON.parse(readFileSync(p, 'utf8')); } catch { return fallback; } }
export function writeJSON(p, v) { try { writeFileSync(p, JSON.stringify(v)); } catch {} }
export function append(p, line) { try { appendFileSync(p, line + '\n'); } catch {} }

export function git(cwd, args) {
  try { return execSync(`git ${args}`, { cwd, timeout: 4000, stdio: ['ignore', 'pipe', 'ignore'] }).toString(); }
  catch { return null; }
}

// Record that this session is alive in this project (track-edits refreshes it on every edit).
export function heartbeat(projectRoot, sessionId) {
  const p = join(stateDir(projectRoot), 'sessions.json');
  const now = Date.now(), keep = 24 * 3600 * 1000;
  const seen = readJSON(p, {});
  for (const [id, t] of Object.entries(seen)) if (now - t > keep) delete seen[id];
  if (sessionId) seen[sessionId] = now;
  writeJSON(p, seen);
}
// Other sessions active in this project in the last `minutes` (a session that ended an hour ago isn't a risk).
export function otherSessions(projectRoot, sessionId, minutes = 20) {
  const seen = readJSON(join(stateDir(projectRoot), 'sessions.json'), {});
  const now = Date.now();
  return Object.entries(seen).filter(([id, t]) => id !== sessionId && now - t < minutes * 60 * 1000).map(([id]) => id);
}

export function fileHash(p) {
  try { return createHash('sha1').update(readFileSync(p)).digest('hex'); } catch { return null; }
}

export function profileSaysTechnical() {
  const p = readText(profilePath(), 4000) || '';
  return /technical level:\s*(comfortable|developer|expert)/i.test(p);
}
