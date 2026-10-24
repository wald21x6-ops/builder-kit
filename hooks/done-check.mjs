#!/usr/bin/env node
// Stop: if Claude changed or deployed something this turn and then claims it's done / fixed / live, it must have
// actually looked: a screenshot or page check run, an image opened, a live request made, or tests run, plus the
// proof block's "Looked at:" and "Not checked:" lines. Otherwise it is sent back once.
// "Said done without checking what the user would see" caused 58 corrections in the source data, despite a
// written rule saying "verify". A string match on the word "screenshot" is not a check, so this reads the tool calls.
import { writeFileSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { readEvent, pass, emit, findBuilderDir, readText, stateDir } from './lib.mjs';

const CLAIM = /\b(done|deployed|(is|now|went) live|shipped|fixed|it works|working now|all set|ready (for you|to use)|completed?|finished)\b/gi;
const NEGATED = /\b(not|n't|never|yet to|isn't|aren't|wasn't|haven't|hasn't|once|until|when|after|before|if)\b[^.!?\n]{0,30}$/i;
const EDIT_TOOLS = /^(Edit|Write|MultiEdit|NotebookEdit)$/;
const DEPLOY = /\bvercel\b[^\n]*(--prod|deploy)|\bnetlify\s+deploy|\bwrangler\s+(pages\s+)?deploy|\bfirebase\s+deploy|\bgit\s+push\b|\bsupabase\s+(db\s+push|functions\s+deploy)/i;
// Writes made through the shell count as changes too (sed -i, redirects, copies, generators).
const SHELL_WRITE = /\bsed\s+-i|\btee\b|[^2]>{1,2}\s*[\w./"'-]+\.(html|css|js|mjs|ts|tsx|jsx|json|md|py|astro|vue|svelte)\b|\b(cp|mv|copy|move)\s+\S+\s+\S+|\b(npm|npx|pnpm)\s+(create|init)\b|Set-Content|Out-File|Add-Content/i;
const VISUAL = /shot\.mjs|page-check/i;
const TESTS = /playwright|lighthouse|\bnpm\s+(run\s+)?test\b|\bpytest\b|\bnode\s+[^\n]*\btests?\b|ffprobe/i;
const REQUEST = /\b(curl|wget|Invoke-WebRequest|iwr)\b[^\n]*?(https?:\/\/[^\s'"]+)/i;
const CHECK_TOOL = /screenshot|read_page|get_page_text|preview_|navigate|javascript_tool|find$/i;

function lastTurn(transcriptPath) {
  const raw = readText(transcriptPath, 5e7);
  const turn = { text: [], tools: [] };
  if (!raw) return turn;
  const lines = raw.trim().split('\n');
  for (let i = lines.length - 1; i >= 0; i--) {
    let o; try { o = JSON.parse(lines[i]); } catch { continue; }
    if (o.type === 'user') {
      const c = o.message?.content;
      const isToolResult = Array.isArray(c) && c.some((x) => x?.type === 'tool_result');
      if (!isToolResult && !o.isMeta) break;             // the user's last real message: the turn starts here
      continue;
    }
    if (o.type !== 'assistant') continue;
    for (const x of o.message?.content || []) {
      if (x?.type === 'text') turn.text.unshift(x.text);
      if (x?.type === 'tool_use') turn.tools.unshift({ name: x.name, input: x.input || {} });
    }
  }
  return turn;
}

function realClaim(text) {
  for (const m of text.matchAll(CLAIM)) {
    const before = text.slice(Math.max(0, m.index - 60), m.index);
    const after = text.slice(m.index + m[0].length, m.index + m[0].length + 12);
    if (NEGATED.test(before) || /^\s*(yet|once|when)\b/i.test(after)) continue;
    return true;
  }
  return false;
}

try {
  const ev = readEvent();
  const bd = findBuilderDir(ev.cwd);
  // Mark the end of this turn, so prompt-check can spot files changed by someone else before the next message.
  if (bd) { try { writeFileSync(join(stateDir(dirname(bd)), `lastturn-${ev.session_id}.txt`), String(Date.now())); } catch {} }
  if (ev.stop_hook_active) pass();                         // already sent back once: never loop
  if (!bd) pass();
  const turn = lastTurn(ev.transcript_path);
  const text = ev.last_assistant_message || turn.text.join('\n');
  if (!text || /\?\s*$/.test(text.trim())) pass();          // ending on a question to the user
  if (!realClaim(text)) pass();

  const shell = (t) => /^(Bash|PowerShell)$/.test(t.name) ? String(t.input.command || '') : '';
  const changed = turn.tools.some((t) => EDIT_TOOLS.test(t.name) || DEPLOY.test(shell(t)) || SHELL_WRITE.test(shell(t)));
  if (!changed) pass();                                      // a status answer, not a claim about new work

  // A real check is: a screenshot that was then opened, a page check, tests, a browser tool, or a request to THIS
  // project's own URL (localhost, a file, or a URL written in the project notes). curl to any random site isn't one.
  const notes = (readText(join(bd, 'CURRENT.md'), 20000) || '') + (readText(join(bd, 'BRIEF.md'), 20000) || '');
  const ownUrl = (u) => /localhost|127\.0\.0\.1|\[::1\]|\.local\b|\.test\b/i.test(u) ||
    (() => { try { return notes.includes(new URL(u).host); } catch { return false; } })();
  const openedImage = turn.tools.some((t) => t.name === 'Read' && /\.(png|jpe?g|webp|gif)$/i.test(String(t.input.file_path || '')));
  const looked = turn.tools.some((t) => {
    const c = shell(t);
    if (VISUAL.test(c)) return openedImage || /--eval|--steps/.test(c);
    if (TESTS.test(c)) return true;
    const m = c.match(REQUEST);
    if (m) return ownUrl(m[2]);
    return t.name.startsWith('mcp__') && CHECK_TOOL.test(t.name.split('__').pop());
  }) || (openedImage && turn.tools.some((t) => VISUAL.test(shell(t))));
  const lookedLine = /looked at:\s*\S{3,}/i.test(text);
  const notCheckedLine = /not checked:\s*\S{2,}/i.test(text);
  if (looked && lookedLine && notCheckedLine) pass();

  const missing = [];
  if (!looked) missing.push('no check was actually run this turn (screenshot or page-check with shot.mjs, opening the screenshot, a live request, or tests)');
  if (!lookedLine) missing.push('the "👀 Looked at:" line');
  if (!notCheckedLine) missing.push('the "🚫 Not checked:" line (write "nothing" if everything was checked)');
  emit({
    decision: 'block',
    reason: `You changed or deployed something and said it's done, but ${missing.join('; ')}. ` +
      'Check the real thing the user will see (live URL, their screen sizes, each kind of user, the real backend path; ' +
      'see the build skill\'s references/prove-it.md), then end with the proof block.',
  });
} catch { pass(); }
