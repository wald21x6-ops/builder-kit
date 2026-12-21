# Design board: one direction, one approval

Concept first, components later. Sites assembled from a menu of components end up with the same bones under different paint.

## Converge
1. From TEARDOWN.md, sketch 3–5 concepts, then kill all but one. Test each against the goal, the customers' fears
   (VOICE.md), the business's real brand and assets, and one question: "would this look AI-made?"
2. Recommend **one** direction, argued in 3–5 lines, and give it a name. Describe at most two alternatives, one sentence each.
   Never build several finished sites to pick from.

## Anti-generic checks (write them into DESIGN.md)
No default Inter- or Roboto-only type, no purple-to-blue gradient hero, no centred-everything grid by default, no stock-photo
hero, no emoji icons, no fake dashboards or made-up stats. Ban whatever "AI look" the niche's own sites already overuse.

## DESIGN.md additions
Besides tokens, sections, motion, the phone plan and the asset plan, add:
- **Direction:** its name, a one-paragraph thesis, and what the first 5 seconds must do.
- **Copy:** the hero line, subline and call to action in the business's own voice (from BUSINESS.md), sharpened, plus FAQ from VOICE.md.

## The visual board
One HTML page in `.builder/board/` containing:
- the direction name and thesis
- **the real hero, built first and embedded as iframes at 390 and 1366 wide**
- colour swatches with hex values and type specimens at real sizes
- one reference shot per section, with its measured values beside it
- motion notes
- the Task Card at the bottom

Show it with `shot.mjs`. A real, working hero gets approved in one round, where a written description took several.
The board plus the card is the only plan the user reads, so don't restate it across BRIEF.md, DESIGN.md prose and chat.
