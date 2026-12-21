---
name: website
description: >-
  Playbook for websites: business sites, landing pages, portfolios, agency sites, redesigns, clones of a reference site, and client revision rounds. Adds business, customer-voice and design research, one measured reference per section, a design board with the real hero built first, a hero-first section build loop, phone and laptop designed together, real working forms, a three-reviewer audit (stranger critic, claims and copy pass, code, accessibility and security), and revision rules that change only what was asked. Use it with the build skill whenever the job is a website or web page, including "make it like this site", "redesign my site", "the client sent changes", "fix the mobile version", "make this section look like X".
---

# Website playbook

Use this with `build`. It adds website-specific steps to each stage. `<kit>` = the Builder Kit folder named in the session-start notice (usually `~/.claude/skills/builder-kit`).

## Target (extra questions)
What makes a customer trust this business? Where do visitors come from (Google, Instagram, a link sent on
WhatsApp)? That decides phone-first and how much SEO matters. What real material exists (logo, photos, prices,
text)? Who approves the look: the user, or a client? Write the answers into BRIEF.md.

**Spec demo for a prospect** (a site built to win a client, not yet paid for): done means a private link that impresses on a
phone. Booking, sign-up and forms should look and feel real but store nothing, and the confirm step says plainly that it's a demo.
Set `X-Robots-Tag: noindex`, and use the prospect's logo and photos only privately.

## Research (extra)
Run the **three helpers in parallel** from `references/research.md`. The business deep-dive goes to BUSINESS.md, the voice of
the customer (fears, complaints, praise as exact quotes) to VOICE.md, and the design teardown plus gallery inspiration to
TEARDOWN.md, which ends with steal, beat and effects lists. Pick **one reference per section** from it. If profile.md says
"Design references: I choose them", don't find or fetch any yourself: ask the user for references and stop until you have them.
Measure references, don't just describe them: run `shot.mjs --eval` on the live site to read real fonts, sizes, spacing and timings.
**UI and UX only:** never change the offer, prices or strategy. Copy may be sharpened in the business's own voice.

## Design before code
1. **Concept first, components later.** From the research, propose **one recommended direction**, argued in a few lines,
   plus at most two alternatives described in a sentence each. Don't build three finished sites to choose from: two
   sites built from a menu ended up with the same bones under different paint. Converge using `references/design-board.md`,
   including its anti-generic checks.
2. **Write `DESIGN.md` before any page code.** It holds:
   - colours and type scale as named tokens, and spacing
   - the section list, each with its reference and measured values
   - the motion plan
   - a **phone plan per section** (keep / re-express / drop)
   - the asset plan (real vs. placeholder)

   Add the direction, its thesis and the hero copy (`references/design-board.md`).
3. **Build the real hero first and show it on a design board** (`references/design-board.md`): the hero embedded at
   390 and 1366 wide, with swatches, type specimens, a reference per section, and the Task Card underneath. That board is the
   one thing the user approves.
4. **Phone and laptop are designed together**, never "mobile later". Most visitors arrive on phones. In the data,
   mobile passes done afterwards silently dropped signature features, and the user had to ask for them back.

## Build: one section at a time, hero first
Follow `references/section-loop.md` (capture → drive the live reference → build in your tokens → check both sizes
→ compare side by side → look at the screenshot). Mark anything you didn't observe on the reference as "inferred",
never invented.

Defaults unless the brief says otherwise:
- A static site (plain HTML/CSS/JS or Astro), hosted free on Vercel or Cloudflare Pages.
- Next.js only if the site needs app features.
- Animation through CSS or GSAP, with reduced-motion respected.

**Forms must arrive somewhere real.** Wire them to an inbox, a Google Sheet or a database, and submit one test for real to
prove it lands. A "contact form" that sent nothing was the headline finding in one audit. A `mailto:` form failed on phones in another.

**Assets:** use the user's real assets first. Borrowed images or video from a reference are allowed **only** as labelled
placeholders (`data-placeholder`), each listed in LAUNCH.md as a blocker until it's replaced. Never invent reviews,
client logos or numbers. If the user supplies figures, mark them "from user" in DECISIONS.md.

## Prove it (website extras)
Run `page-check.js` at 390×844 and 1366×768 on the live URL, along with:
- screenshots at both sizes, with 4–5 frames through any scroll animation
- the real form submission arriving
- an independent critic who sees only the screenshots: "What does this company sell? What would you click?"

A hero that Claude's own checks approved was later called "very confusing", and a stranger's three-second read would have caught it.

Before calling it done, run the **audit** in `references/audit.md`: three independent reviewers in parallel. They are a stranger
critic; a finish review with a claims audit and copy pass (every promise must trace to BUSINESS.md); and a code,
accessibility, speed and security check.

## Revision rounds (client changes)
Follow `references/revisions.md`. The core rule is **change only what's listed.** First echo every requested change
back as a table (quote · where on the page · what you'll do). After a change, show one section before/after, then
roll it out. Unrequested "improvements" were reversed within hours, every time, in the data.

## Launch
Use `references/launch.md`, and put everything in LAUNCH.md as it comes up:
- domain connected
- placeholders replaced
- the form tested live
- privacy page if there's a form or login
- basic SEO (title, description, share image)
- analytics if wanted
- the client's written OK

Domain and DNS steps are in `backend-login/consoles/`.
