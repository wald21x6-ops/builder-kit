# Where to look, by job type

Add the current year to searches ("2026") and prefer sources from the last 12 months. Tools, consoles and prices change fast.

## Website
1. **Direct competitors (3–5):** the best local ones plus the best national ones. Do a UX teardown of each from its live site at
   phone and laptop sizes:
   - The first-screen message (can a stranger tell what they sell in 3 seconds?)
   - Main call to action: wording, placement, colour, and how often it repeats
   - Navigation, and how many clicks it takes to book, buy or contact
   - Trust signals: reviews, logos, numbers, guarantees, real photos vs stock
   - How pricing is shown, and the contact options (WhatsApp, call, form)
   - Image sizes and types, and the overall vibe (premium, friendly, technical)
   - Phone layout, and anything annoying (pop-ups, slow loads)

   Write down what to copy, what to beat, and what everyone gets wrong.
2. **Design references, one per section:** Dribbble and Pinterest (sign-in profile helps), Awwwards, Godly, Land-book,
   Lapa Ninja, SiteInspire, and Mobbin for app-style screens. Also look at best-in-class sites *outside* the industry.
3. **Measure, don't describe:** for each chosen reference, read its real fonts, sizes, spacing and motion timings
   with `shot.mjs --eval`. "Make it like X" fails; "X's hero uses a 64px heading, an 0.6s ease-out, and 3 cards" works.
4. **What customers complain about:** Google reviews of competitors (Apify `google_maps` actor), and Reddit threads
   about the industry. The top complaint becomes a selling point.

## App or dashboard
- Reddit (r/SaaS, r/webdev, r/nocode, r/smallbusiness, plus the niche's own subreddit): what owners actually use, hate and pay for.
- GitHub: open-source starters and similar projects. Check stars, last commit date and open issues before adopting one.
- Competitor apps (Mobbin, the competitors' own demos and app-store reviews).
- Dashboards: for each screen, find out which decision the owner makes with it. "A number earns its place only if it
  changes what you do next."
- YouTube: recent build videos for the chosen stack, via transcripts.

## Login, database, payments, going live
- **Official docs and the console's current layout first** (Google Cloud, Supabase, Stripe, Vercel, Cloudflare). Screens
  change. Use the kit's `backend-login/consoles/` guides, and re-check any step that looks different.
- Changelogs and status pages for anything that suddenly stopped working.
- GitHub issues and Reddit for exact error messages.
- Don't trust blog posts older than 12 months for console steps.

## Voice or chat agent
- Reddit (r/AI_Agents, r/LocalLLaMA, r/voiceai, r/SaaS) and X posts from people shipping agents: what fails on real calls.
- YouTube transcripts of builds and comparisons.
- Vendor docs **and pricing pages**: compare cost per minute, not per token, and latency measured from recordings.
- Speech leaderboards (for example Artificial Analysis) for voice quality and speed.
- GitHub examples (pipecat, LiveKit Agents, vendor samples).
- Rules of the market you're calling (call-time rules, AI disclosure, do-not-call lists). Flag them to the user; the user decides.

## Video or motion graphics
- YouTube transcripts of the best tutorials for the chosen tool, and X and Reddit posts about what's working with AI video tools now.
- First fix the purpose: who watches it, what they've already seen, and what they should do next. Without that, great
  craft gets aimed at the wrong thing.

## Knowledge base or playbook
- Primary sources over summaries (the regulation's own text, the original study, the full transcript).
- Fix where the system's job ends **before** drawing the topic map.
- Stop at saturation, then put the first version to real use before sourcing more.
