# Google Sheet as a lead inbox (Apps Script web app)
_Last checked against the live docs: 2026-10-24 · sources: https://developers.google.com/apps-script/guides/web · https://developers.google.com/apps-script/concepts/deployments · https://developers.google.com/apps-script/guides/services/authorization · https://developers.google.com/apps-script/guides/sheets · https://support.google.com/cloud/answer/7454865_

**Takes about:** 10 minutes · **You need:** a Google account, the live site's contact form (Claude tells you the field names it uses), and a clipboard that actually holds the code (see Step 3).

## Before you start
- Use the Google account that should OWN the leads. The script runs as that account forever; if the account is deleted, the form stops.
- Claude gives you the code as ONE block. Do not edit it by hand. If the form has different fields, Claude changes the two lines at the top first.
- Plain-words glossary: an **Apps Script** is a small program that lives inside your Sheet. A **web app** is a link that program answers when your form sends it something.

- **The code.** Claude gives the user this as ONE copy block (it edits only `FIELDS` to match the real form):
```js
const SHEET_NAME = 'Leads';
const FIELDS = ['name', 'email', 'phone', 'message', 'page'];   // must match the form's input names

function doPost(e) {
  const lock = LockService.getScriptLock();
  try {
    lock.waitLock(10000);
    let d = (e && e.parameter) || {};
    if (e && e.postData && e.postData.type === 'application/json') {
      try { d = JSON.parse(e.postData.contents); } catch (err) {}
    }
    if (d.website) return reply_({ ok: true });   // hidden "website" field: only bots fill it
    getSheet_().appendRow([new Date()].concat(FIELDS.map(function (f) { return clean_(d[f]); })));
    return reply_({ ok: true });
  } catch (err) {
    return reply_({ ok: false, error: String(err) });
  } finally {
    lock.releaseLock();
  }
}
function doGet() { return reply_({ ok: true }); }
function authorizeOnce() { getSheet_(); Logger.log('Authorised'); }   // run once by hand (Step 4)

function getSheet_() {
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  let sh = ss.getSheetByName(SHEET_NAME);
  if (!sh) { sh = ss.insertSheet(SHEET_NAME); sh.appendRow(['time'].concat(FIELDS)); }
  return sh;
}
function clean_(v) {   // stops a visitor typing =formulas into your sheet
  v = (v === undefined || v === null) ? '' : String(v).slice(0, 2000);
  return /^[=+\-@]/.test(v) ? "'" + v : v;
}
function reply_(o) {
  return ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON);
}
```

## Steps (one screen at a time)
1. **Open** https://sheets.new in your own browser (signed in to the right Google account). **Click** the title "Untitled spreadsheet" and **type**:
   ```
   Website leads
   ```
   **You should now see:** an empty sheet called "Website leads". Leave the rows empty; the code creates the header row.
2. **Click** the menu **Extensions** → **Apps Script**. **Expect:** a new browser tab (script.google.com) with a file called `Code.gs` containing a tiny `myFunction`. **Click** "Untitled project" (top left), type `Website leads inbox`, press Enter.
3. **Click inside the code box**, press **Ctrl+A** (select all), press **Delete**. Now **paste** (Ctrl+V) the block Claude gave you (it is the one starting `const SHEET_NAME`). **Press Ctrl+S** to save.
   **Expect:** the box now shows Claude's code, not `myFunction`. If you see nothing after pasting, your clipboard was empty: go back to Claude, click its copy button again, paste again. Never save an empty file.
4. **Authorise once.** In the toolbar, **click** the function dropdown (next to Run) → pick `authorizeOnce` → **click Run**.
   **Expect:** a box "Authorization required" → **Review permissions** → pick your account → a screen "Google hasn't verified this app". This is normal: it is YOUR own script, and Google only verifies public apps. **Click Advanced** (small grey link) → **Go to Website leads inbox (unsafe)** → **Allow** (it asks to see and edit your spreadsheets: that is how it adds rows).
   **You should now see:** "Execution log" at the bottom ending in `Authorised`. Skipping this step is the reason the first form submission silently fails.
5. **Click Deploy** (top right, blue) → **New deployment**. **Click the gear icon** next to "Select type" → **Web app**. Fill in:
   - Description: `v1`
   - Execute as: **Me (your email)**
   - Who has access: **Anyone** (not "Anyone with Google account": website visitors are not signed in)
   **Click Deploy.** **Expect:** possibly one more "Authorize access" box: click through it as in Step 4.
   **You should now see:** "Deployment successfully updated/created" with a **Web app URL** ending in `/exec`.
6. **Click Copy** under the Web app URL and paste it to Claude in chat (it is not a password; it will sit in your site's code anyway). Claude puts it into the form.
7. **Test with the real thing.** Open your live site, fill in and submit the real contact form with the name `Test Lead`. Go back to the "Website leads" Sheet.
   **You should now see:** a "Leads" tab with a header row and one new row (time, name, email...). If not, tell Claude exactly what you see; do not redo steps.

8. **Every later code change (repeat each time).** Saving is not enough: the live link keeps running the OLD code until you publish a new version. Paste the new code, **Ctrl+S**, then **Deploy** → **Manage deployments** → click the **pencil (Edit)** on the active deployment → **Version** dropdown → **New version** → **Deploy**.
   **You should now see:** the same URL, now running the new code. Do NOT pick "New deployment": that creates a second, different URL. If the new code uses a new Google service, run any function once from the editor (Step 4) to accept the new permission.

## How Claude checks it worked
- Public read-only ping (no secrets): `curl -sL "<web-app-url>"` must print `{"ok":true}`. An HTML login page instead means "Who has access" is not "Anyone".
- Real proof: ask the user to submit the live form and read the row back (Step 7), or, with their OK, send one clearly labelled test row (`curl -sL -d "name=BUILDERKIT TEST&email=test@example.com" "<url>"`) and ask them to confirm and delete it.
- After any code change, repeat the ping AND a form test; a ping alone does not prove the new version is live.

## Traps (from real builds and the docs)
- No connector can edit Apps Script → the user pastes the code by hand; give ONE block, include `authorizeOnce` in the very first paste.
- Empty clipboard on paste → deploys a blank script and the form silently fails. Ask "do you see the code on screen?" before saving.
- Code saved but not redeployed → old code still runs. Google's docs: head deployment is for testing only; public use needs a versioned deployment (Manage deployments → Edit → New version).
- "Who has access" = Anyone with Google account → visitors get a login page, not your script.
- The `/dev` URL only works for people with edit access to the script; never put it on the site.
- Google warns "unverified app" only because the script reads/writes Sheets and has not been through public review; for your own script, Advanced → Go to ... (unsafe) is the expected path.
- Spam: anyone who knows the URL can post rows. The code ignores a hidden `website` field (bots fill it); Claude adds that hidden field to the form.
- Not verified in the official docs (tested by Claude on the real page instead): whether a browser `fetch` can read the reply cross-site. Post as a normal form, or `fetch` with `mode: 'no-cors'` and do not depend on the reply.

## If a screen looks different
Screens change. Search "Apps Script deploy web app docs" and follow the official page; tell Claude what you see and it adapts.
