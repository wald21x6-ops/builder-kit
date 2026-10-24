#!/usr/bin/env node
// PreToolUse(Bash|PowerShell|mcp__*): one process runs all command checks, so each command pays for one Node start.
//   danger:  irreversible deletes / resets / drops. Inside the project: ask the user. Outside it: deny.
//            MCP tools that delete or drop are checked too (a connector "delete" once hit the wrong project).
//   publish: before anything goes live, show files this session didn't change, anything unverified, open launch
//            blockers, and a .builder/ folder that would be published. Deploys once shipped another session's work.
//   spend:   paid API calls need a cap in SPEND.md, and stop when spent reaches the cap. Scripts are opened and
//            scanned, because the 9,000-credit outage came from a loop inside a script, not a visible curl.
import { join, dirname, resolve, isAbsolute } from 'node:path';
import { existsSync, statSync } from 'node:fs';
import { readEvent, pass, emit, findBuilderDir, stateDir, readText, git, configDir } from './lib.mjs';

// ── danger ───────────────────────────────────────────────────────────────────
const RM_RF = /\brm\b(?=[^\n;|&]*\s-(?:[a-zA-Z]*r[a-zA-Z]*|-recursive)\b)(?=[^\n;|&]*\s-(?:[a-zA-Z]*f[a-zA-Z]*|-force)\b)/i;
const DANGER = [
  [RM_RF, 'recursive force delete (rm -rf)'],
  [/Remove-Item\b(?=[^\n;|]*-Recurse)(?=[^\n;|]*-Force)/i, 'recursive force delete (Remove-Item -Recurse -Force)'],
  [/\bgit\s+push\b[^\n;|&]*(--force\b(?!-with-lease)|\s-f\b)/i, 'force push (overwrites shared history)'],
  [/\bgit\s+reset\s+--hard\b/i, 'hard reset (throws away unsaved work)'],
  [/\bgit\s+clean\b[^\n;|&]*-[a-zA-Z]*f/i, 'git clean -f (deletes untracked files)'],
  [/\bgit\s+branch\s+-D\b/i, 'force branch delete'],
  [/\b(del|erase)\s+\/s\b|\brmdir\s+\/s\b|\bformat\s+[a-z]:/i, 'recursive delete / format'],
  [/\bdrop\s+(database|table|schema)\b|\btruncate\s+(table\s+)?\w/i, 'database DROP/TRUNCATE'],
  [/\bsupabase\s+db\s+reset\b|\bvercel\s+(remove|rm)\b|\bgh\s+repo\s+delete\b/i, 'deleting a database, deployment or repository'],
];
// Build output and caches are regenerated, so clearing them is routine.
const SAFE_TARGET = /^(\.\/)?(dist|build|out|\.next|\.nuxt|\.astro|\.cache|\.turbo|coverage|node_modules|tmp|temp)([\\/].*)?$/i;
const SAFE_ANYWHERE = /(AppData[\\/]Local[\\/]Temp|[\\/]tmp[\\/]|\$TEMP|%TEMP%|scratchpad)/i;
const MCP_DESTRUCTIVE = /(delete|drop|destroy|remove|reset|truncate|pause_project|purge|wipe)/i;

