#!/usr/bin/env node
// PreToolUse(AskUserQuestion): question boxes are where non-technical users get lost ("wdym", "tell more for me to
// make decision", "idk what you mean by slice"). If a box uses unexplained jargon or internal codes, has options
// with no explanation, or hides the recommendation, send it back once to be rewritten.
import { createHash } from 'node:crypto';
import { join } from 'node:path';
import { readEvent, pass, deny, context, stateDir, readJSON, writeJSON, profileSaysTechnical } from './lib.mjs';

const JARGON = ['API', 'OAuth', 'DNS', 'env var', 'environment variable', 'repo', 'repository', 'deploy', 'deployment',
  'SSR', 'webhook', 'endpoint', 'schema', 'migration', 'token', 'CLI', 'SDK', 'npm', 'framework', 'backend', 'frontend',
  'JSON', 'YAML', 'CORS', 'SSL', 'TLS', 'CDN', 'middleware', 'runtime', 'commit', 'pull request', 'localhost',
  'server-side', 'client-side', 'RLS', 'row level security', 'JWT', 'cron', 'SMTP', 'MX record', 'CNAME', 'A record',
  'TTL', 'LCP', 'CLS', 'hydration', 'SPA', 'PWA', 'ORM', 'SIP', 'PSTN', 'latency', 'TTS', 'STT', 'LLM', 'worktree',
  'staging', 'build step', 'static site', 'template', 'analytics', 'magic link', 'hash', 'stack', 'slug', 'payload',
  'serverless', 'edge function', 'bucket', 'query', 'regex', 'viewport', 'breakpoint', 'component', 'props', 'state management',
  'slice', 'lane', 'scaffold', 'refactor', 'linter', 'pixel', 'event tracking', 'conversion tracking', 'UTM', 'OG image', 'favicon'];
const CODES = [/\b(task|step|gate|phase|slice|batch|stage|lane|ticket|item|option)\s*[#-]?\d+[a-z]?\b/i, /\b[A-Z]{1,3}-\d{2,4}\b/];  // "Task 1c", "D-014"

const CHECKS = 'Before asking: (1) Could someone with no technical background choose from each option\'s text alone? ' +
  '(2) Recommended option first, labelled "(Recommended)". (3) Is the answer already in .builder/ files or earlier ' +
  'messages? Then don\'t ask. (4) A visual choice comes with a screenshot to look at. (5) After the answer: if it ' +
  'contradicts your recommendation or the goal, say so in one line before building.';

try {
  const ev = readEvent();
  if (ev.tool_name !== 'AskUserQuestion') pass();
  if (profileSaysTechnical()) context('PreToolUse', CHECKS);

  const qs = ev.tool_input?.questions || [];
  const text = qs.map((q) => [q.question, ...(q.options || []).flatMap((o) => [o.label, o.description])].join(' \n ')).join(' \n ');
  const problems = [];
  // A term followed by "(...)" counts as explained, except "(Recommended)".
  const words = JARGON.filter((t) => new RegExp(`\\b${t.replace(/ /g, '\\s+')}s?\\b(?!\\s*\\((?!recommended))`, 'i').test(text));
  if (words.length) problems.push(`unexplained terms: ${words.join(', ')}`);
  const code = CODES.map((re) => text.match(re)).find(Boolean);
  if (code) problems.push(`an internal label the user never saw ("${code[0]}"): describe the thing instead`);
  for (const q of qs) {
    const opts = q.options || [];
    const clean = (s) => String(s || '').toLowerCase().replace(/\(recommended\)|[^a-z0-9 ]/g, '').trim();
    const bare = opts.filter((o) => {
      const d = clean(o.description);
      return d.split(/\s+/).filter(Boolean).length < 4 || d === clean(o.label);   // "x", or the label repeated
    });
    if (bare.length) problems.push(`option(s) without a real explanation (say what happens if they pick it, in a short sentence): ${bare.map((o) => `"${o.label}"`).join(', ')}`);
    const long = opts.filter((o) => String(o.label || '').split(/\s+/).length > 8);
    if (long.length) problems.push('option labels longer than 8 words (move detail into the description)');
    if (!q.multiSelect && opts.length > 1 && !opts.some((o) => /recommended/i.test(o.label || ''))) {
      problems.push(`no "(Recommended)" option in "${String(q.question).slice(0, 60)}": put your pick first and label it`);
    }
  }
  if (!problems.length) context('PreToolUse', CHECKS);

  // Send back once per distinct question set, so a deliberate second attempt goes through.
  const h = createHash('sha1').update(text).digest('hex').slice(0, 16);
  const p = join(stateDir(ev.cwd), 'asked.json');
  const seen = readJSON(p, {});
  if (seen[h]) context('PreToolUse', CHECKS);
  seen[h] = Date.now(); writeJSON(p, seen);
  deny('Rewrite this question box before showing it: ' + problems.join('; ') + '. Use everyday words, or add a ' +
    'five-word explanation in brackets the first time ("DNS (the internet\'s address book)"). ' + CHECKS);
} catch { pass(); }
