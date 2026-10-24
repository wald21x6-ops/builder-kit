# Revision rounds

Revision rounds produced the most avoidable corrections in the data. Claude applied a narrow request too broadly
("make the heading left-aligned" became "left-align everything"; "remove the wheel" deleted the whole card deck),
"improved" things nobody asked about, and checked from still screenshots that missed motion problems.

## Before changing anything
1. **Echo every requested change as a table** and get one OK:

   | # | Their words (quote) | Where (page · section · element) | What I'll do | Size of change |
   |---|---|---|---|---|

   For client comments from Figma, PDFs or screenshots, match each comment to the exact section. In one round three of
   them were placed on the wrong section while an audit claimed all comments "held up".
2. **Check DECISIONS.md** for anything the change would undo. If a change reverses a client or user decision, ask first.
3. **List what you will NOT touch** on the Task Card. If you'd improve something else, put it in a "Suggestions" list
   instead of doing it.

## While changing
- An instruction applies only to the element it names. "Make this smaller" means that element, not every similar one.
- Brand assets (logos, colours, client photos) are never altered without being asked.
- One section first: show before/after, then roll out the rest.

## Checking
- Static screenshots miss motion. For anything that moves, take 4–5 frames across the scroll, and check timing (no dead
  scroll where nothing happens, no flash between sections).
- Check at the user's own screen size and a phone, on the **live** URL with a cache-busting link (`?v=<time>`). In the
  data the user saw an old cached version and thought the change hadn't been made.
- Tick each row of the change table against the screenshot in the report.
- Add one line to the proof block: `Changed files: <git diff --stat summary>`. Anything outside the listed areas is reverted or explained.
