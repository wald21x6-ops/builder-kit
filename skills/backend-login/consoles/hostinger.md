# Hostinger: domain, DNS and hosting check
_Last checked against the live docs: 2026-10-24 · sources: support.hostinger.com/en/articles/6501982 (Websites section) · /1583276 (plan details) · /4469042 (billing) · /6940479 (Domains section) · /1583249 (manage DNS records) · /1696789 (change nameservers) · /4737652 (point domain to external services) · /4468886 (A records) · /4738777 (CNAME records) · /1714427 (FTP details) · /1583443 (domain verification). Hostinger now calls its control panel the "Hostinger dashboard" (older pages say hPanel); both names point to the same place._

**Takes about:** 10 minutes to check, 10 more to change DNS · **You need:** the Hostinger login (the user types it, never Claude) and to know what the domain should point to (Vercel, Cloudflare, or Hostinger hosting).

## Before you start
- **Find out first whether there is a hosting plan.** Hostinger sells domains, hosting, email and a site builder as separate products. A real build assumed a client had hosting; the account had **0 hosting plans** (domain only). Do not tell the user "upload to Hostinger" or plan around FTP until step 2 proves a plan exists.
- Ask: whose account is it (client or user)? Is the login on the owner's email? Do not buy or upgrade anything without asking.

## Steps (one screen at a time)
1. **Open** https://hpanel.hostinger.com in your own browser and log in (the home page hostinger.com also has a login link). If it asks for a verification code or password, the user types it.
   **You should now see:** the Hostinger dashboard with a left sidebar (Websites, Domains, Emails, and others).
