#!/usr/bin/env node
// Tests for every Builder Kit hook, including every bypass and false positive found in the replay audit.
// No model calls, no network. Run: node test/hooks.test.mjs
import { spawnSync } from 'node:child_process';
import { mkdtempSync, mkdirSync, writeFileSync, rmSync, readFileSync, utimesSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { tmpdir } from 'node:os';
import { fileURLToPath } from 'node:url';

const HOOKS = join(dirname(fileURLToPath(import.meta.url)), '..', 'hooks');
const TEMPLATES = join(HOOKS, '..', 'skills', 'project-memory', 'templates');
const cfg = mkdtempSync(join(tmpdir(), 'bk-cfg-'));           // fake ~/.claude so the real profile is never read
const proj = mkdtempSync(join(tmpdir(), 'bk-proj-'));
const plain = mkdtempSync(join(tmpdir(), 'bk-plain-'));        // a folder that is NOT a Builder Kit project
const B = join(proj, '.builder');
mkdirSync(B);
writeFileSync(join(B, 'CURRENT.md'), '# Current\n**Next step:** wire the form\nHero: unverified on phone\n');
writeFileSync(join(B, 'LAUNCH.md'), readFileSync(join(TEMPLATES, 'LAUNCH.md'), 'utf8') + '- [ ] connect domain · blocker: yes\n- [x] done item\n');
writeFileSync(join(B, 'BRIEF.md'), '**Goal (in the user\'s words):** more bookings from phones\n**Priority order (as the user ranked it):** 1. bookings 2. looks\n');
writeFileSync(join(B, 'DECISIONS.md'), '| Date | Decision | Who | Evidence | Locked? |\n|---|---|---|---|---|\n| 10-01 | Dark hero | client | "keep it dark" | yes |\n');
writeFileSync(join(B, 'SPEND.md'), '| Service | Balance | Cap | Spent |\n|---|---|---|---|\n| Apify | $5 | 1 | 0 |\n| Telnyx | $10 | 5 | 5 |\n');
writeFileSync(join(proj, 'sim.mjs'), 'for (let i=0;i<500;i++) await fetch("https://api.elevenlabs.io/v1/convai/conversation")');
writeFileSync(join(proj, 'build.mjs'), 'console.log("bundling")');
writeFileSync(join(proj, 'package.json'), JSON.stringify({ scripts: { 'test:calls': 'node sim.mjs', build: 'node build.mjs' } }));
writeFileSync(join(proj, 'index.html'), '<h1>hi</h1>');
const old = new Date(Date.now() - 2 * 3600 * 1000); utimesSync(join(proj, 'index.html'), old, old);   // an existing, older file
const transcript = join(proj, 't.jsonl');

function run(hook, ev, env = {}) {
  const r = spawnSync(process.execPath, [join(HOOKS, hook)], {
    input: JSON.stringify({ session_id: 'test-1', cwd: proj, ...ev }),
    env: { ...process.env, CLAUDE_CONFIG_DIR: cfg, CLAUDE_PLUGIN_ROOT: join(HOOKS, '..'), ...env }, encoding: 'utf8',
  });
  let out = null; try { out = JSON.parse(r.stdout || 'null'); } catch {}
  return { code: r.status, out };
}
const decision = (r) => r.out?.hookSpecificOutput?.permissionDecision || r.out?.decision || (r.out ? 'context' : 'pass');
const ctx = (r) => r.out?.hookSpecificOutput?.additionalContext || r.out?.hookSpecificOutput?.permissionDecisionReason || r.out?.reason || '';

let failed = 0, n = 0;
function t(name, got, want) {
  n++;
  const ok = want instanceof RegExp ? want.test(String(got)) : got === want;
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${ok ? '' : `  (got ${JSON.stringify(String(got).slice(0, 160))}, want ${want})`}`);
  if (!ok) failed++;
}

// ── session-start ──
let r = run('session-start.mjs', { hook_event_name: 'SessionStart', source: 'startup' });
t('start: names the kit folder', ctx(r), /Builder Kit folder/);
t('start: says setup is missing when no profile', ctx(r), /not set up/);
t('start: loads Next step', ctx(r), /wire the form/);
t('start: loads priority order', ctx(r), /Priority order/);
t('start: loads locked decisions', ctx(r), /Dark hero/);
t('start: open launch item listed, template line skipped', /connect domain/.test(ctx(r)) && !/<item>/.test(ctx(r)), true);
t('start: no other-session warning for a solo session', /Another Claude session/.test(ctx(r)), false);
mkdirSync(join(cfg, 'builder')); writeFileSync(join(cfg, 'builder', 'profile.md'), 'Name: Sam\nTechnical level: new\n');
run('track-edits.mjs', { session_id: 'other-9', tool_name: 'Write', tool_input: { file_path: join(proj, 'build.mjs') } });
r = run('session-start.mjs', { session_id: 'test-2', hook_event_name: 'SessionStart' });
t('start: injects profile', ctx(r), /Name: Sam/);
t('start: warns when another session edited minutes ago', ctx(r), /Another Claude session/);
t('start: nudges toward build skill in a project without .builder', ctx(run('session-start.mjs', { cwd: plain }, {})), /Builder Kit folder/);
writeFileSync(join(plain, 'package.json'), '{}');
t('start: ...and mentions build when it looks like a project', ctx(run('session-start.mjs', { cwd: plain })), /use the build skill/);

// ── ask-check ──
const box = (label, description = 'You can change this later if needed', extra = {}) => ({ tool_name: 'AskUserQuestion', tool_input: { questions: [{ question: 'Where should it live?', header: 'Hosting',
  options: [{ label, description }, { label: 'Not sure', description: 'I will pick the safest option for you' }], ...extra }] } });
t('ask: jargon is sent back', decision(run('ask-check.mjs', box('Deploy via the Vercel CLI (Recommended)'))), 'deny');
t('ask: same box second time goes through', decision(run('ask-check.mjs', box('Deploy via the Vercel CLI (Recommended)'))), 'context');
t('ask: plain words pass', decision(run('ask-check.mjs', box('Put it online for free (Recommended)'))), 'context');
t('ask: glossed term passes', decision(run('ask-check.mjs', box('Change the DNS (the internet address book) (Recommended)'))), 'context');
t('ask: internal code "Task 1c" caught', decision(run('ask-check.mjs', box('Finish Task 1c first (Recommended)'))), 'deny');
t('ask: "slice 2" caught', decision(run('ask-check.mjs', box('Start slice 2 now (Recommended)'))), 'deny');
t('ask: "templates" caught', decision(run('ask-check.mjs', box('Use one of the templates (Recommended)'))), 'deny');
t('ask: option with no explanation caught', decision(run('ask-check.mjs', box('Keep it simple (Recommended)', ''))), 'deny');
t('ask: missing (Recommended) caught', decision(run('ask-check.mjs', box('Keep it simple and fast'))), 'deny');
t('ask: multi-select needs no recommendation', decision(run('ask-check.mjs', box('Websites', 'Pages people visit to learn about you', { multiSelect: true }))), 'context');
t('ask: description repeating the label caught', decision(run('ask-check.mjs', box('Keep it simple (Recommended)', 'Keep it simple'))), 'deny');
t('ask: "slice" as a word caught', decision(run('ask-check.mjs', box('Build the next slice (Recommended)'))), 'deny');

// ── command-guard: spend ──
const bash = (command, cwd = proj) => ({ tool_name: 'Bash', tool_input: { command }, cwd });
const cg = (command, cwd) => decision(run('command-guard.mjs', bash(command, cwd)));
t('spend: ElevenLabs TTS without cap is blocked', cg('curl -X POST https://api.elevenlabs.io/v1/text-to-speech/abc -d {}'), 'deny');
t('spend: balance check is allowed', cg('curl https://api.elevenlabs.io/v1/user/subscription'), 'pass');
t('spend: service with cap is allowed with a note', cg('curl -X POST https://api.apify.com/v2/acts/x/runs'), 'context');
t('spend: service at its cap is blocked', cg('curl -X POST https://api.telnyx.com/v2/calls -d {}'), 'deny');
t('spend: paid loop inside a script is caught (node sim.mjs)', cg('node sim.mjs --calls 500'), 'deny');
t('spend: paid loop behind an npm script is caught', cg('npm run test:calls'), 'deny');
t('spend: harmless script passes', cg('node build.mjs'), 'pass');
t('spend: MCP generate call is checked', decision(run('command-guard.mjs', { tool_name: 'mcp__elevenlabs__text_to_speech', tool_input: { text: 'hi' } })), 'deny');
t('spend: MCP read-only call passes', decision(run('command-guard.mjs', { tool_name: 'mcp__elevenlabs__get_subscription', tool_input: {} })), 'pass');
t('spend: outside a kit project, paid call asks', cg('curl -X POST https://api.elevenlabs.io/v1/text-to-speech/abc -d {}', plain), 'ask');
t('spend: reading notes about a service passes', cg('grep -rn telnyx src/'), 'pass');
t('spend: unrelated command passes', cg('npm run build'), 'pass');

// ── command-guard: publish ──
r = run('command-guard.mjs', bash('vercel --prod'));
t('publish: deploy with unverified items asks first', decision(r), 'ask');
t('publish: blank template blocker line not counted', /1 open launch blocker/.test(ctx(r)), true);
t('publish: non-deploy command passes', cg('npm run dev'), 'pass');
t('publish: deploy outside a kit project passes', cg('vercel --prod', plain), 'pass');

// ── command-guard: danger ──
t('danger: rm -rf on a project folder asks', cg('rm -rf src'), 'ask');
t('danger: split flags (rm -r -f) also caught', cg('rm -r -f src'), 'ask');
t('danger: clearing ./build is routine', cg('rm -rf ./build'), 'pass');
t('danger: clearing node_modules is routine', cg('rm -rf node_modules'), 'pass');
t('danger: delete outside the project is denied', cg('rm -rf /c/Users/someone/Documents'), 'deny');
t('danger: Remove-Item -Recurse -Force asks', decision(run('command-guard.mjs', { tool_name: 'PowerShell', tool_input: { command: 'Remove-Item -Recurse -Force src' } })), 'ask');
t('danger: SQL drop via connector asks', decision(run('command-guard.mjs', { tool_name: 'mcp__supabase__execute_sql', tool_input: { query: 'drop table leads' } })), 'ask');
t('danger: connector delete_project asks', decision(run('command-guard.mjs', { tool_name: 'mcp__supabase__delete_project', tool_input: { id: 'x' } })), 'ask');
t('danger: safe SQL passes', decision(run('command-guard.mjs', { tool_name: 'mcp__supabase__execute_sql', tool_input: { query: 'select * from leads' } })), 'pass');
t('danger: normal command passes', cg('ls -la'), 'pass');

// ── file-guard + track-edits ──
const f = join(proj, 'index.html');
t('file: first edit of an old file passes', decision(run('file-guard.mjs', { tool_name: 'Edit', tool_input: { file_path: f } })), 'pass');
run('track-edits.mjs', { tool_name: 'Edit', tool_input: { file_path: f } });
t('file: unchanged since my last write passes', decision(run('file-guard.mjs', { tool_name: 'Edit', tool_input: { file_path: f } })), 'pass');
writeFileSync(f, '<h1>someone else changed this</h1>');
t('file: changed by someone else asks', decision(run('file-guard.mjs', { tool_name: 'Edit', tool_input: { file_path: f } })), 'ask');
t('file: brand-new file passes', decision(run('file-guard.mjs', { tool_name: 'Write', tool_input: { file_path: join(proj, 'new.html') } })), 'pass');
t('file: recently changed file while another session is active asks',
  decision(run('file-guard.mjs', { session_id: 'test-3', tool_name: 'Edit', tool_input: { file_path: join(proj, 'build.mjs') } })), 'ask');

// ── done-check ──
const say = (text, tools = []) => {
  const lines = [JSON.stringify({ type: 'user', message: { content: 'make the button blue' } })];
  for (const tl of tools) lines.push(JSON.stringify({ type: 'assistant', message: { content: [{ type: 'tool_use', name: tl[0], input: tl[1] }] } }),
    JSON.stringify({ type: 'user', message: { content: [{ type: 'tool_result', content: 'ok' }] } }));
  lines.push(JSON.stringify({ type: 'assistant', message: { content: [{ type: 'text', text }] } }));
  writeFileSync(transcript, lines.join('\n'));
  return { hook_event_name: 'Stop', transcript_path: transcript, stop_hook_active: false };
};
const EDIT = ['Edit', { file_path: f }];
const SHOT = ['Bash', { command: 'node tools/shot.mjs --url https://x.vercel.app --size 390x844 --out s.png' }];
const READPNG = ['Read', { file_path: 'C:/t/s.png' }];
const PROOF = '\n👀 Looked at: phone 390 and laptop 1366, live URL\n🚫 Not checked: nothing';
const dc = (...a) => decision(run('done-check.mjs', say(...a)));
t('done: edited + "done" with no check is sent back', dc('Done, the button is blue now.', [EDIT]), 'block');
t('done: mentioning "screenshot" is not a check', dc('Done. See the screenshot folder. Looked at: it. Not checked: none', [EDIT]), 'block');
t('done: a URL alone is not a check', dc('All done, see https://example.com', [EDIT]), 'block');
t('done: screenshot taken AND opened + proof block passes', dc('Done.' + PROOF, [EDIT, SHOT, READPNG]), 'pass');
t('done: screenshot taken but never opened is sent back', dc('Done.' + PROOF, [EDIT, SHOT]), 'block');
t('done: page-check run + proof block passes', dc('Done.' + PROOF, [EDIT, ['Bash', { command: 'node tools/shot.mjs --url http://localhost:4321 --eval "$(cat tools/page-check.js)"' }]]), 'pass');
t('done: curl to a random site is not a check', dc('Done.' + PROOF, [EDIT, ['Bash', { command: 'curl -s https://google.com' }]]), 'block');
t('done: curl to localhost is a check', dc('Done.' + PROOF, [EDIT, ['Bash', { command: 'curl -sI http://localhost:3000/api/health' }]]), 'pass');
t('done: a change made with sed counts as a change', dc('Fixed the title.', [['Bash', { command: "sed -i 's/Old/New/' index.html" }]]), 'block');
t('done: opening an old image without taking a screenshot is not enough', dc('Fixed.' + PROOF, [EDIT, READPNG]), 'block');
t('done: check ran but proof lines missing is sent back', dc('Done, looks great.', [EDIT, SHOT, READPNG]), 'block');
t('done: "not done yet" is not a claim', dc('The About section is not done yet; working on it next.', [EDIT]), 'pass');
t('done: "I haven\'t fixed the header yet" is not a claim', dc('I haven\'t fixed the header yet.', [EDIT]), 'pass');
t('done: status answer without edits passes', dc('The site is live at the old address; nothing changed today.'), 'pass');
t('done: ending on a question passes', dc('Fixed the copy. Want me to deploy it?', [EDIT]), 'pass');
t('done: deploy via Bash counts as a change', dc('Deployed, it\'s live now.', [['Bash', { command: 'vercel --prod' }]]), 'block');
t('done: never loops', decision(run('done-check.mjs', { ...say('Done.', [EDIT]), stop_hook_active: true })), 'pass');
t('done: outside a kit project stays quiet', decision(run('done-check.mjs', { ...say('Done.', [EDIT]), cwd: plain })), 'pass');

// ── prompt-check ──
t('prompt: first message of a session is quiet', decision(run('prompt-check.mjs', { session_id: 'fresh-1', hook_event_name: 'UserPromptSubmit' })), 'pass');
spawnSync('git', ['init', '-q'], { cwd: proj }); spawnSync('git', ['add', '-A'], { cwd: proj });
spawnSync('git', ['-c', 'user.name=t', '-c', 'user.email=t@t', 'commit', '-qm', 'base'], { cwd: proj });
writeFileSync(join(proj, '.builder', '..', 'sentinel.txt'), 'x');
run('done-check.mjs', say('Here are the options.'));           // marks the end of the turn
const later = new Date(Date.now() + 5000);
writeFileSync(join(proj, 'build.mjs'), 'console.log("changed by another tool")'); utimesSync(join(proj, 'build.mjs'), later, later);
t('prompt: file changed by someone else since last turn is reported', ctx(run('prompt-check.mjs', { hook_event_name: 'UserPromptSubmit' })), /build.mjs/);

for (const d of [cfg, proj, plain]) rmSync(d, { recursive: true, force: true });
console.log(failed ? `\n${failed} of ${n} FAILED` : `\nall ${n} hook tests passed`);
process.exit(failed ? 1 : 0);
