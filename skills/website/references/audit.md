# Audit: three independent reviewers

Run all three in parallel on the deployed URL once the build is complete (about 4 minutes each). They find different, real
problems with little overlap. A longer list of review skills mostly finds the same things twice.

**Before acting on any finding, check DECISIONS.md.** A finding that overrides something the user decided (for example
"show prices" after they chose no prices) is dismissed with a one-line note in LOG.md. Log every fix.

## 1. Stranger critic
A fresh subagent gets only the 390 and 1366 full-page screenshots, the goal sentence and who it's for. Ask: "What does this
business sell? What would you click? What looks broken, cheap or AI-made? Score each section out of 10." Fix what holds up.
Full-page shots come out with blank sections unless reveal animations are settled (`--motion reduce`) and the page is
scrolled through first so lazy images load.

## 2. Finish review, claims audit, copy pass
- **Finish review:** compare the build against DESIGN.md, the board and the top 2 references. Where does it look cheaper?
- **Claims audit, line by line:** every number, price, credential and **every promise about how the business behaves**
  ("we reply on WhatsApp", "answered in under a minute", "free first class") must trace to BUSINESS.md or a "from user"
  line in DECISIONS.md. Anything that doesn't is removed or softened. Unbacked speed and channel promises ship easily without this check.
- **Copy pass, on every visible line:**
  - Remove filler: "unlock", "elevate", "seamless", "empower", "transform your", "look no further", strings of three
    adjectives, and headlines that would fit any business. Use the business's own words from VOICE.md instead.
  - Keep one main ask per screen. The hero names the buyer's problem or outcome before the brand. Keep headlines short (about 7 words).
  - Calls to action say what happens next ("Book your free trial class", not "Get started").
  - Output a before → after table of every changed line for the user to review. Change no fact, price or promise.

## 3. Code, accessibility, speed, security
- **Accessibility:** AA contrast, tap targets of at least 44px, a keyboard path through the nav and forms, visible focus,
  alt text, reduced motion honoured, and no text baked into images.
- **Speed and SEO:** images sized and in modern formats, lazy-loaded below the fold, few fonts and preloaded, no layout
  jumps. A title, description, share image, favicon and 404 page. LocalBusiness schema for local businesses. Spec
  demos of a real business get `X-Robots-Tag: noindex` until the business approves.
- **Security checklist:**
  - [ ] No secret keys in front-end code or the repo (search for `sk_`, `secret`, `token`, `.env`)
  - [ ] Real forms have server-side validation, spam protection and a rate limit
  - [ ] Database: row-level security on every table, and anonymous users can do only what the public must
  - [ ] Login: sessions expire, and admin routes are checked on the server, not just hidden
  - [ ] Security headers set (CSP, HSTS, X-Content-Type-Options, Referrer-Policy), checked with `curl -I`
  - [ ] `npm audit` shows no high or critical issues
  - [ ] `.builder/` returns 404 on the live site

**Optional second-model review** for sites that hold real customer data, logins or payments: give the same reviewer prompt
to a different AI vendor's coding tool, read-only. Published evals found that a second model catches more code bugs. On a simple
brochure page it added nothing, so skip it there.
