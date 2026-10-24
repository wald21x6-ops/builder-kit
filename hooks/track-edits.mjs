#!/usr/bin/env node
// PostToolUse(Edit|Write|MultiEdit|NotebookEdit): remember which files this session changed and their content hash,
// so the publish check can tell this session's work from others', and the file guard can spot someone else's edit.
import { join, dirname, resolve } from 'node:path';
import { readEvent, pass, findBuilderDir, stateDir, append, heartbeat, readJSON, writeJSON, fileHash } from './lib.mjs';

try {
  const ev = readEvent();
  const f = ev.tool_input?.file_path || ev.tool_input?.notebook_path;
  const b = findBuilderDir(ev.cwd);
  if (!f || !b) pass();
  const root = dirname(b);
  const st = stateDir(root);
  append(join(st, `edits-${ev.session_id}.txt`), String(f));
  const p = join(st, `hashes-${ev.session_id}.json`);
  const hashes = readJSON(p, {});
  const h = fileHash(resolve(f));
  if (h) { hashes[resolve(f).toLowerCase()] = h; writeJSON(p, hashes); }
  heartbeat(root, ev.session_id);
  pass();
} catch { pass(); }
