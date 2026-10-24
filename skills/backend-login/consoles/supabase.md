# Database and sign-in with Supabase
_Last checked against the live docs: 2026-10-24 · sources: https://supabase.com/docs/guides/getting-started/api-keys · https://supabase.com/docs/guides/auth/social-sign-in/auth-google · https://supabase.com/docs/guides/auth/redirect-urls · https://supabase.com/docs/guides/auth/passwords · https://supabase.com/docs/guides/database/postgres/row-level-security · https://supabase.com/docs/guides/api/securing-your-api · https://supabase.com/docs/guides/platform/billing-faq · https://supabase.com/docs/guides/platform/free-project-pausing · https://supabase.com/pricing · https://supabase.com/docs/guides/auth/oauth-server/getting-started_

**Takes about:** 15 minutes · **You need:** a Supabase account (sign up at https://supabase.com/dashboard), the final domain, and for Google login the Client ID and secret from `google-oauth.md` (saved in `.env.local`).

## Before you start
- Plain words: a **project** is one database plus its login system. **RLS (Row Level Security)** = a lock on every table so people see only what a rule allows. **Publishable key** = public ID card. **Secret key** = master key.
- **Free plan: 2 active projects.** Paused ones do not count. The count includes every Owner/Admin in your organisation, so a teammate's projects can use your slots. A full set of slots once blocked a build: check first (Step 1).
- Claude lists the tables the site needs and writes the SQL for Step 7 before you start.

## Steps (one screen at a time)
1. **Open** https://supabase.com/dashboard/projects. Count projects marked active. If 2 are active and none can be paused, stop and tell Claude (pausing one is safe and reversible; deleting is not, never delete without a backup).
2. **Open** https://supabase.com/dashboard/new/_ (pick the organisation) → **Project name** `<your-site-name>` → **Database password**: click the generate option, then copy it straight into `.env.local` as `SUPABASE_DB_PASSWORD=` (never into chat) → **Region**: nearest to your visitors → **Create new project**. Leave every other option as shown. If an option mentions the "Data API", leave it ON.
   **You should now see:** a project page after about 2 minutes. Wait for "Setting up project" to finish.
3. **Get the keys.** **Open** https://supabase.com/dashboard/project/_/settings/api-keys (or click **Connect** at the top of the project). You need:
   - **Project URL** (`https://<project-ref>.supabase.co`) and **Publishable key** (starts `sb_publishable_`). Safe in the browser and safe to paste in chat.
   - **Secret key** (starts `sb_secret_`): bypasses all locks. Server only. Never in the browser, never in chat. Put it in `.env.local` as `SUPABASE_SECRET_KEY=`, and only if a server or Edge Function really needs it.
   - A long key starting `eyJ` is the old `anon` / `service_role` style. It still works but is being retired by end of 2026. Use the new ones.
4. **Turn on Google sign-in.** **Open** https://supabase.com/dashboard/project/_/auth/providers?provider=Google → switch **Enable Sign in with Google** on → paste the **Client ID** and **Client Secret** (open `.env.local` in Notepad and copy from there) → copy the **Callback URL** shown on that panel (copy-paste to Claude; it looks like this):
   ```
   https://<project-ref>.supabase.co/auth/v1/callback
   ```
   Add that URL to Google: `google-oauth.md` Step 5, **Authorized redirect URIs**. Click **Save** here. Leave the other switches on this panel as they are.
   **You should now see:** Google shown as Enabled in the providers list.
5. **Tell it your real address.** **Open** https://supabase.com/dashboard/project/_/auth/url-configuration. **Site URL** → replace `http://localhost:3000` with (copy-paste):
   ```
   https://<your-domain.com>
   ```
   **Redirect URLs** → Add URL → the exact page your site sends people back to after login, e.g. `https://<your-domain.com>/auth/callback` (Claude tells you the path). Avoid `**` wildcards in production; use them only for local or preview URLs. **Save**.
   **Why it matters:** the Site URL is where confirmation and password-reset emails send people. Left on localhost, every email link is broken.
6. **Email sign-in.** **Open** https://supabase.com/dashboard/project/_/auth/providers → **Email**: already on by default; "Confirm email" is on by default for hosted projects (users must click a link before they can sign in). Keep it on. Supabase's built-in email sender is for trying things out only: 2 emails per hour, best effort. Before real users, set up your own sender (`email-sending.md`).
7. **Run the migration (one block).** **Open** https://supabase.com/dashboard/project/_/sql/new → click in the box, Ctrl+A, paste this whole block → **Run** (bottom right, or Ctrl+Enter). Claude replaces `notes` with your real table first.
   ```sql
   -- 1. table (each row belongs to one signed-in user)
   create table if not exists public.notes (
     id bigint generated always as identity primary key,
     user_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
     body text not null,
     created_at timestamptz not null default now()
   );
   -- 2. lock it, then open only what signed-in users need
   alter table public.notes enable row level security;
   revoke all on table public.notes from anon, authenticated;
   grant select, insert, update, delete on table public.notes to authenticated;
   -- 3. "users see only their own rows"
   drop policy if exists "notes_select_own" on public.notes;
   drop policy if exists "notes_insert_own" on public.notes;
   drop policy if exists "notes_update_own" on public.notes;
   drop policy if exists "notes_delete_own" on public.notes;
   create policy "notes_select_own" on public.notes for select to authenticated using ((select auth.uid()) = user_id);
   create policy "notes_insert_own" on public.notes for insert to authenticated with check ((select auth.uid()) = user_id);
   create policy "notes_update_own" on public.notes for update to authenticated using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);
   create policy "notes_delete_own" on public.notes for delete to authenticated using ((select auth.uid()) = user_id);
   -- 4. read-back: every table must show rls_on = true and policies >= 1
   select c.relname as table_name, c.relrowsecurity as rls_on,
     (select count(*) from pg_policies p where p.schemaname = 'public' and p.tablename = c.relname) as policies
   from pg_class c join pg_namespace n on n.oid = c.relnamespace
   where n.nspname = 'public' and c.relkind = 'r' order by 1;
   ```
   **Expect:** a results table at the bottom (the editor shows only the last query's result). **You should now see:** one row per table with `rls_on` = true and `policies` of 4 or more. If any shows false or 0, tell Claude the table name.
   Every new table later needs its own lock and policies (same pattern). A table without RLS is open to the world through the API.

8. **Staying alive: pausing and restoring.** Free projects pause after about a week with too little database activity. Supabase emails a warning roughly a week before. To keep one awake, open the project in the dashboard or get a few real visits a day. To restore: https://supabase.com/dashboard/organizations → your organisation → the paused project → **Resume project** → confirm. Data returns as it was; restore works for up to 1 year after pausing. Paid plans never pause.

## How Claude checks it worked
- Google provider on (public, no key): `curl -s -D - -o /dev/null "https://<project-ref>.supabase.co/auth/v1/authorize?provider=google"` → `302` to `accounts.google.com` with the callback `.../auth/v1/callback`. `400 ... provider is not enabled` means Step 4 is not saved (both outcomes seen live on 2026-10-24).
- Locks hold: read `SUPABASE_URL` and the publishable key from `.env.local` (do not print), then `curl` `<url>/rest/v1/notes?select=*` with header `apikey`. Expected: `[]` or a permission error. Any row coming back = RLS is off or a policy is too wide.
- Read-back of Step 7 (the result table) or, if the Supabase connector is on, `list_tables` plus the security advisor.
- Ask the user: "Which projects show as Active, and is this one Healthy?"

## Traps (from real builds and the docs)
- Free slots full → a build was blocked. Check active projects first; pause rather than delete.
- Dashboard toggles: **Authentication → OAuth Server** switches Supabase into an identity provider for OTHER apps; it was turned on by accident once. You do not need it for "Sign in with Google". Do not touch toggles Claude did not ask for; if something got switched, tell Claude.
- A migration once sat unrun for 3 days because it was inside a report. Never accept SQL in a long message: it always comes as the single block in Step 7, followed by the read-back.
- Secret key or database password in chat, in the browser or in git → create a new secret key (Settings → API Keys), swap it everywhere, then delete the old one.
- Site URL left on `http://localhost:3000` → broken email links.
- Callback URL pasted into Google with a typo → `redirect_uri_mismatch`; copy it, do not retype it.
- A table that works for you but not your users usually lacks the `grant` line, not the policy (Postgres error `42501`).
- Docs vs older tutorials: new projects no longer need `anon`/`service_role` (`eyJ...`) keys; ignore guides that ask for them.

## If a screen looks different
Screens change. Search "Supabase <task> docs" and follow the official page; tell Claude what you see and it adapts.
