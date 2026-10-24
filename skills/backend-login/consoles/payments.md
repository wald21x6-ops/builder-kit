# Stripe or PayPal: take payments
_Last checked against the live docs: 2026-10-24 · sources: https://docs.stripe.com/payment-links · https://docs.stripe.com/payment-links/create · https://docs.stripe.com/keys · https://docs.stripe.com/sandboxes · https://docs.stripe.com/sandboxes/dashboard/manage · https://docs.stripe.com/testing · https://docs.stripe.com/webhooks · https://docs.stripe.com/checkout/fulfillment · https://docs.stripe.com/payments/checkout · https://docs.stripe.com/get-started/checklist/go-live · https://stripe.com/global · https://support.stripe.com/questions/stripe-accounts-are-invite-only-in-india · https://docs.stripe.com/india-accept-international-payments · https://developer.paypal.com/payment-links-buttons/create-payment-link/ · https://developer.paypal.com/payment-links-buttons/faq · https://developer.paypal.com/api/rest/ · https://developer.paypal.com/sandbox-testing/accounts · https://www.paypal.com/in/cshelp/article/can-i-use-paypal-to-receive-payments-from-indian-customers-help1049_

**Takes about:** Stripe link 15 min, Stripe Checkout + webhook 30-45 min (plus Claude's coding time), PayPal link 15 min. Business verification by either company can take days. · **You need:** a business or personal bank account in a supported country, an email you control, a phone (for codes), and the live site address if you will use Checkout.

## Before you start
- **Check your country first (5 min, saves days).** Stripe signs up only supported countries: https://stripe.com/global. Stripe's own list shows **India as "Preview"**, and its support page says Stripe is **invite-only in India**: Indian businesses cannot self-sign-up and must request an invite from sales (https://stripe.com/in/contact/sales). Existing Indian accounts keep working. Indian exports need a registered business (not an individual), and an Importer Exporter Code (IEC) if selling physical goods (per https://docs.stripe.com/india-accept-international-payments). Not verified: how long invites take.
- **PayPal in India:** PayPal's India help says a business account **cannot receive domestic (India-to-India) payments**, only international ones. If your buyers are in India, neither Stripe nor PayPal may work for you; ask Claude to research a local provider (not covered here, not verified).
- **Pick the simplest option that does the job:**
  - *Payment Link / PayPal button (no code):* one product, a few products, donations, invoices, "pay me" pages. Stripe or PayPal hosts the whole payment page. Choose this unless you need more.
  - *Checkout (coded):* the buyer must log in first, carts with many items, access that unlocks automatically after paying, subscriptions tied to user accounts. Needs a server (to hold the secret key) and a webhook.
- Decide who owns the account (you, or the client with you invited). Payouts go to the owner's bank.
- Turn on two-step sign-in on the account. Money lives here.

## Words you will meet
- **Sandbox / test mode:** a pretend copy of Stripe where no real money moves. Stripe now calls this a "sandbox" (older text still says "test mode"). Keys start `pk_test_`/`sk_test_`.
- **Live mode:** real money. Keys start `pk_live_`/`sk_live_`.
- **Webhook:** Stripe or PayPal calling a web address on your server to say "this person paid". Its **signing secret** (`whsec_...`) proves the call is genuine.

## Steps: Stripe (one screen at a time)
1. **Open** https://dashboard.stripe.com/register → **type** your email, name, a password → **click** Create account. **Expect:** an email to confirm and possibly a country picker. If your country is not offered, stop and read "Before you start". **You should now see:** the Stripe Dashboard home.
2. **Switch to a sandbox first.** In the Dashboard, **click** the account name at the top-left (the "account picker") → **Switch to sandbox**. If none exists: **Create sandbox** → name it:
   ```
   my-app-testing
   ```
   → choose **Create an account from scratch** (or "Copying your account") → **Create sandbox**. **You should now see:** a "Sandbox" label near the account name (exact colour/wording not verified). Everything below, until step 10, happens here. (Stripe also keeps one older "test mode sandbox"; Stripe's docs say new projects should use a general sandbox.)
3. **Create a product and price.** **Open** https://dashboard.stripe.com/products (while in the sandbox) → **click** + Add product (label may read "Create product") → fill **Name**, **Pricing: One-off** (or Recurring), **Price** and currency → **Save/Add product**. **You should now see:** the product with a price ID starting `price_`.
4. **No-code path, make a Payment Link.** **Open** https://dashboard.stripe.com/payment-links/create/standard-pricing → pick the product from step 3 (or **+ Add a new product**) → **click** Create link. **You should now see:** a link on `buy.stripe.com` (sandbox links usually contain `test_`; not verified). Paste it in your browser address bar later for the test. To put it on a site, use **Copy link** or the **Buy button** option (https://docs.stripe.com/payment-links/buy-button).
5. **Coded path, get the keys.** **Open** https://dashboard.stripe.com/apikeys (still in the sandbox).
   - **Publishable key** (`pk_test_...`): safe in the browser. Show Claude only the first 8 characters if it needs to confirm.
   - **Secret key** (`sk_test_...`) or a **Restricted key** (`rk_test_...`, Stripe recommends these): server only. **Never paste either into this chat.** To create one: **Create secret key** → enter the emailed/texted code → name it → **Create**. In sandbox you can re-view keys later; in live mode you see a new secret key **once only**.
   - Claude creates `.env.local` (already git-ignored) and opens it in Notepad. You paste there and save:
   ```
   STRIPE_SECRET_KEY=paste_your_sk_test_or_rk_test_key_here
   STRIPE_PUBLISHABLE_KEY=paste_your_pk_test_key_here
   ```
   **You should now see:** Claude confirm "key present, starts with sk_test_" without printing it.
6. **Coded path, add a webhook (needed for automatic fulfilment).** Stripe's docs say webhooks are required to fulfil orders reliably, and for subscriptions (https://docs.stripe.com/checkout/fulfillment). Payment Links with manual fulfilment (you watch the Dashboard/emails) do not need one. Your site must already be live on an `https://` address, or Claude uses the Stripe CLI instead (`stripe listen`) while building locally.
   **Open** https://dashboard.stripe.com/webhooks (Workbench, Webhooks tab) → **Create an event destination** → **Your account** → choose **Snapshot** (simplest; "Thin" is Stripe's default recommendation but needs different code, so tell Claude which you picked) → event type:
   ```
   checkout.session.completed
   ```
   → **Continue** → destination type **Webhook endpoint** → **Continue** → **Endpoint URL** (replace with your real address):
   ```
   https://YOUR-DOMAIN/api/stripe-webhook
   ```
   → finish. **You should now see:** a **Signing secret** `whsec_...`; **click** Reveal secret. Paste into `.env.local` (never in chat):
   ```
   STRIPE_WEBHOOK_SECRET=paste_your_whsec_value_here
   ```
   **Expect:** the sandbox and live modes have separate webhook endpoints and separate `whsec_` values.
7. **Test purchase (the only real proof).** Open the Payment Link (or your site's Buy button). At the card form type:
   ```
   4242 4242 4242 4242
   ```
   Any future expiry date (e.g. 12/34), any 3-digit CVC, any name and postcode. Card numbers are from Stripe's testing page, https://docs.stripe.com/testing (this one is "Visa", success). Also try the declines on that page, e.g. `4000 0000 0000 0002` (generic decline) and `4000 0000 0000 9995` (insufficient funds). **You should now see:** the thank-you page, then the payment in https://dashboard.stripe.com/payments (sandbox) with status Succeeded.
8. **Check it reached your app.** After the test purchase, the order must show up where your app records it (database row, "Paid" status, access granted, email sent). Look at the webhook's **Event deliveries** in the Webhooks page: each should show a 200 response.
9. **Go-live checklist.** Read https://docs.stripe.com/get-started/checklist/go-live. Fill in business details and bank account (Dashboard shows an "Activate" or "Complete your profile" banner) and finish identity checks.
10. **Switch to live mode only after steps 7-8 passed.** Use the account picker to leave the sandbox. Recreate the product and price in live mode (sandbox objects do not carry over; use the same names). Live Payment Link: repeat step 4. Coded: on https://dashboard.stripe.com/apikeys copy the `pk_live_`; create the live secret/restricted key (shown once) and paste into the **host's** environment variables (Vercel etc.), not into chat; create a live webhook endpoint (step 6) and its own `whsec_`. Make one real small purchase yourself and refund it from the Dashboard.

## Steps: PayPal (no-code link or button)
1. **Open** https://www.paypal.com/business/open-business-account → create a **Business** account (not Personal) → verify your email and confirm business details. **Expect:** extra verification before you can receive large amounts. In India the account is international-payments only (see above).
2. **Test first.** Register at https://developer.paypal.com/dashboard/ with the same login. It auto-creates a sandbox **business** and a sandbox **personal** account. **Open** https://developer.paypal.com/dashboard/accounts (Sandbox > Accounts) and open an account to see its fake email and password (exact menu label not verified).
3. **Open** https://www.sandbox.paypal.com/ncp/links/create and sign in as the sandbox **business** account. Build the link as in step 5 below. This tests without real money (PayPal's FAQ says sandbox works for links and buttons).
4. **Pay with the sandbox personal account:** open the sandbox link in a private window and log in with the fake personal email and password from step 2. **You should now see:** the payment in the sandbox business account's Activity.
5. **Live link:** **open** https://www.paypal.com/ncp/links/create (or in PayPal: **Pay & Get Paid > Create Payment Links and Buttons**) → **Product** tab: name and price (fixed or customer-set) → optional **Checkout** tab (shipping, tax) and **Confirmation** tab (Auto-return URL on your site) → **Build it** → copy the link, button code or QR code.
6. **Coded PayPal (only if you need it):** Developer Dashboard → **Apps & Credentials** → toggle **Sandbox/Live** top-right → copy **Client ID** (browser OK) and **Secret** (server only, `.env.local`). Webhooks: **Apps and Credentials > Manage webhooks**, add a callback URL and events.

## How Claude checks it worked
- Stripe, read-only, key read from `.env.local` and never printed: `GET https://api.stripe.com/v1/checkout/sessions?limit=3` and `GET /v1/payment_intents?limit=3` with the `sk_test_` key; expect the test purchase with `status: complete` / `payment_status: paid`. The key prefix (`sk_test_` vs `sk_live_`) is checked by length/prefix only.
- Check the app side: the order row, role or email exists in your database. A paid Stripe screen without that is a failed build.
- PayPal: ask "What does Activity show in the sandbox business account?" (Claude cannot read it without your secret).
- Metering: Stripe sandbox and PayPal sandbox cost nothing. Claude writes a line in `.builder/SPEND.md` before the first live-mode charge ("live charge approved by user, amount X") and never makes live charges itself.

## Traps (from real builds and the docs)
- Pretty payment page works but the app never records it → the webhook is missing, wrong URL, wrong `whsec_`, or the code changed the raw request body (Stripe requires the raw body to verify the signature).
- Mixed keys: `pk_test_` with an `sk_live_` (or the reverse) fails → both from the same mode.
- Pasted the **secret** key where the publishable one goes → only `pk_` goes in the browser; anything else in front-end code is leaked. Rotate it if exposed.
- Products and webhooks made in the sandbox do not exist in live mode → recreate them at go-live.
- Your success page is not proof of payment (a buyer can pay and never reach it). Fulfil from the webhook.
- Webhooks can arrive twice or late → the code must tolerate duplicates.
- India (above): ask Stripe sales for an invite before promising a client Stripe; PayPal India means international buyers only.

## If a screen looks different
Screens change (Stripe's docs now say "sandbox" where older guides say "test mode"). Search "Stripe <task> docs" or "PayPal <task> developer" and follow the official page; tell Claude what you see and it adapts.

## Could not verify
- Exact button labels inside the live Dashboard (docs were read, not the logged-in app); how long Stripe India invites take; whether Stripe's "Thin" webhook payload suits your code (Snapshot is the older, widely documented format).
