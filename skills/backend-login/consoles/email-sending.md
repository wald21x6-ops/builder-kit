# Email: send mail from your site (contact forms, sign-in emails)
_Last checked against the live docs: 2026-10-24 · sources: resend.com/pricing · resend.com/docs/add-a-domain · /create-an-api-key · /dashboard/domains/introduction, /manage-domains, /dmarc · /guides/dns/cloudflare, /guides/dns/hostinger · /send-with-supabase-smtp · /knowledge-base/403-error-resend-dev-domain · supabase.com/docs/guides/auth/auth-smtp · support.google.com/a/answer/176600 and /166852 · support.google.com/accounts/answer/185833 · support.hostinger.com 1575756 and 4625828. Not verified: Resend's post-login screens beyond what its docs describe; Supabase's current dashboard menu names (its own docs link straight to the SMTP page)._

**Takes about:** 30 minutes + DNS waiting (usually under an hour, up to 72 hours) · **You need:** the final domain with DNS access (`cloudflare-dns.md` / `hostinger.md`), somewhere to run server code (Vercel functions are fine), and a mailbox you can read for the test.

## Before you start
- **Which emails?** (a) enquiries from a contact form to the owner, (b) sign-in/reset emails from Supabase, (c) both. Different tools fit different jobs, see the table.
- **Pick the "from" address now**, on the real domain, e.g. `hello@<your-domain.com>` or `no-reply@<sending-sub.your-domain.com>`.
- Contact forms must call a **real backend** (a server function that sends the email). Never a `mailto:` link: it opens the visitor's mail app, fails on many phones, and loses the enquiry silently.
- **Do not rule an option out from memory.** An earlier "Gmail SMTP won't work from Supabase" turned out wrong 12 days later. Test with a real message before saying something does not work.

| Situation | Pick |
|---|---|
| Contact form or order emails from a business site, own domain | **(a) Resend** (free tier below) |
| Sign-up / reset / magic-link emails from Supabase | **(c) Supabase custom SMTP**, with Resend as the sender |
| Very low volume, owner already pays for Google Workspace or a Hostinger mailbox, no time for DNS | **(b) mailbox SMTP**, tested first |
| Anything with growth, marketing, or more than a few hundred a day | (a), never (b) |

## Steps (one screen at a time)
**Route (a): Resend**
1. **Open** https://resend.com/signup → create the account (the user types the password). Free plan on 2026-10-24: **3,000 emails/month, 100/day, 3 domains**; Pro $20/month removes the daily cap. Check https://resend.com/pricing before quoting.
2. **Add your domain** → https://resend.com/domains → **Add Domain** → enter a **subdomain** (Resend recommends it, to protect your main name's reputation):
   ```
   updates.<your-domain.com>
   ```
   → choose the **region** nearest your visitors → leave the Return-Path default (`send`) → add.
   **You should now see:** the domain with status `not_started` and a **Records** tab listing the records to create.
3. **Create the DNS records** shown on that tab, copied exactly, at the DNS host. Typical set: two TXT (DKIM at `resend._domainkey...`, SPF at `send...`) and one MX at `send...` with priority 10. Domains created after August 2026 may instead show CNAME records; always follow the tab, not this guide.
   - **Name:** paste only the part before your domain (e.g. `send.updates`), not the whole name. Hostinger: **Domains → DNS → your domain → DNS / Nameservers → DNS records**, TTL 3600, MX priority 10 (use 20 or 30 if 10 is taken). Cloudflare: **DNS → Records → Add record**, any CNAME must be **DNS only** (grey cloud) or verification never completes.
   - Do not touch the website or existing email records; these are on new names.
4. Back in Resend click **Verify DNS Records**. Usually done in about 15 minutes; allow up to 72 hours. Check the records publicly at https://dns.email. After 72 hours use **Restart verification**.
   **You should now see:** status `verified`. (`partially_verified` with two CNAMEs means one is done; sending works.)
5. **Add DMARC** (stops people faking your domain) as a TXT record, Name `_dmarc`, Value:
   ```
   v=DMARC1; p=none; rua=mailto:<owner@your-domain.com>;
   ```
   Start at `p=none`; tighten only after real mail passes. If a `_dmarc` record exists, edit it instead of adding a second.
