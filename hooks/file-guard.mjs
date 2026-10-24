#!/usr/bin/env node
// PreToolUse(Edit|Write|MultiEdit): before overwriting a file, check nobody else changed it since this session last
// wrote it. Two writers in one folder (another Claude session, Codex, Cursor) silently reverted each other's work in
// 7 of 14 source builds; one hero file was reverted four times.
import { join, dirname, resolve } from 'node:path';
import { statSync } from 'node:fs';
import { readEvent, pass, ask, findBuilderDir, stateDir, readJSON, fileHash, otherSessions } from './lib.mjs';

try {
  const ev = readEvent();
  const f = ev.tool_input?.file_path;
  const b = findBuilderDir(ev.cwd);
  if (!f || !b) pass();
  const root = dirname(b);
  const path = resolve(f);
  const now = fileHash(path);
  if (!now) pass();                                        // new file: nothing to clobber
  const hashes = readJSON(join(stateDir(root), `hashes-${ev.session_id}.json`), {});
  const mine = hashes[path.toLowerCase()];
  if (mine && mine !== now) {
    ask(`${f} changed since this session last wrote it, so another session or tool (or the user) edited it. ` +
      'Read the current version first, tell the user what changed and whose it might be, and only then edit. ' +
      'Don\'t overwrite someone else\'s work.');
  }
  if (!mine) {
    let recent = false;
    try { recent = Date.now() - statSync(path).mtimeMs < 30 * 60 * 1000; } catch {}
    if (recent && otherSessions(root, ev.session_id, 20).length) {
      ask(`${f} was changed in the last 30 minutes while another Claude session is active in this project. ` +
        'Check with the user that this session should edit it (or use a separate git worktree).');
    }
  }
  pass();
} catch { pass(); }
