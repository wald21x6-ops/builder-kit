#!/usr/bin/env node
// UserPromptSubmit: tell Claude which files changed since its last reply that it didn't write itself (another
// session, Codex/Cursor, the user, or a generator). In the source data another tool silently rewrote the same
// hero file four times, and Claude only found out when the user asked why their changes were gone.
import { join, dirname, resolve } from 'node:path';
import { statSync } from 'node:fs';
import { readEvent, pass, context, findBuilderDir, stateDir, readText, git } from './lib.mjs';

try {
  const ev = readEvent();
  const b = findBuilderDir(ev.cwd);
  if (!b) pass();
  const root = dirname(b), st = stateDir(root);
  const since = Number(readText(join(st, `lastturn-${ev.session_id}.txt`)) || 0);
  if (!since) pass();                                        // first message of the session: session-start covers it
  const mine = new Set((readText(join(st, `edits-${ev.session_id}.txt`)) || '').split('\n').filter(Boolean)
    .map((p) => resolve(p).toLowerCase()));
  const files = (git(root, 'status --porcelain') || '').split('\n').filter(Boolean)
    .map((l) => l.slice(3).trim().replace(/^"|"$/g, '')).filter((f) => !f.startsWith('.builder/'));
  const changed = files.filter((f) => {
    const p = resolve(root, f);
    let t = 0; try { t = statSync(p).mtimeMs; } catch { return false; }
    return t > since && !mine.has(p.toLowerCase());
  });
  if (!changed.length) pass();
  context('UserPromptSubmit', `Since your last reply, ${changed.length} file(s) changed that this session didn't write ` +
    `(the user, another session or tool, or a build step): ${changed.slice(0, 10).join(', ')}${changed.length > 10 ? ', …' : ''}. ` +
    'Read them before editing, and if they look like someone else\'s work, mention it to the user.');
} catch { pass(); }
