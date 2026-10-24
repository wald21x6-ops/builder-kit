# Google sign-in for your site or app
_Last checked against the live docs: 2026-10-24 · sources: https://support.google.com/cloud/answer/15544987 · https://support.google.com/cloud/answer/15549049 (Branding) · https://support.google.com/cloud/answer/15549945 (Audience) · https://support.google.com/cloud/answer/15549257 (Clients) · https://support.google.com/cloud/answer/15549135 (Data Access) · https://developers.google.com/identity/protocols/oauth2/production-readiness/brand-verification · https://support.google.com/webmasters/answer/9008080 (Search Console) · https://supabase.com/docs/guides/auth/social-sign-in/auth-google_

**Takes about:** 20 minutes when the site is already on its final domain (plus waiting for Google, see Step 7) · **You need:** the Google account that will own this, the FINAL domain live (not a `*.pages.dev` / `*.vercel.app` preview), a homepage and a privacy-policy page already online on that domain.

## Before you start
- **Do this on the final domain.** Google checks the homepage, privacy page and domain ownership. On a temporary `*.pages.dev` address the brand/domain check could not pass and the work was redone. If the domain is not connected yet, stop and finish that first (see `cloudflare-dns.md` / `vercel-domain.md`).
- Name the pieces once: **OAuth client** = the "ID badge" Google gives your site. **Client ID** = public, safe in your site code. **Client secret** = a password; it never goes in chat.
- Google's new console is called **Google Auth Platform**. It has pages: Overview, **Branding**, **Audience**, **Clients**, **Data Access**, **Verification Center**. Old "OAuth consent screen" steps now live there.
- Docs vs real build: for only `openid`, `email`, `profile`, Google's docs say the app works in **Testing** for any Google user (no test-user list, no warning, no 7-day expiry). The real build still needed homepage + privacy URL + authorised domain before **In production**, so do those anyway and publish at the end.
- Claude has these two values ready: `<your-domain.com>` and (if using Supabase) the callback URL `https://<project-ref>.supabase.co/auth/v1/callback` (Supabase guide, Step 5, shows where to copy it).

## Steps (one screen at a time)
1. **Open** https://console.cloud.google.com/projectcreate → check the account picture (top right) is the right account → **Project name** type (copy-paste):
   ```
   <your-site-name> sign-in
   ```
   Leave Location as it is → **Create**. **Expect:** a bell shows "Creating project". **You should now see:** the project name in the top bar (click it and select the project if not).
2. **Open** https://console.cloud.google.com/auth/overview → **Get started**. A short wizard asks, one page each: **App Information** (App name = your site's name; User support email = pick yours from the list), **Audience** → choose **External**, **Contact Information** (an email you read), then agree to the policy checkbox → **Create**.
   **Expect:** a page "Metrics" with menus Branding, Audience, Clients, Data Access, Verification Center on the left.
3. **Open** https://console.cloud.google.com/auth/branding. Scroll to **Authorized domains** → **Add domain** → type (copy-paste, no https, no www):
   ```
   <your-domain.com>
   ```
   Then **App domain** fields: Application home page `https://<your-domain.com>/` · Application privacy policy link `https://<your-domain.com>/privacy` (use the real path) · Terms of service (optional). Add the same domain **before** the links, or Google rejects them. **Do not upload a logo yet** (a logo triggers brand review, see Step 8). **Save**.
   **You should now see:** "Saved". The homepage must describe the app (not just a login box) and link to the privacy policy.
4. **Open** https://console.cloud.google.com/auth/scopes → **Add or remove scopes**. Tick exactly these three, then **Update** → **Save**:
   ```
   openid
   .../auth/userinfo.email
   .../auth/userinfo.profile
   ```
   `openid` may need to be typed under "Manually add scopes". **Expect:** all three listed under "Non-sensitive scopes". Adding any other scope (Gmail, Drive...) triggers a long review: don't.
