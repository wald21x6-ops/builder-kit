# Vercel: put your site live and connect your domain
_Last checked against the live docs: 2026-10-24 · sources: vercel.com/docs/domains/working-with-domains/add-a-domain · vercel.com/docs/domains/set-up-custom-domain · vercel.com/docs/domains/troubleshooting · vercel.com/docs/domains/working-with-ssl · vercel.com/docs/environment-variables (+ /managing-environment-variables) · vercel.com/docs/cli/env · vercel.com/docs/cli/deploy · vercel.com/docs/git · vercel.com/docs/deployment-protection · vercel.com/docs/plans/hobby · vercel.com/docs/limits/fair-use-guidelines · vercel.com/docs/security/reverse-proxy · vercel.com/signup (live page)_

**Takes about:** 20 minutes + up to a few hours waiting for DNS · **You need:** the site's code (on GitHub, or a folder on this computer), your domain name, access to wherever the domain's DNS is edited (Hostinger, Cloudflare, etc.), and a card if the site is for a client.

## Before you start
- **Whose account is it?** For client work use the client's Vercel account (you invited), not yours. A project created under the wrong account/team has to be moved later.
- **Plan check, say it plainly to the user:** Vercel's free **Hobby** plan is for *non-commercial personal use only*. Vercel's rules count a site as commercial if anyone is paid to build, update or host it, if it sells or advertises a product or service, or takes payments. A client site or the user's own business site therefore needs **Pro** (about $20 per team member per month; check vercel.com/pricing before quoting). Pro has a 14-day free trial. Ask which plan the account is on before deploying. Donations alone are not commercial.
- Final domain known, and who controls its DNS (see `hostinger.md`, `cloudflare-dns.md`).
- Never ask for, or accept, a Vercel token or any password in chat. Logins happen in the user's browser; the CLI stores its own login.

## Steps (one screen at a time)
1. **Open** https://vercel.com/signup in your own browser → choose one of **Continue with Google / GitHub / ChatGPT / Apple / Continue with Email**. Pick **GitHub** if the code lives there (it makes importing easier). Already have an account: https://vercel.com/login.
   **Expect:** a question about personal vs team use or plan type (wording may differ; this screen was not checked). For client/commercial work choose a Pro team. · **You should now see:** the Vercel dashboard at https://vercel.com/dashboard.
2. **Claude runs the CLI login** (the user only approves in the browser tab that opens):
   ```
   npm i -g vercel
   vercel login
   vercel whoami
   ```
   **You should now see:** the username/team that matches the account the user means. If it names the wrong account, stop and run `vercel logout`, then log in again.
3. **Get the site up. Route A (GitHub):** open https://vercel.com/new → pick the repository (if none show, use the dropdown to switch GitHub account, and approve Vercel's GitHub access pop-up) → check **Project Name**, **Framework Preset**, **Root Directory** → **Deploy**.
   **Route B (CLI, no GitHub):** in the project folder Claude runs `npx vercel` and answers the questions (scope = the right account, link to a new project). The first deployment of a new project is a production one. Later production deploys: `vercel --prod`.
   **Note:** private repos owned by a GitHub *organization* cannot deploy on a Hobby team; use Pro or a public repo.
   **You should now see:** a `*.vercel.app` address that opens the site.
4. **Environment variables (secrets the app needs)** → dashboard → click the project → **Settings** → **Environment Variables**. Fill **Name** and **Value**, then pick environments:
   - **Production**: the live site (`git push` to the production branch, or `vercel --prod`).
   - **Preview**: test copies from other branches (or plain `vercel`).
   - **Development**: your own computer (`vercel dev` / `vercel env pull`).
   The live site only reads **Production** values. A key saved only under Preview/Development is missing on the real domain. Tick **Production** for anything the live site needs.
   Click **Save**. Production/Preview values are saved as **Secret** (write-only afterwards); that is normal.
   **Claude alternative, secret never in chat:** put the value in a local file the user pastes into, then `vercel env add NAME production < value.txt` and delete `value.txt` after. Check with `vercel env ls production` (shows names only).