6. **Create the API key** → https://resend.com/api-keys → **Create API Key** → name it → permission **Sending access** → restrict to the domain → create. **It is shown once.** Claude does NOT ask for it in chat. Claude creates `.env.local` containing `RESEND_API_KEY=` (confirm `.env.local` is in `.gitignore`), opens it in Notepad, and the user pastes the key after the `=`, saves, closes. For the live site the user pastes it in Vercel: project → **Settings → Environment Variables**, name `RESEND_API_KEY`, environment **Production** (see `vercel-domain.md` step 4), then redeploy.
7. **Wire the form to a server function** that sends with `from: 'Name <hello@updates.<your-domain.com>>'` and `to:` the owner. `from` must be on the verified domain. The default `onboarding@resend.dev` sender can only email the account owner's own address; anyone else gets a 403.
8. **Test (see below).**

**Route (c): Supabase auth emails (needs a verified sender, from (a) or another service)**
9. Without custom SMTP, Supabase's built-in mail only reaches your own team's addresses and is limited to about 2 per hour (not for production). Open https://supabase.com/dashboard/project/_/auth/smtp (choose the project) → turn on **custom SMTP**. For Resend:
   | Field | Value |
   |---|---|
   | Sender email / name | `no-reply@updates.<your-domain.com>` / your site name (must be on the verified domain) |
   | Host | `smtp.resend.com` |
   | Port | `465` |
   | Username | `resend` |
   | Password | the Resend API key (user pastes it in the Supabase page; never in chat) |
   **Save.** After saving, Supabase starts at **30 emails per hour**; raise it at https://supabase.com/dashboard/project/_/auth/rate-limits if sign-ins are expected in bulk. Turn on CAPTCHA if the site is public (bots abuse sign-up emails).

**Route (b): SMTP from a mailbox you already have (use only if it fits the table)**
10. Hostinger Email: host `smtp.hostinger.com`, port `465` (SSL) or `587` (STARTTLS) if 465 errors; username = the full mailbox address; password = the mailbox password (user enters it). Limits are per mailbox per day: Business Starter 1,000, Standard/Premium 3,000, the free-trial mailbox only 100.
    Google Workspace/Gmail: host `smtp.gmail.com`, port `465` (SSL) or `587` (TLS); username = full address; password = an **App Password**, which needs 2-Step Verification on and may be blocked by a company admin. Google says app passwords are discouraged. Workspace limit 2,000 messages/day per user; messages usually go out as that account (the "from" shows the mailbox, not another address).
    Either can work from Supabase: **test before ruling out**. Downsides: low daily caps, easily flagged as spam from a website, one password to protect.

## How Claude checks it worked
- DNS (no secrets): `nslookup -type=txt resend._domainkey.updates.<your-domain.com> 1.1.1.1`, `nslookup -type=mx send.updates.<your-domain.com> 1.1.1.1`, `nslookup -type=txt _dmarc.<your-domain.com> 1.1.1.1`. Or ask the user for the status on https://resend.com/domains.
- Key present, not printed: check `.env.local` has a `RESEND_API_KEY=` line with a value (length only), and `vercel env ls production` lists the name.
- **The real test:** the user submits the live form (or triggers a real sign-up with a *different* address than the owner's) on the **live domain**, then confirms in their inbox **and Spam**. Ask: "Did it arrive, from which address, in inbox or spam?" Optionally open the message's "show original" and look for `dmarc=pass`. Resend's dashboard has an Emails log showing delivered/bounced (page path not re-checked).
- Don't test with fake addresses (they bounce and hurt reputation). Resend's safe test address is `delivered@resend.dev`.

## Traps (from real builds and the docs)
- `mailto:` contact form → phones lose enquiries. Use a backend route.
- "Gmail SMTP cannot work with Supabase" claimed, then proved wrong → always send a real test first.
- 403 "can only send testing emails to your own address" → still using `resend.dev`; verify a domain and change `from`.
- Resend domain stuck pending → record Name pasted with the full domain, orange cloud on a CNAME, or old conflicting record. Re-copy exactly.
- Supabase "Email address not authorized" / almost nothing arrives → custom SMTP not saved; built-in mail is team-only.
- Mail lands in spam → missing DMARC/SPF/DKIM, brand-new domain, or the form sends from a free-mail address. Send from your own domain.
- Free tier cap: 100/day. A busy sign-up day can silently stop mail; watch the Resend log.
- API key committed to Git or pasted in chat → delete it at https://resend.com/api-keys and create a new one.

## If a screen looks different
Screens change. Search "resend add domain docs" or "supabase custom smtp" and follow the official page; tell Claude what you see and it adapts.
