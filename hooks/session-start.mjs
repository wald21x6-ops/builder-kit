#!/usr/bin/env node
// SessionStart: tell Claude where the kit is, who the user is, and the project's state (goal, priorities, locked
// decisions, current state, open launch items), and warn about another session working in the same folder.
// Re-explaining fell to zero in the source builds once this state loaded automatically.
import { join, dirname, resolve } from 'node:path';
import { existsSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { readEvent, pass, context, profilePath, readText, findBuilderDir, heartbeat, otherSessions, stateDir, git } from './lib.mjs';

const filled = (s) => (s || '').split('\n').filter((l) => !/<[^>]+>/.test(l)).join('\n').trim();

try {
  const ev = readEvent();
  const cwd = ev.cwd || process.cwd();
  const kit = process.env.CLAUDE_PLUGIN_ROOT || resolve(dirname(fileURLToPath(import.meta.url)), '..');
  const parts = [`Builder Kit folder ("<kit>" in its skills): ${kit}`];

  const profile = readText(profilePath(), 2500);
  if (!profile) {
    parts.push('Builder Kit is installed but not set up on this computer yet. Before the first build, run the ' +
      'builder-setup skill (about 5–10 minutes: profile, screenshot tool, research reader).');
  } else {
    parts.push('## The person you are working with\n' + filled(profile));
  }

  const b = findBuilderDir(cwd);
  if (b) {
    const root = dirname(b);
    const brief = readText(join(b, 'BRIEF.md'), 20000) || '';
    const current = filled(readText(join(b, 'CURRENT.md'), 6000));
    const launch = readText(join(b, 'LAUNCH.md'), 20000) || '';
    const decisions = readText(join(b, 'DECISIONS.md'), 30000) || '';
    const pick = (re) => (brief.match(re) || [''])[0].trim();
    const goal = pick(/\*\*Goal[^\n]*/), prio = pick(/\*\*Priority order[^\n]*/), first = pick(/\*\*First real use[^\n]*/);
    const locked = decisions.split('\n').filter((l) => l.startsWith('|') && /\|\s*(yes|locked)\s*\|?\s*$/i.test(l) && !l.includes('<'));
    const open = launch.split('\n').filter((l) => /^\s*- \[ \]/.test(l) && !l.includes('<item>'));
    parts.push('## This project (.builder/)');
    for (const l of [goal, prio, first]) if (l && !l.includes('<')) parts.push(l);
    if (locked.length) parts.push(`Locked decisions (don't undo without asking):\n${locked.slice(0, 12).join('\n').slice(0, 1500)}`);
    if (current) parts.push(current);
    if (open.length) parts.push(`Open launch items (${open.length}):\n` + open.slice(0, 15).join('\n'));
    parts.push('Continue from "Next step". Don\'t re-ask what these files answer. Keep them updated at each gate.');

    const others = otherSessions(root, ev.session_id, 20);
    heartbeat(root, ev.session_id);
    try { writeFileSync(join(stateDir(root), `started-${ev.session_id}.txt`), String(Date.now())); } catch {}
    if (others.length) {
      parts.push(`⚠️ Another Claude session edited this project in the last 20 minutes. Two writers in one folder overwrite ` +
        'each other. Check `git status` for changes that are not yours, and prefer a git worktree for this session.');
    }
    if (existsSync(join(root, '.git'))) {
      const dirty = (git(root, 'status --porcelain') || '').split('\n').filter(Boolean);
      if (dirty.length) parts.push(`Git: ${dirty.length} uncommitted change(s) were already in the folder at session start. They may not be yours: ask before deploying them.`);
    }
  } else if (['package.json', 'index.html', '.git', 'astro.config.mjs', 'next.config.js', 'src'].some((f) => existsSync(join(cwd, f)))) {
    parts.push('This looks like a project without Builder Kit notes (.builder/). If the user wants to build or change something ' +
      'substantial here, use the build skill: it creates .builder/ in stage 1, which also switches on the spend, publish and proof checks.');
  }
  context('SessionStart', parts.join('\n\n'));
} catch { pass(); }
