---
name: backend-login
description: >-
  Playbook for sign-in and the backend: Google login or email login, Supabase databases and permissions, payments (Stripe, PayPal), sending email, connecting a custom domain, DNS, deploying to Vercel, Cloudflare or Hostinger, and Google Apps Script. Includes step-by-step console guides with exact clicks, the pop-ups to expect, and checks after each step. Use it whenever the user needs people to log in, data saved, payments taken, emails sent, a site put live on their domain, or says "set up the backend", "add Google login", "connect my domain", "why can't I log in", "deploy this".
---

# Login, backend and going live

These steps cost the most time in the source data, because most of them happen in websites only the user can click:
- a CRM admin sign-up took **9 hours**, because the user was pointed at a screen he couldn't see
- a Google sign-in quoted as "about 5 minutes" took **1 hour 50**, because the guide skipped what Google requires
- a database column sat un-added for **3 days**, buried inside reports

The fix is planning the user's steps up front and walking them through each one with exact clicks.

`<kit>` = the Builder Kit folder named in the session-start notice (usually `~/.claude/skills/builder-kit`). Console guides live in `consoles/`.

## Before any setup
1. **Final domain first.** Login, payments and email all tie to a domain. Ask: "Will this live on your own domain? Is it
   connected yet?" If not, build everything else and batch the console steps for when the domain is ready. Setting up Google
   sign-in on a temporary address caused 2 of 4 corrections in one build, and the brand check couldn't pass until the move.
2. **Who owns the accounts?** The user's Google Cloud, Supabase and domain. For client work, the client's, with the user invited.
   Collect this on day one: one site assumed the client had hosting, and the account had zero hosting plans.
3. **Run the backend preflight** (`app/references/backend-preflight.md`) if a database is involved.
4. **Write the YOUR HANDS list** on the Task Card: every console step with its guide, its URL, roughly how long it takes, and
   which stage it blocks.

## Walking the user through a console
- **Re-check the console against its live docs before giving steps** (`research.mjs get <docs-url>`, or web search for the
  current layout). Screens change, and guides written from memory were where time got lost.
- **Give one screen at a time:** the page URL to open in *their own* browser, what to click, what to type (as a copy-paste
  block), the pop-ups to expect and what to do with them, and what they should see when it worked.
- **Never point them at a hidden or embedded browser** they can't see. Give a normal link.
- **Secrets never go in chat.** For a client secret or API key, create a local file (for example `.env.local`, already in
  `.gitignore`), open it for them in Notepad or TextEdit, and let them paste and save. Check it worked without printing the value.
- **Read back after each step:** ask "what do you see now?", or verify it yourself through the API or CLI. Then move on.
- If a step is something you can do through a CLI or API with their logged-in tools (Vercel CLI, Supabase CLI, `gh`), do it
  yourself and tell them what you did.

## Guides (in `consoles/`)
| Task | Guide |
|---|---|
| Google sign-in (OAuth client, consent screen, branding, publishing) | `google-oauth.md` |
| Database, sign-in providers, permissions | `supabase.md` |
| Deploy and connect a domain on Vercel | `vercel-domain.md` |
| DNS at Cloudflare (records, proxy, email records) | `cloudflare-dns.md` |
| Hostinger (domain, DNS, hosting plan check) | `hostinger.md` |
| Google Sheets as a lead inbox via Apps Script | `apps-script.md` |
| Payments (Stripe or PayPal: test mode first, then live) | `payments.md` |
| Sending email (Resend, SMTP, domain records) | `email-sending.md` |
| AI phone agent: ElevenLabs agents + a Telnyx or Twilio number | `elevenlabs-telnyx.md` |
| WhatsApp Business for an agent (WhatsApp Cloud API) | `meta-whatsapp.md` |

## Prove it
For every kind of user (new, returning, already signed in as owner, wrong account), sign in on the **live** domain. Check
that the data saves and that permissions hold (a stranger sees nothing). Test payments in test mode end to end before going live. If
Claude can't do a real sign-in itself, give the user a three-line test script and ask for the result before saying done.
