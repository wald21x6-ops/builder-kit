# Prove it (stage 5)

"Claude didn't check what I'd actually see" caused 39 corrections, more than any other cause except misreading.
These checks exist because the user can only judge what they see.

## Tools
- **Screenshots at any size:** `node "<kit>/tools/shot.mjs" --url <url> --size 390x844,1366x768 --out shot.png`
  (`--full` for the whole page, `--dark`, `--scroll 900`, `--console` for errors). Read the PNGs yourself.
  `<kit>` is the Builder Kit folder named in the session-start notice (usually `~/.claude/skills/builder-kit`).
- **Page health check:** `node "<kit>/tools/shot.mjs" --url <url> --size 390x844 --eval "$(cat "<kit>/tools/page-check.js")"`.
  It reports broken images, sideways scrolling, cut-off text, off-screen elements, too-small tap targets,
  missing alt text and console errors.
- **Click through it:** `node "<kit>/tools/shot.mjs" --url <url> --size 390x844 --steps '[{"click":"#menu"},{"expect":"nav"},{"shot":"menu"}]'`.
  The page check lists `controlsToClickOnce`, so click each one once. Steps report PASS/FAIL, and warn when a button is
  covered by something else.
- **Independent critic:** start a fresh subagent with only the screenshots, the goal sentence and who it's for.
  Ask: "What is this, what would you do next, what looks broken or confusing?" Fix what it finds that holds up.

## Check what the user will see, not what the code says
| Check | How |
|---|---|
| **The live version** | Check the deployed URL after every deploy. Local passes hid live-only bugs twice in the data |
| **Their screen sizes** | 390×844 phone and 1366×768 laptop, plus the user's own window size if known (ask once and save it to profile.md) |
| **Every user state** | Visitor, signed-in customer, owner/admin, wrong account. Clear the session between them. One "button missing" bug only showed for an already-signed-in owner |
| **Real backend path** | Make one real request through production with real keys (sign up, save, send). Stubbed tests went green for 4 days while production was broken |
| **Motion and scroll effects** | 4–5 frames across the scroll range (`--scroll` at several points), not one still |
| **Visual quality** | Look at the screenshots for specks, overlaps, cropped faces and wrong colours. "45/45 tests passed" coexisted with visible defects |
| **Voice and calls** | Judge from the recording (latency heard, words said), not server logs |
| **Instructions you followed** | Re-read the user's last request and tick each item against the screenshot |
| **Changes you didn't intend** | `git diff --stat`: anything outside the asked-for area gets reverted or flagged |
| **Every control once** | Menus, buttons, video, forms, links, via `--steps`. A phone menu that trapped users and videos that played as audio only were found by clicking, not by screenshots |
| **It opens the way you said** | Open the deliverable exactly as you'll tell the user (the link, a double-click, a fresh terminal with their shell). Handing over a command for the wrong terminal, or a server that died silently, caused 5 corrections in one case |
| **Short laptop screens** | Also check 1366×600 (a laptop with the browser's bars showing). Full-screen sections and fixed headers break there first |
| **Project notes not public** | After a deploy, `curl -I <live-url>/.builder/BRIEF.md` must return 404 |
| **Documents and videos** | Open the actual output file at the size it will be seen. A PDF goes on a phone at 390px, so render the page and read it. Check video length and that the sound plays |
| **Claims in the words** | Every price, number, feature or "verified" statement on the page is true. A critic only sees pictures, so check the text yourself |

## The proof block (end every build report with it)
```
✅ Works:        <what you verified, in the user's words>
🔗 Where:        <live URL> · commit <short sha> · deployed: yes/no
👀 Looked at:    <sizes, states, pages actually checked>
🚫 Not checked:  <anything you couldn't check, and why; never hide this>
🖱 Open it:      <the link to click, or exactly how to open the file>
⏭ Next:         <next step, or the open LAUNCH.md item>
```
Use the same block, shorter, for mid-build updates that claim something works.

If something couldn't be checked, say so in "Not checked". Don't call it done. Shipping a part marked "genuinely
unverified" led to the user finding it dead on their phone ten days later.
