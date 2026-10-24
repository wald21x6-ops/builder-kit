# WhatsApp Business for an AI agent (WhatsApp Cloud API)
_Last checked against the live docs: 2026-10-24 · sources: https://developers.facebook.com/documentation/business-messaging/whatsapp/get-started · .../business-phone-numbers/phone-numbers · .../business-phone-numbers/registration · .../webhooks/create-webhook-endpoint · .../templates/overview · .../templates/template-review · .../messaging-limits · .../pricing · .../calling · .../calling/faq · .../embedded-signup/onboarding-business-app-users · https://www.facebook.com/business/help/2058515294227817 (business verification)_

**Takes about:** 1-2 hours of clicking, plus waiting: business verification up to 14 working days, template approval up to 24 hours · **You need:** a personal Facebook login, the business's legal name/address/website (HTTPS), a phone number that is NOT on WhatsApp (or one you will delete from WhatsApp), a payment card, and a public HTTPS web address for the webhook (your live site).

## Before you start
- **Two different products, same green logo.** The **WhatsApp Business app** is the phone app a shop owner types into by hand. The **WhatsApp Cloud API** is the same chat network, but your software sends and receives the messages (this is what an AI agent uses). A phone number is on one or the other. Docs: a number registered with Cloud API cannot also be used in the WhatsApp app (it still takes normal calls and SMS). A number already in use with WhatsApp cannot be registered until that WhatsApp account is deleted. Linking an existing Business-app number is a partner feature called "coexistence" (Embedded Signup), not covered here.
- Meta's words: **business portfolio** = your business's home in Meta (formerly Business Manager). **Messaging account** = the WhatsApp Business Account, "WABA" in older text. **System user** = a robot login owning a long-lived token.
- Decide the live domain first: the webhook needs a public `https://` address with a real certificate (self-signed certificates are not accepted).
- **Money.** Meta charges per delivered message from you to the customer (since 1 July 2025), by category and the customer's country. Messages customers send you are free. Since 1 Oct 2026, service replies (non-template) are free only for the first 1,000 per month per number, and **Meta stops delivering them if there is no payment method** once the free allowance is used. Rates: https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing. Not verified here: the exact rate for your country; read the rate card and tell Claude.
- **AI-bot policy (secondary sources only, not Meta's terms text):** reports say Meta's Jan 2026 terms ban general-purpose AI assistants on the platform, while business bots for support, bookings and orders remain allowed. Keep the agent business-specific. Verify against Meta's current WhatsApp Business Solution Terms.

## Steps (one screen at a time)
1. **Open** https://developers.facebook.com/async/registration/ and sign in with your Facebook account → accept the developer terms → verify phone/email if asked. **You should now see:** the Meta for Developers home.
2. **Create the app.** **Open** https://developers.facebook.com/apps → **Create App** → App name:
   ```
   MyBusiness WhatsApp Agent
   ```
   → your email → **Next** → choose the use case **Connect with customers through WhatsApp** → **Next** → choose your **business portfolio** or create one → **Next** (a publishing-requirements list appears; you may have none) → **Create app**. **You should now see:** Customize use case > Connect on WhatsApp > Quickstart.
3. **First test message (free test number).** Click **Start using the API** → **API Setup**. Under the Messaging account, pick an existing one or **Create a WhatsApp Business account**. Click **Generate access token** (temporary, expires quickly) → **From**: the test number → **To**: your own phone's WhatsApp number → **Send message**. **You should now see:** a `hello_world` template message on your phone. **Reply to it** (this opens a 24-hour window). Copy two numbers into `.env.local` (not secret, but needed): the **Phone number ID** and the **Messaging account ID**.
4. **Webhook (how Meta tells your app a customer wrote).** First choose a made-up verify token and have Claude set it on the server:
   ```
   WHATSAPP_VERIFY_TOKEN=make_up_a_long_random_phrase
   ```
   Claude deploys the endpoint so that it answers Meta's check (`hub.challenge`) and checks the `X-Hub-Signature-256` signature using your **app secret** (App Dashboard > App settings > Basic > App secret > Show; paste into `.env.local` as `WHATSAPP_APP_SECRET=...`, never into chat). Then in the dashboard open **Use cases > Customize > Configuration** (older apps: **WhatsApp > Configuration**) → **Callback URL**:
   ```
   https://YOUR-DOMAIN/api/whatsapp-webhook
   ```
   → **Verify token**: the same phrase → **Verify and save**. **Expect:** it fails unless the endpoint is live and returns the challenge with status 200. **You should now see:** a list of fields; subscribe to **messages**. Message-status updates (delivered/read) also arrive here.
5. **Permanent token (the temporary one dies).** **Open** https://business.facebook.com/latest/settings → **System users** → **Add** → name it `whatsapp-agent-bot` → select it → **Assign Assets**: your app → toggle **Manage app** (Full control); your WhatsApp account → toggle **Manage WhatsApp Business accounts** (Full control) → **Assign assets** → **Generate token** → pick the app → tick `business_management`, `whatsapp_business_messaging`, `whatsapp_business_management` → **Generate token**. **Expect:** the token is shown once. Claude opens `.env.local` in Notepad; you paste and save:
   ```
   WHATSAPP_ACCESS_TOKEN=paste_the_system_user_token_here
   ```
   **You should now see:** Claude confirm the token works (read-only check below).
6. **Test the real loop.** From your phone, message the test number; Claude shows the incoming webhook and replies with a normal text message (allowed inside the 24-hour window).
7. **Use your own number (when ready).** Rules from Meta: you own it; it has a country code (no short codes); it can receive a voice call or SMS; it is not in use with WhatsApp. On your phone's WhatsApp, delete that number's account first (WhatsApp FAQ linked from the docs: https://faq.whatsapp.com/2138577903196467). Then in the dashboard **API Setup** add a phone number (or in **WhatsApp Manager** at https://business.facebook.com/latest/whatsapp_manager/ > Account tools > Phone numbers), enter a **display name** (reviewed by Meta) and the code Meta sends by SMS/voice. Finally Claude calls the register endpoint `POST /{PHONE_NUMBER_ID}/register` with a 6-digit PIN you choose (store the PIN in `.env.local`; you cannot register via the dashboard; the limit is 10 tries per 72 hours). Do this only after steps 3-6 work, and tell customers first: that number leaves the WhatsApp app.
8. **Verify the business.** **Open** Meta Business Suite > **Security Centre** → **Start verification** (needs Full control of the portfolio). Enter legal name, address, phone, website (must load on HTTPS), confirm details (upload a business licence or similar if no match), pick a confirm method (email, phone, text, WhatsApp, or domain), **Done**. **Expect:** up to 14 working days; "Ineligible for verification" means Meta will notify you elsewhere. New portfolios can message only 250 unique customers per rolling 24 hours outside the 24-hour window; verification is one path to 2,000.
9. **Templates (messages you start).** Outside the 24-hour window you can only send an approved template. **Open** https://business.facebook.com/latest/whatsapp_manager/message_templates → create → category (**Marketing**, **Utility** or **Authentication**; the category sets the price), language, text with `{{1}}`-style variables plus sample values (no start/end with a variable, no `#$%` in variables) → submit. **Expect:** decision within 24 hours; status "Active - Quality pending" means usable.
10. **Add the payment method.** **Open** https://business.facebook.com/latest/billing_hub/ → add a card for the Messaging account. **You should now see:** the card on file.

## Calling (what is possible today)
- The WhatsApp Business Calling API exists (voice over the internet; users call the business or business calls users). Needs: number on Cloud API (not the Business app), a messaging limit of at least 2,000 unique recipients/day, the `calls` webhook field subscribed (or SIP), and calling switched on in the number's call settings (off by default).
- **Business-initiated calling is not available when the business number is from the US, Canada, Egypt, Vietnam or Nigeria.** User-initiated calls work wherever Cloud API works.
- Business-started calls need the user's permission first; the calling page quotes tight production limits on permission requests per business-and-user pair (1 a day, 2 a week), so check the user-call-permissions page before promising outbound calls.
- **Call transfer:** Meta's calling docs do not describe any transfer feature, and a real build found WhatsApp call transfer was not possible. Plan a human hand-off as: the agent ends the call and messages/phones the person back by another channel.
- Sandbox accounts for calling are for Tech Partners only; ordinary builders test with the public test number after turning calling on.

## How Claude checks it worked (read-only; token read from `.env.local`, never printed)
- Token and number: `GET https://graph.facebook.com/v26.0/{PHONE_NUMBER_ID}?fields=status,display_phone_number` with `Authorization: Bearer ...` → expect `"status":"CONNECTED"` (Meta's example). 400/190 = expired or wrong token (the temporary token expires fast).
- Templates: `GET /{WABA_ID}/message_templates?fields=name,status,category` → `APPROVED`.
- Webhook: ask the user to message the number; Claude confirms the POST arrived with a valid signature in the server logs.
- Spend guard: no free balance API here. Before any template send beyond one-person tests, Claude writes in `.builder/SPEND.md`: category, country, per-message rate from the rate card, recipient count, total cap, and gets a yes. Never bulk-send marketing templates to test.
- Ask the user: "Does the reply show on your phone, and does the number show Connected in WhatsApp Manager?"

## Traps (from real builds and the docs)
- Temporary token used in production → silent failures after a day → system-user token (step 5).
- Webhook "verification failed" → URL not live on HTTPS, verify token mismatch, or the endpoint does not echo `hub.challenge` with 200.
- Replies fail after a day → the 24-hour window closed; send an approved template instead.
- Template rejected → missing sample values, variable at start/end, or content asking for card or ID numbers.
- Number cannot be added → still active on WhatsApp; delete that WhatsApp account first.
- Only 250 customers a day → verify the business, then Meta scales the limit.
- Planning WhatsApp call transfer or business-initiated calls from a US/Canada number → not available (see Calling).

## Could not verify
Exact dashboard labels beyond Meta's written steps (the docs, not the logged-in app, were read); the per-country rate; the system-user role Meta suggests; the AI-bot terms text; the user-call-permission numbers beyond what the calling page quotes.

## If a screen looks different
Meta renames things often (WABA is now "Messaging account"). Search "WhatsApp Cloud API get started" on developers.facebook.com and follow the official page; tell Claude what you see and it adapts.
