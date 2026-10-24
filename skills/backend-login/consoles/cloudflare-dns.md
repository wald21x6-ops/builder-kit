# Cloudflare: manage your domain's DNS
_Last checked against the live docs: 2026-10-24 · sources: developers.cloudflare.com/fundamentals/manage-domains/add-site/ · /dns/zone-setups/full-setup/setup/ · /dns/manage-dns-records/how-to/create-dns-records/ · /dns/proxy-status/ · /dns/zone-setups/reference/domain-status/ · /dns/manage-dns-records/how-to/email-records/ · /pages/configuration/custom-domains/ · vercel.com/docs/domains/troubleshooting · vercel.com/docs/security/reverse-proxy · resend.com/docs/add-a-domain_

**Takes about:** 15 minutes of clicking + up to 24 hours waiting for the nameserver switch · **You need:** a Cloudflare account (free is enough), your domain, login to wherever the domain was bought (the "registrar"), and a list of what the domain does today (website, email).

## Before you start
- DNS is the internet's address book: records say "this name goes to this server" and "email for this name goes there". **Moving to Cloudflare means Cloudflare's copy becomes the only copy.** Anything missing there stops working, email first.
- Ask the user: does this domain have email (Google Workspace, Hostinger Email, Outlook)? If yes, every email record must be copied across before the switch.
- Never ask for the registrar or Cloudflare password in chat. The user logs in themselves.
- Already on Cloudflare (domain bought there or already added)? Skip to step 4.

## Steps (one screen at a time)
1. **Open** https://dash.cloudflare.com in your own browser → log in or create a free account (**Sign up**). Verify the email Cloudflare sends.
   **You should now see:** the Cloudflare dashboard.
2. **Back up the current records first.** At the old DNS provider, screenshot or export the full record list. At Hostinger: **Domains → DNS → your domain → DNS / Nameservers → Export** (downloads a BIND `.txt`). Send Claude the screenshot or file contents (records are not secret).
3. **Add the domain.** Dashboard → **Domains** → **Onboard a domain** → type the bare domain:
   ```
   <your-domain.com>
   ```
   → choose how to add DNS records (the docs describe an automatic scan of existing records; the exact option label was not checked, prefer the scan) → **Continue** → select the **Free** plan.
   **Expect:** if you stop before choosing a plan, it shows **Finish setup** and does nothing; a free zone left unfinished is deleted after 28 days. · **You should now see:** a list of records Cloudflare found.
4. **Review the records page** (dashboard → your domain → **DNS** → **Records**). The scan is not guaranteed to find everything. Compare line by line with the backup and add what is missing: the website records (A/AAAA/CNAME for `@` and `www`), **MX** records (email delivery), and **TXT** records (SPF, DKIM, DMARC, verification codes).
5. **Add a record** → **Add record** → pick **Type** → fill the fields → **Save**.
   | Record | Type | Name | Content | Proxy |
   |---|---|---|---|---|
   | Site on Vercel, bare domain | A | `@` | the IP Vercel shows | **DNS only** |
   | Site on Vercel, www | CNAME | `www` | the target Vercel shows | **DNS only** |
   | Site on Cloudflare Pages | see step 8 | | | |
   Name is the short name only (`www`), not the whole domain. MX and TXT have no proxy setting.
6. **Proxy: orange cloud or grey?** Orange = **Proxied** (traffic goes through Cloudflare: caching, protection, but your host sees Cloudflare, not visitors). Grey = **DNS only** (Cloudflare only answers "where is it").
   - **Vercel sites: grey (DNS only).** Vercel's docs advise not putting a proxy in front, and a proxy can break its HTTPS certificate checks and cause redirect loops. If you must proxy, set Cloudflare SSL/TLS mode to **Full (strict)**, never Flexible.
   - **Always grey:** records for email (`mail` A records), domain-verification CNAMEs, and email-sending CNAMEs such as DKIM (Resend and others) or verification fails.
   - Orange is fine for Cloudflare Pages sites, or other hosts that allow it.
7. **Point the registrar at Cloudflare.** Dashboard → your domain → **Overview** shows two assigned **nameservers** (two names ending in `.ns.cloudflare.com`). Then at the registrar:
   1. If DNSSEC is on, **turn it off first** (leaving it on can take the domain offline).
   2. Delete all old nameservers. 3. Add exactly the two Cloudflare names, copied exactly. 4. Save.
   Hostinger registrar: `hostinger.md` step 7. Then in Cloudflare click the re-check option on **Overview** if offered.
   **Expect:** Hostinger warns the site and email may be briefly unavailable. Fine. · **You should now see:** Cloudflare status **Pending Nameserver Update**, later **Active**.
8. **Using Cloudflare Pages instead of Vercel?** Dashboard → **Workers & Pages** → your project → **Custom domains** → **Set up a domain** → type the domain → **Continue**. A bare domain needs the zone on this Cloudflare account (step 3) and Cloudflare creates the CNAME itself. A `www`/subdomain at another DNS host needs `CNAME www → <your-site>.pages.dev` *after* adding it in Pages; adding the CNAME alone gives error 522.
9. **Wait for Active.** Cloudflare checks after 60 seconds, then less often; allow up to 24 hours. It emails you when the domain is **Active**. **You should now see:** **Active** on the Domains page.
10. **Email last check.** Send a test email to the domain's address from a Gmail account and one from it; both must arrive (check spam). If the site works but email does not, the MX or SPF record is missing: re-add from the backup. Rules: MX/TXT are never proxied; a domain should have only one SPF TXT record (merge providers into it); adding Resend records is in `email-sending.md`.

## How Claude checks it worked
- Nameservers (Windows): `nslookup -type=ns <your-domain.com> 1.1.1.1` and again with `8.8.8.8`. Expect the two Cloudflare names. (Mac/Linux: `dig ns <your-domain.com> @1.1.1.1`.)
- Records: `nslookup <your-domain.com> 1.1.1.1`, `nslookup -type=mx <your-domain.com> 1.1.1.1`, `nslookup -type=txt <your-domain.com> 1.1.1.1`. Compare with the backup.
- Site: `curl -I https://<your-domain.com>`.
- Online checkers if the user prefers: whatsmydns.net (shows several countries at once; results can lag).
- **How long:** a changed normal record is live within its TTL (proxied records: 300 seconds; "Auto" otherwise); different places update at different times. A nameserver change: up to 24 hours (Vercel quotes 24-48). During that time different visitors can see old and new.

## Traps (from real builds and the docs)
- Switched nameservers before copying records → site/email down. Fix: add the missing records from the backup in Cloudflare.
- Orange cloud on a Vercel record → certificate or redirect-loop problems. Set to DNS only.
- Orange cloud on a DKIM/verification CNAME → provider never verifies. Set to DNS only.
- DNSSEC left on at the registrar during the switch → domain unreachable. Turn off before, re-enable via Cloudflare after Active.
- Two nameserver sets mixed (old plus Cloudflare) → activation fails. Only the two Cloudflare names may remain.
- Name typed as the full domain → record becomes `www.<your-domain.com>.<your-domain.com>`. Use the short name.
- A subdomain site pointed at a different Cloudflare account's CNAME → error 1014.
- Free zone stuck on **Finish setup** or **Pending** more than 28 days → Cloudflare deletes it; re-add.
- Cloudflare does not proxy email traffic (port 25); keep mail records grey.

## If a screen looks different
Screens change. Search "cloudflare onboard a domain docs" and follow the official page; tell Claude what you see and it adapts. The button was **Onboard a domain** on 2026-10-24; older write-ups call it "Add a site".