function targetsOf(cmd) {
  // Very rough: the non-flag words after rm / Remove-Item.
  const m = cmd.match(/\b(rm|Remove-Item)\b([^\n;|&]*)/i);
  return m ? m[2].split(/\s+/).filter((w) => w && !w.startsWith('-')).map((w) => w.replace(/^["']|["']$/g, '')) : [];
}

function danger(cmd, ev, projectRoot) {
  const hit = DANGER.find(([re]) => re.test(cmd));
  if (!hit || SAFE_ANYWHERE.test(cmd)) return null;
  const targets = targetsOf(cmd);
  if (targets.length && targets.every((t) => SAFE_TARGET.test(t))) return null;
  const cwd = resolve(ev.cwd || process.cwd());
  const home = resolve(process.env.HOME || process.env.USERPROFILE || '/');
  const abs = targets.map((t) => (isAbsolute(t) ? resolve(t) : resolve(cwd, t)));
  const outside = abs.some((p) => p === home || /^[a-z]:\\?$/i.test(p) || p === '/' ||
    !(projectRoot ? p.startsWith(resolve(projectRoot)) : p.startsWith(cwd)));
  const reason = `This is a ${hit[1]}. It can't be undone.\nCommand: ${cmd.trim().slice(0, 300)}\n` +
    'Tell the user exactly what will be destroyed, in plain words, and get their yes for this specific path.';
  return { decision: outside && targets.length ? 'deny' : 'ask', reason: outside && targets.length
    ? reason + ' This target is outside the project folder, so it is blocked: the user should run it themselves if they really want it.'
    : reason };
}

function dangerMcp(ev) {
  const name = String(ev.tool_name || '');
  const input = JSON.stringify(ev.tool_input || {});
  const sql = /\b(drop\s+(table|database|schema)|truncate\s|delete\s+from\s+\w+\s*(;|$|")(?![^"]*where))/i.test(input);
  if (!MCP_DESTRUCTIVE.test(name.split('__').pop() || '') && !sql) return null;
  return { decision: 'ask', reason: `The connector action "${name.split('__').pop()}" deletes or resets something` +
    `${sql ? ' (the SQL drops, truncates, or deletes without a WHERE)' : ''}. Say exactly which project and what will be lost, and get the user's yes.` };
}

// ── publish ──────────────────────────────────────────────────────────────────
const DEPLOY = /\bvercel\b[^\n|&;]*(--prod\b|\bdeploy\b)|\bnetlify\s+deploy\b[^\n]*--prod|\bwrangler\s+(pages\s+)?deploy\b|\bfirebase\s+deploy\b|\bsupabase\s+(db\s+push|functions\s+deploy)\b|\bgh-pages\b|\bnpm\s+publish\b|\bfly\s+deploy\b|\brailway\s+up\b|\bgit\s+push\b/i;

function publish(cmd, ev, b) {
  if (!b || !DEPLOY.test(cmd)) return null;
  const root = dirname(b), notes = [];
  if (existsSync(join(root, '.git'))) {
    const st = stateDir(root);
    const mine = (readText(join(st, `edits-${ev.session_id}.txt`)) || '')
      .split('\n').filter(Boolean).map((p) => p.replace(/\\/g, '/').toLowerCase());
    const started = Number(readText(join(st, `started-${ev.session_id}.txt`)) || 0);
    const changed = (git(root, 'status --porcelain') || '').split('\n').filter(Boolean)
      .map((l) => l.slice(3).trim().replace(/^"|"$/g, '')).filter((f) => !f.startsWith('.builder/'));
    const foreign = [], generated = [];
    for (const f of changed) {
      if (mine.some((m) => m.endsWith(f.toLowerCase()))) continue;
      let t = 0; try { t = statSync(join(root, f)).mtimeMs; } catch {}
      (started && t > started && /(lock|\.json$|^dist\/|^build\/|^\.next\/|^out\/)/i.test(f) ? generated : foreign).push(f);
    }
    if (foreign.length) notes.push(`${foreign.length} changed file(s) were NOT made by this session and would go live too:\n  ` +
      foreign.slice(0, 12).join('\n  ') + (foreign.length > 12 ? '\n  …' : ''));
    if (generated.length) notes.push(`(${generated.length} generated file(s) changed during this session: ${generated.slice(0, 5).join(', ')})`);
    const ignore = (readText(join(root, '.gitignore')) || '') + (readText(join(root, '.vercelignore')) || '');
    if (!/^\/?\.builder\/?\s*$/m.test(ignore)) notes.push('.builder/ is not in .gitignore/.vercelignore, so project notes (client details, caps) could go public. Add it first.');
  }
  const current = readText(join(b, 'CURRENT.md'), 20000) || '';
  const unverified = current.split('\n').filter((l) => !l.includes('<') && /unverified|not (yet )?(checked|tested|verified)/i.test(l));
  if (unverified.length) notes.push('CURRENT.md still marks these as unverified:\n  ' + unverified.slice(0, 6).join('\n  '));
  const launch = readText(join(b, 'LAUNCH.md'), 20000) || '';
  const blockers = launch.split('\n').filter((l) => /^\s*- \[ \]/.test(l) && /blocker:\s*yes/i.test(l) && !l.includes('<item>'));
  if (blockers.length) notes.push(`${blockers.length} open launch blocker(s) in LAUNCH.md (fine for a preview; say so if this goes to the real domain).`);
  if (!notes.length) return null;
  return { decision: 'ask', reason: 'Publish check:\n' + notes.join('\n') +
    '\nTell the user plainly what will go live that this session did not make or verify, and get a yes before deploying.' };
}

// ── spend ────────────────────────────────────────────────────────────────────
const w = (alts) => new RegExp(`(?<![a-z])(${alts})s?(?![a-z])`, 'i');
const SERVICES = [
  ['ElevenLabs', /elevenlabs/i], ['Apify', /apify/i], ['Firecrawl', /firecrawl/i],
  ['OpenAI', /api\.openai\.com|from\s+['"]openai['"]|import\s+openai|new\s+OpenAI\(/i], ['Anthropic API', /api\.anthropic\.com|@anthropic-ai\/sdk|import\s+anthropic/i],
  ['xAI', /api\.x\.ai/i], ['Replicate', /replicate/i], ['fal', /(?<![a-z])fal\.(run|ai)|@fal-ai/i], ['Telnyx', /telnyx/i], ['Twilio', /twilio/i],
  ['Vapi', /vapi\.ai|(?<![a-z])vapi(?![a-z])/i], ['Retell', /retell/i], ['Kie.ai', /kie\.ai/i],
  ['Higgsfield', /higgsfield/i], ['Runway', /runwayml/i], ['Deepgram', /deepgram/i], ['Stripe (live)', /sk_live_[A-Za-z0-9]/],
];
const ACTION = w('generate|create|text[_-]?to[_-]?speech|tts|music|sound|video|image|call|dial|run|execute|start|batch|clone|transcribe|scrape|crawl|extract|completion|message|response|prediction|actor|post|fetch|request|chat|speak|synthesi[sz]e|convert');
const READ_ONLY = w('subscription|balance|usage|credit|quota|billing|user|me|account|model|voice|list|status|get');
const SCRIPT = /\b(node|python3?|py(?:\s+-3)?|bun|deno|tsx|ts-node)\s+(?:-[^\s]+\s+)*["']?([^\s"';|&]+\.(m?js|cjs|ts|py))["']?|\b(npm|pnpm|yarn)\s+(?:run\s+)?([\w:.-]+)/i;

function scriptText(cmd, cwd) {
  const m = cmd.match(SCRIPT);
  if (!m) return '';
  if (m[2]) {
    const p = isAbsolute(m[2]) ? m[2] : join(cwd, m[2]);
    return readText(p, 400000) || '';
  }
  const pkg = readText(join(cwd, 'package.json'));
  try {
    const line = JSON.parse(pkg || '{}').scripts?.[m[5]];
    if (!line) return '';
    return line + '\n' + scriptText(line, cwd);     // one level of indirection: "test:calls": "node sim.mjs"
  } catch { return ''; }
}

const num = (s) => { const m = String(s || '').replace(/,/g, '').match(/-?\d+(\.\d+)?/); return m ? Number(m[0]) : null; };

function spend(text, ev, b, cmd) {
  if (/research[\\/]+scripts[\\/]+/i.test(text)) return null;   // the research router has its own caps and ledger
  const cwd = ev.cwd || process.cwd();
  let hit = SERVICES.find(([, re]) => re.test(text));
  let viaScript = false;
  if (!hit && cmd) {
    const body = scriptText(cmd, cwd);
    if (body) { hit = SERVICES.find(([, re]) => re.test(body)); viaScript = !!hit; }
  }
  if (!hit) return null;
  if (!viaScript) {
    if (!ACTION.test(text)) return null;
    const stripped = text.replace(new RegExp(READ_ONLY.source, 'gi'), ' ');
    if (READ_ONLY.test(text) && !ACTION.test(stripped)) return null;
  }
  const sheetPath = b ? join(b, 'SPEND.md') : join(configDir(), 'builder', 'SPEND.md');
  const sheet = readText(sheetPath) || '';
  const name = hit[0].split(' ')[0];
  const row = sheet.split('\n').find((l) => l.startsWith('|') && new RegExp(name, 'i').test(l));
  const cells = row ? row.split('|').map((c) => c.trim()) : [];
  const cap = num(cells[3]), spent = num(cells[4]);
  const where = viaScript ? `This script calls ${hit[0]} (a paid service).` : `Paid service: ${hit[0]}.`;
  if (cap == null) {
    return { decision: b ? 'deny' : 'ask', reason: `${where} Before spending: (1) check the current balance (read-only calls are allowed), ` +
      `(2) add a row for ${hit[0]} to ${b ? '.builder/SPEND.md' : sheetPath} with the balance and a cap in dollars or credits (ask the user for the cap), ` +
      '(3) run ONE small test, (4) then run the real job and update "Spent so far". Prefer a free option when one exists, and ' +
      'never loop paid calls without a running total.' };
  }
  if (spent != null && spent >= cap) {
    return { decision: 'deny', reason: `${hit[0]} has reached its cap in SPEND.md (spent ${spent} of ${cap}). Stop and tell the user. ` +
      'Only the user can raise the cap.' };
  }
  return { decision: 'context', reason: `Spend note: ${hit[0]} cap ${cap}, spent so far ${spent ?? 'unknown'}. ` +
    `Estimate this run's cost first${viaScript ? ' (this script may loop: check how many calls it makes)' : ''}, and update "Spent so far" right after.` };
}

// ── runner ───────────────────────────────────────────────────────────────────
try {
  const ev = readEvent();
  const isMcp = String(ev.tool_name || '').startsWith('mcp__');
  const cmd = isMcp ? '' : String(ev.tool_input?.command || '');
  const text = isMcp ? `${ev.tool_name} ${JSON.stringify(ev.tool_input || {})}` : cmd;
  if (!text.trim()) pass();
  const b = findBuilderDir(ev.cwd);
  const root = b ? dirname(b) : null;
  const results = [
    isMcp ? dangerMcp(ev) : danger(cmd, ev, root),
    isMcp ? null : publish(cmd, ev, b),
    spend(text, ev, b, cmd),
  ].filter(Boolean);
  if (!results.length) pass();
  const rank = { deny: 3, ask: 2, context: 1 };
  results.sort((x, y) => rank[y.decision] - rank[x.decision]);
  const top = results[0];
  const all = results.map((r) => r.reason).join('\n\n');
  if (top.decision === 'context') emit({ hookSpecificOutput: { hookEventName: 'PreToolUse', additionalContext: all } });
  emit({ hookSpecificOutput: { hookEventName: 'PreToolUse', permissionDecision: top.decision, permissionDecisionReason: all } });
} catch { pass(); }
