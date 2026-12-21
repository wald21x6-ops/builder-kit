# Website research: three helpers in parallel

Run these at the research stage, after the target is fixed. Give each helper the BRIEF.md goal and only its own
section below. Fetch through the `research` skill's router. Each helper ends with a file in `.builder/research/`
that holds numbers, exact quotes and screenshots, not prose. Give each helper a spend cap, and check the real cost
after its first paid call.

## A. The business → BUSINESS.md
Sources: their website (footer included), Instagram, Facebook, Google Maps listing and reviews, and any directory listing.
- **Brand kit:** logo (best resolution found), colours (hex), fonts in use, photo style. Note whether the brand is
  worth keeping as it is or should be refreshed within its own colours.
- **Voice:** 5–10 exact lines of their copy and how they talk. Then the same messages rewritten sharper in that voice,
  with the facts unchanged.
- **The offer, as it is:** services, packages, prices, schedule, contact channels, booking method. Never change it.
  Flag anything confusing as a UX problem only.
- **Proof:** rating and review count, the best review quotes word for word, awards, years running, real numbers they
  state. Only what they actually claim.
- **Real assets:** the best real photos and videos (Instagram is usually better than the site).
- **The current site's problems:** speed, phone layout, broken parts, what a stranger can't tell in 3 seconds.

## B. Voice of the customer → VOICE.md
Sources: Google reviews of 3–5 competitors, one Reddit search on the niche ("first class nervous", "cancel contract"),
and the business's own negative reviews. Start with search-result snippets (free). Use a paid scraper only if those are too thin.
Capture exact quotes with counts:
- **Fears before buying** → hero subline and FAQ
- **Top complaints about the category** → each becomes a selling point
- **What people praise** → the words to use in headings
- **Questions people ask** → FAQ

## C. Design teardown and inspiration → TEARDOWN.md
- **Niche (5–8 sites):** the best in this niche worldwide, not just the local ones.
- **Category (5–10 sites):** the broader type (service business, SaaS, shop, portfolio). The strongest UI often lives here.
- **Where to look:** live-site galleries (Awwwards, Godly, Land-book, Lapa Ninja, SiteInspire, One Page Love), Mobbin
  or Refero for apps, and Dribbble, Pinterest and Behance for mood only. Most of those are unbuilt mockups.
- **For each kept site:** capture it at 1440×900 and 390×844 (`shot.mjs --full`), measure what you'd reuse with `--eval`
  (fonts, sizes, spacing, colours, transition and animation values), and click, hover and scroll it, because hidden states
  never show in a still. Note the first-screen message, the main call to action, clicks needed to book or buy, trust
  signals, how pricing is shown, the signature effect and the phone layout.

End with three lists:
- **Steal list:** pattern · from which site · measured values · which of our sections it serves
- **Beat list:** what every site in the niche does badly
- **Effects list:** signature effects worth rebuilding our own way, with a technique note

**Inspiration, never copying.** Take the pattern and the measured feel. Never take their code, images or brand. If
profile.md says "Design references: I choose them", skip helper C's search and ask the user for references instead.
Stop when new sources stop changing the steal list.
