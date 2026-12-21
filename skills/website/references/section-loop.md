# The section loop (one section at a time, hero first)

Seven steps, in order. Each one exists because skipping it caused a specific failure in the data.

1. **Capture the reference at both sizes in one pass.**
   `node "<kit>/tools/shot.mjs" --url <ref> --size 1440x900,390x844 --full --out ref.png`, then read the PNGs.
   Measure what you'll reuse with `--eval`. Example:
   `--eval "(() => { const h = document.querySelector('h1'); const s = getComputedStyle(h); return {font: s.fontFamily, size: s.fontSize, weight: s.fontWeight, lh: s.lineHeight, color: s.color}; })()"`
   For motion, sample the same element at several `--scroll` positions, and read `transition` and `animation` values.
2. **Drive the live reference yourself.** Click every control, open every menu, hover, and scroll. Anything hidden until
   clicked (menus, dropdowns, modals) never appears in a still capture. A menu built from a still capture came out 0% like the
   real one. Write down what you observed, and mark the rest "inferred".
3. **Build it in the project's own tokens** (DESIGN.md colours, type and spacing), not the reference's code. Take
   the *pattern* and the measured feel. Don't copy their code or brand.
4. **Check in a real browser at both sizes:** `shot.mjs --size 1366x768,390x844` plus `page-check.js`. Check it
   in the actual browser, not an editor preview.
5. **Compare side by side** with the reference at matched sizes. Name the differences in numbers ("their heading is
   64px, ours 48px").
6. **Look at the screenshot like a visitor would.** Numbers pass while a design still looks broken: a clipped panel
   and a lopsided margin both passed measurements and were caught by eye.

7. **Verdict, then stop.** Ask one yes/no question per section: "would this sit next to the reference without looking
   cheaper?" If not, name the 1–3 biggest gaps and fix only those. Allow three rounds at most, then move on and log the gap
   in LOG.md. Open-ended "improve this" loops find five new things forever.

**Sign-off points:** the hero (on the design board) and the first inner-page template. One site had four full restarts
without an early sign-off. Once the user has approved a real, working hero and one inner page, build the rest straight through:
show progress with links, but don't stop for an OK on every section.
