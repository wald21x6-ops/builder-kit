# Backend preflight

Run it before the first feature, and again before "done". It takes minutes. Skipping it cost days in the data:
production had the wrong AI provider set for four days, a database column the app relied on was never created (so
syncing never worked), and a paid-only feature failed silently.

## Checks
| # | Check | How (adapt to the stack) |
|---|---|---|
| 1 | **Accounts and limits** | Which accounts exist (Supabase, Vercel, Google Cloud, domain)? Free-plan limits, such as Supabase's free plan allowing 2 active projects. One build waited because both slots were full. |
| 2 | **Environment settings per environment** | `vercel env ls` (or the host's equivalent). Every key the code reads exists in **production**, not only on this computer, and points at the right project. Never print the values. |
| 3 | **Database matches the code** | List the tables and columns the code reads and writes, and compare them with the real database (Supabase: Table Editor, or `select table_name, column_name from information_schema.columns where table_schema='public'`). Any missing piece is a migration to run, and it goes on the user's hands list if only they can run it. |
| 4 | **Who can read what** | Supabase: Row Level Security switched on for every table, with a policy per role. Test it: a signed-in stranger must see nothing of another user's data. One build found "a signed-in stranger can read all enquiries" before launch. |
| 5 | **Service health** | Supabase project not paused, the host's status page, API quotas not exhausted. A free Supabase project pauses after a week of inactivity, so put that on LAUNCH.md. |
| 6 | **Paid features** | Is anything the plan relies on paid-only (search grounding, SMS, phone numbers)? Price it and put it in SPEND.md. |
| 7 | **One real round trip** | Make one real request through the deployed app, with real keys: create → read back → shows on the screen. |
| 8 | **Steps only the user can do** | Every console step (OAuth setup, DNS, paying, verifying a domain) goes on the YOUR HANDS list with the exact page and clicks (see `backend-login/consoles/`). Then do a **read-back** after each step: ask them to tell you what they see, or check it yourself through the API. |

## Report
```
Preflight (<date>): ✅ accounts · ✅ env (prod has N/N keys) · ❌ column "meta" missing → added to YOUR HANDS
· ✅ RLS (stranger sees 0 rows) · ✅ health · ✅ round trip
```
Put any ❌ into LAUNCH.md as a blocker.