5. **Open** https://console.cloud.google.com/auth/clients → **Create client** → Application type **Web application** → Name `<your-site-name> web`. Leave **Use this client for an AI-powered agent** UNTICKED.
   - **Authorized JavaScript origins** → Add URI (copy-paste, one per line, no trailing slash, no path):
     ```
     https://<your-domain.com>
     ```
     (Only while building locally, also add `http://localhost:3000`, and remove it before launch.)
   - **Authorized redirect URIs** → Add URI. With Supabase Auth use the Supabase callback; without Supabase, use the sign-in return path your server uses:
     ```
     https://<project-ref>.supabase.co/auth/v1/callback
     ```
   **Create.** **Expect:** a box with **Client ID** and **Client secret**. **The secret is shown only now** (Google stores it hashed; later you see only its last 4 characters). Do not close the box yet.
6. **Keep the secret out of chat.** Claude creates `.env.local` (already git-ignored) and opens it in Notepad with two lines to fill: `GOOGLE_CLIENT_ID=` and `GOOGLE_CLIENT_SECRET=`. You paste both values from the Google box, press Ctrl+S, close Notepad, then tell Claude "saved". Lost it? Open the client → **Add Secret**, copy the new one, then disable the old.
   **Expect:** changes can take 5 minutes to a few hours to take effect.
7. **Prove the domain is yours (Search Console).** **Open** https://search.google.com/search-console → property picker → **Add property** → **Domain** → paste `<your-domain.com>` → **Continue**. It shows a **TXT record**; add it at your DNS host (Claude gives the exact record screen, see `cloudflare-dns.md`) → back in Search Console click **Verify**. Use the SAME Google account that owns the Cloud project.
   **You should now see:** "Ownership verified". DNS can take minutes to hours.
8. **Publish.** **Open** https://console.cloud.google.com/auth/audience → **Publishing status: Testing** → **Publish app** → **Confirm**. **You should now see:** **In production**. Do this last, once Steps 3 and 7 are done.
   **Optional logo (brand check):** back on Branding, upload a square PNG/JPG, at most 1 MB, ideally 120x120 → **Verify Branding**. Google says the automated check takes minutes; its brand-verification doc also says 2-3 business days. When it shows **Ready to publish** click **Publish branding** within 7 days or it expires. Without it, users see your domain instead of your name/logo.

## How Claude checks it worked
- Read-only, public: open `https://accounts.google.com/o/oauth2/v2/auth?client_id=<client-id>&redirect_uri=<callback>&response_type=code&scope=openid%20email%20profile` with `curl -sL -o /dev/null -w "%{url_effective}"`. A URL containing `/signin/oauth/error` means a problem; base64-decode the `authError` value to read it (`invalid_client` = wrong or unsaved ID, `redirect_uri_mismatch` = Step 5 URI differs by one character).
- With Supabase: `curl -s -D - -o /dev/null "https://<project-ref>.supabase.co/auth/v1/authorize?provider=google"` should show `302` to `accounts.google.com` (verified 2026-10-24 on two live projects).
- Final proof: ask the user to click "Sign in with Google" on the live site and say what they see. Never print the secret.

## Traps (from real builds and the docs)
- Set up on `*.pages.dev` / preview address → brand/domain panel cannot pass → redo on the FINAL domain.
- Homepage, privacy policy and authorised domain are required for external production apps; add the domain first, links second.
- Homepage that is only a login page, or a privacy page on a different domain from the homepage → fails review.
- Adding or changing a logo, app name or any branding URL saves a **Draft** and re-triggers brand review.
- Google's doc says authorised domains should also cover redirect/origin domains. The Supabase callback is on `supabase.co`, which you cannot verify. If the console complains, tell Claude (fix: a Supabase custom domain such as `auth.<your-domain.com>`, a paid add-on). Not confirmed either way in the docs.
- Secret only visible at creation; pasted into chat = rotate it (Clients → client → Add Secret, then disable the old one).
- Client unused for 6 months is auto-deleted (restorable 30 days, Deleted credentials page).
- `origin_mismatch` = JavaScript origin missing; `redirect_uri_mismatch` = redirect URI missing or different. Both appear within minutes of a wrong entry and linger up to hours after the fix.

## If a screen looks different
Screens change. Search "Google Auth Platform OAuth client docs" and follow the official page; tell Claude what you see and it adapts.
