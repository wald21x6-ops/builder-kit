# The Task Card (stage 3 read-back)

One screen and one approval. It replaces dozens of later corrections. Keep it short: 20 seconds of reading.

```
━━━ TASK CARD ━━━
YOU ASKED     <their words, one line>
I'LL BUILD    <what will exist when done, one or two lines>
BECAUSE       <the research or goal reason, one line; say it if you changed their idea>
DONE WHEN     <the goal sentence from BRIEF.md, as a test>
FIRST WIN     <the first thing they'll see working, and roughly when>

PLAN          1. <riskiest part first> → you'll see: <what>
              2. ...
              3. Prove it on the real thing → first real use

YOUR HANDS    Steps only you can do (I'll walk you through each when we get there):
              - <console step> · <URL> · ~<minutes> · blocks: <stage>
              - <payment or login> · ...
COSTS         <service: cap>, or "free"
NOT DOING     <out of scope>
CHECK THIS    <any conflict: "you picked A, but your goal says B, so I'll do A unless you say otherwise">
━━━ approve / change something ━━━
```

## Light card (jobs under about an hour)
```
YOU ASKED   <their words>
I'LL DO     <one or two lines>, and nothing else
DONE WHEN   <the test>
YOUR HANDS  <steps only they can do, or "none">
```

## Rules
- **YOUR HANDS is never empty for login, payment, domain, email or phone jobs.** List every step up front. Steps
  discovered halfway cost hours: one sign-up took 9 hours because the user was pointed at a hidden screen.
- **Mark any step likely to hit a "prove you're human" check** (sign-ups, some data sites, phone verification) as a
  YOUR HANDS step. Claude doesn't solve those, and discovering one mid-build stalls everything.
- **FIRST WIN is visible.** If you reorder the user's request (for example, putting Google login at stage 4), say why
  and what they'll see first. "That's a weird plan" came from a reorder with no visible first step.
- **CHECK THIS appears only when there's a real conflict.** Don't invent one.
- After approval, write the card to `.builder/BRIEF.md` and the decisions to `.builder/DECISIONS.md`.
