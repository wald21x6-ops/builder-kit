#!/usr/bin/env node
// Stop: if Claude changed or deployed something this turn and then claims it's done / fixed / live, it must have
// actually looked: a screenshot or page check run, an image opened, a live request made, or tests run, plus the
// proof block's "Looked at:" and "Not checked:" lines. Otherwise it is sent back once.
// "Said done without checking what the user would see" caused 58 corrections in the source data, despite a
// written rule saying "verify". A string match on the word "screenshot" is not a check, so this reads the tool calls.
import { readEvent, pass, emit, findBuilderDir, readText } from './lib.mjs';

const CLAIM = /\b(done|deployed|(is|now|went) live|shipped|fixed|it works|working now|all set|ready (for you|to use)|completed?|finished)\b/gi;
const NEGATED = /\b(not|n't|never|yet to|isn't|aren't|wasn't|haven't|hasn't|once|until|when|after|before|if)\b[^.!?\n]{0,30}$/i;
const EDIT_TOOLS = /^(Edit|Write|MultiEdit|NotebookEdit)$/;
const DEPLOY = /\bvercel\b[^\n]*(--prod|deploy)|\bnetlify\s+deploy|\bwrangler\s+(pages\s+)?deploy|\bfirebase\s+deploy|\bgit\s+push\b|\bsupabase\s+(db\s+push|functions\s+deploy)/i;
const CHECK_CMD = /shot\.mjs|page-check|curl\b[^\n]*https?:\/\/|wget\s+https?:|playwright|lighthouse|\bnpm\s+(run\s+)?test\b|\bpytest\b|\bnode\s+[^\n]*test|ffprobe|research\.mjs\s+get/i;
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
  if (ev.stop_hook_active) pass();                         // already sent back once: never loop
  if (!findBuilderDir(ev.cwd)) pass();
  const turn = lastTurn(ev.transcript_path);
  const text = ev.last_assistant_message || turn.text.join('\n');
  if (!text || /\?\s*$/.test(text.trim())) pass();          // ending on a question to the user
  if (!realClaim(text)) pass();

  const changed = turn.tools.some((t) => EDIT_TOOLS.test(t.name) ||
    (/^(Bash|PowerShell)$/.test(t.name) && DEPLOY.test(String(t.input.command || ''))));
  if (!changed) pass();                                      // a status answer, not a claim about new work

  const looked = turn.tools.some((t) =>
    (/^(Bash|PowerShell)$/.test(t.name) && CHECK_CMD.test(String(t.input.command || ''))) ||
    (t.name === 'Read' && /\.(png|jpe?g|webp|gif)$/i.test(String(t.input.file_path || ''))) ||
    (t.name.startsWith('mcp__') && CHECK_TOOL.test(t.name.split('__').pop())));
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