2. **Do they have hosting?** Click **Websites** in the left sidebar (https://hpanel.hostinger.com/websites). Every website added to a hosting plan is listed here with the plan's name and expiry date.
   - **Empty list, or only a "Create website" / "Import website" prompt** → no hosting plan in use. Say so plainly: the domain is the only thing to work with. Continue to step 4.
   - **A site is listed** → click **Dashboard** next to it → left sidebar **Hosting plan** → **Plan Details**. Ask the user to read back: plan name, domain, expiry date.
   - A site made with **Hostinger AI Builder** has no Plan Details and no FTP (different system).
3. **Cross-check what was paid for.** Click the profile icon (top right) → **Billing** → **Subscriptions** (https://hpanel.hostinger.com/billing/subscriptions). Ask the user to read back each row: service name, associated domain, status (active / expired / canceled), billing date. Look for a hosting row (e.g. "Web Hosting", "Cloud") versus domain-only or email-only rows.
   **Expect:** an **expired** or **canceled** hosting row means the site may already be offline. Do not click Renew, Cancel or Resume; hand the decision to the user.
4. **Find the domain.** Sidebar **Domains** (https://hpanel.hostinger.com/domains) → **My domains** list shows name, status, expiry and auto-renewal → **Manage** next to the domain.
   **Expect:** status **Pending verification** or a suspended banner. Hostinger must verify the owner's email within 15 days of purchase (7 days for .in domains or India-based owners) or the domain stops working. Click **Resend email**, open the message from an address ending `@hostingerdomains.com` (check spam), click the link, then **Verify**; allow 15 minutes, then **Check again**.
   **You should now see:** **Domain Overview** with expiry date, auto-renewal toggle and the current **Nameservers**. Ask the user to read the nameservers back. Hostinger's own ones mean DNS is edited here; anything else (for example Cloudflare's) means edit DNS there instead.
5. **Open the DNS records.** Sidebar **Domains → DNS** → pick the domain (or **Manage → DNS / Nameservers**) → tab **DNS records**. Before any change click **Export** (top right) to download a backup of every record.
   Tabs also include **Child nameservers**, **DNSSEC** and **DNS history** (**Restore** rolls back an old copy).
   **Expect:** if nameservers point elsewhere you can still save records here, but they only take effect if you point back to Hostinger.
6. **Point the domain at Vercel with records** (keeps Hostinger as the DNS host; best if there is email on this domain). Get the exact values from Vercel first (`vercel-domain.md` step 7). Then here:
   1. Delete existing **A** and **AAAA** records for `@`, and any `www` **CNAME**, that do not belong (use the trash icon, then **Delete** to confirm).
   2. If **Hostinger CDN** is on for this domain, switch it off first; it can interfere with these records.
   3. Add record: **Type** `A` · **Name** `@` · **Points to** the IPv4 address Vercel shows · **TTL** leave the default 14400 · click **Add Record**.
   4. Add record: **Type** `CNAME` · **Name** `www` · **Target** the value Vercel shows · **Add Record**.
   Name is `@` for the bare domain and `www` for www, never the full domain. Leave MX/TXT (email) records alone. Allow up to 24 hours (usually much less).
7. **Or point the whole domain at Cloudflare with nameservers** (use when `cloudflare-dns.md` says so). First finish `cloudflare-dns.md` steps 2-6 so Cloudflare already holds every record. Then: if the **DNSSEC** tab shows it enabled, turn it off. Domain **DNS / Nameservers** tab → **Change Nameservers** → choose **Change nameservers** (not "Use Hostinger nameservers") → type the two Cloudflare names exactly → **Save**.
   **Expect:** a warning that DNS management moves to the new provider; Hostinger says the website and domain management may be temporarily unavailable while it spreads. From now on edit records at Cloudflare; edits made here are ignored. **You should now see:** the new nameservers on Domain Overview within minutes; the switch finishes within about 24 hours.
8. **Only if hosting exists and they really host here:** Websites → **Dashboard** → left sidebar **Files**:
   - **File Manager**: browser-based, upload into the `public_html` folder.
   - **FTP Accounts**: shows **FTP IP (hostname)**, **FTP username**, port **21**, upload folder `public_html`. The password is never shown; the user clicks **Change FTP Password**, sets one, and enters it into their upload tool themselves. Never paste it in chat. Agency plans use SFTP only; AI Builder sites have no FTP.
   - Hosting can also **Import website → Deploy from GitHub** (Websites page).
   If hosting exists but the site is going to Vercel, nothing here is needed; just do step 6.
9. **Email safety check.** Sidebar **Emails** shows any mailboxes on the domain. If there are mailboxes, keep every MX and SPF/TXT record when changing anything. If the nameservers leave Hostinger, copy the email records to the new DNS host first.

## How Claude checks it worked
- Ask the user the read-back questions in steps 2-4 (plan name, domain status, nameservers). There is no safe way for Claude to see this panel itself.
- Nameservers: `nslookup -type=ns <your-domain.com> 1.1.1.1`.
- Records: `nslookup <your-domain.com> 1.1.1.1`, `nslookup -type=cname www.<your-domain.com> 1.1.1.1`, `nslookup -type=mx <your-domain.com> 1.1.1.1`.
- Live site: `curl -I https://<your-domain.com>`.
- Timing: Hostinger quotes up to 24 hours for any DNS change; usually a few hours.

## Traps (from real builds and the docs)
- Assumed hosting existed; the account had zero hosting plans → always run steps 2-3 before planning an upload.
- A bought domain does not come with hosting (unless the plan bundled a free domain) → domain-only is common.
- Domain stops working after a few days → ICANN email verification not done (step 4).
- Edited records at Hostinger but nothing changes → the nameservers point elsewhere (step 4); edit where they point.
- Import with **Replace** deletes all current records, including email ones → use **Append** or avoid import.
- Changing nameservers without copying MX/TXT → email dies. Export first (step 5).
- Hostinger does not allow custom NS records for subdomains; use A, CNAME or TXT.
- Root-domain CNAME may not be accepted; use an A record for `@`.

## If a screen looks different
Screens change. Search "hostinger manage dns records" and follow the official page; tell Claude what you see and it adapts (Hostinger renamed hPanel to "Hostinger dashboard" recently).