5. **Redeploy.** Changed variables only reach *new* deployments. Claude runs `vercel --prod` (or the user uses the project's **Deployments** tab and redeploys the latest one; exact menu label not re-checked).
6. **Add the domain** → project → **Settings** → **Domains** → **Add Domain** → type:
   ```
   <your-domain.com>
   ```
   **Expect:** Vercel offers to add the `www` version too. Say yes (add both). Vercel recommends `www` as the main address with the bare domain redirecting to it. · **You should now see:** the domain listed, probably with **Invalid Configuration** and the records to add.
7. **Add the DNS records Vercel shows** (DNS = the internet's address book) at wherever the domain's DNS lives. Copy the exact values from Vercel's screen; they can be specific to the project, and Vercel's docs do not publish a fixed list:
   | Type | Name | Value |
   |---|---|---|
   | A | `@` (the bare domain) | the IPv4 address Vercel shows |
   | CNAME | `www` | the target Vercel shows (looks like `d1d4fc829fe7bc7c.vercel-dns-017.com.`) |
   - Name is only `www`, never `www.<your-domain.com>`. Keep the trailing dot in the CNAME value if shown.
   - Delete old conflicting A, AAAA or CNAME records for the same names. Vercel does not support IPv6 (AAAA).
   - If the domain is on Cloudflare, set these two records to **DNS only** (grey cloud). See `cloudflare-dns.md`. Hostinger: see `hostinger.md`.
   - Moving nameservers to Vercel is possible but breaks email unless every record (especially MX) is copied across first; prefer adding the two records.
   **Expect:** if the domain is already used in another Vercel account, Vercel asks for a TXT record at `_vercel`. Add it; it does not move the domain.
8. **Choose which address wins** → **Settings** → **Domains** → **Edit** next to the one to redirect → **Redirect to** dropdown → pick the main one.
9. **Wait and watch the status** on the same Domains page. Normal record changes take minutes to hours; nameserver changes up to 24-48 hours. **You should now see:** a **Valid Configuration** state. HTTPS (free Let's Encrypt certificate) appears by itself a few minutes after the records are found.
10. **Protection check** → **Settings** → **Deployment Protection**. **Standard Protection** locks preview and `*.vercel.app` URLs behind Vercel login but leaves your production domain public. Never judge "is the site up" from a preview link. Open `https://<your-domain.com>` in a private window.

## How Claude checks it worked
- `vercel whoami` and, in the project folder, `vercel project ls` (right account/team? use `--scope <team>` if not).
- `vercel domains verify <your-domain.com> --project <project-name>` (non-zero exit = records wrong or missing; it prints what to add). `vercel certs ls` lists the certificate.
- `nslookup <your-domain.com> 1.1.1.1` and `nslookup -type=cname www.<your-domain.com> 1.1.1.1`; or `dig a <your-domain.com> +short`.
- `curl -I https://<your-domain.com>` expects `HTTP/2 200` (or a 301 to the main address) and `server: Vercel`. `curl -I http://<your-domain.com>` should redirect to https.
- Environment variables: `vercel env ls production` lists names only. Never run commands that print values. To test the app reads them, open the live page's feature and check it works.

## Traps (from real builds and the docs)
- Hobby plan on a client or business site → breaks Vercel's rules; move to Pro first.
- Preview URL returns **401** or asks for a Vercel login → that is Deployment Protection, not a bug. Test the production domain.
- Key added under Preview/Development only → live site cannot see it. Add under Production and redeploy.
- Variables edited but nothing changed → redeploy; old deployments keep old values.
- Project landed in the wrong account/team → `vercel whoami`, then `vercel link --scope <right-team>` or recreate under the right team. Check before adding the domain.
- A Vercel token pasted into chat → never. If it happens, tell the user to delete that token in their Vercel account settings (Tokens page; exact path not re-checked) and start again with `vercel login`.
- **Invalid Configuration** → conflicting old A/CNAME record, wrong Name (full domain typed), CNAME value copied without the trailing dot, or Cloudflare orange cloud on.
- `ERR_TOO_MANY_REDIRECTS` behind Cloudflare proxy → Cloudflare SSL mode must be **Full (strict)**, not Flexible (Vercel also advises against proxying at all).
- Certificate will not issue → a CAA record that blocks Let's Encrypt; add `0 issue "letsencrypt.org"`.

## If a screen looks different
Screens change. Search "vercel add custom domain docs" and follow the official page; tell Claude what you see and it adapts. Vercel's dashboard also says exactly which records it wants on the Domains page, trust that over this guide.
