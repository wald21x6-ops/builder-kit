# AI phone agent: ElevenLabs Agents + a Telnyx (or Twilio) number
_Last checked against the live docs: 2026-10-24 · sources: https://elevenlabs.io/docs/eleven-agents/quickstart · https://elevenlabs.io/docs/eleven-agents/phone-numbers/telephony/telnyx · https://elevenlabs.io/docs/eleven-agents/phone-numbers/sip-trunking · https://elevenlabs.io/docs/eleven-agents/phone-numbers/twilio-integration/native-integration · https://elevenlabs.io/docs/overview/administration/workspaces/api-keys · https://elevenlabs.io/docs/overview/administration/pay-as-you-go · https://elevenlabs.io/docs/overview/administration/billing · https://elevenlabs.io/docs/eleven-agents/customization/conversation-flow · https://elevenlabs.io/docs/eleven-agents/customization/privacy/audio-saving · https://elevenlabs.io/docs/api-reference/user/subscription/get · https://elevenlabs.io/docs/eleven-agents/api-reference/agents/get · https://developers.telnyx.com/docs/voice/sip-trunking/get-started · https://developers.telnyx.com/docs/voice/sip-trunking/configuration/outbound-voice-profiles · https://developers.telnyx.com/docs/voice/sip-trunking/configuration/concurrent-limits · https://developers.telnyx.com/docs/numbers/phone-numbers/getting-started · https://support.telnyx.com/en/articles/4380325-search-and-buy-numbers · https://developers.telnyx.com/api-reference/billing/get-user-balance-details_

**Takes about:** 60-90 min (plus Telnyx number rules for some countries, which can take days) · **You need:** a card for ElevenLabs and Telnyx, a mobile phone to test with, the business script (what the agent says, what it must never say), and one email to own both accounts.

## Before you start
- ElevenLabs now calls this product **ElevenAgents** (older guides say "Conversational AI" or "Agents Platform"). Same thing.
- **Decide the one account that owns everything** and write it down: ElevenLabs login email (placeholder `OWNER_EMAIL`), workspace name, agent name, phone number. Two ElevenLabs accounts got mixed up in a real build: the agent was in one, the key from the other.
- **Money first.** A real build used 9,000 of 10,000 credits in one day of unguarded testing and took a live line offline. Before any test: read the balance (step 2), agree a stop line, and Claude writes it into `.builder/SPEND.md` (account, credits now, stop line, per-minute price, daily call cap).
- Phone calls need a number in the right country. Telnyx sells numbers in 100+ countries, but some countries need paperwork (proof of address or business registration) before the number works: https://portal.telnyx.com/#/numbers/requirements. Check this before buying.
- Words: **SIP trunk** = an internet "phone line" between Telnyx and ElevenLabs. **E.164** = the number written with country code, like `+15551234567`.

## Steps (one screen at a time)
1. **Open** https://elevenlabs.io/app/sign-up → sign up with `OWNER_EMAIL` → verify the email. **Turn on two-step sign-in** in your profile. **You should now see:** the ElevenLabs home.
2. **Check plan and credits.** **Open** https://elevenlabs.io/app/subscription. Note the plan and credits left (dashboard labels may say "credits"; the API calls the same number `character_limit` minus `character_count`). **Expect:** the Free plan has a small allowance, and agent calls use credits per minute. Read the agent price per minute at https://elevenlabs.io/pricing (not read for this guide; tell Claude the number). Then **open** https://elevenlabs.io/app/developers → **Top Up**: keep **Auto Top Up OFF**; if you add funds, set the optional **monthly spend cap** (docs: Pay As You Go, minimum top-up $5 / INR 500). **You should now see:** a plan name and a credits number you can quote to Claude.
3. **Create the API key.** **Open** https://elevenlabs.io/app/settings/api-keys → create a key. Name:
   ```
   builder-kit-agent
   ```
   Set a **credit quota** (a hard cap for this key) and restrict **scopes** to what Claude needs (agents, conversations, phone numbers). **Expect:** a pop-up shows the key text once. Copy the **secret key text**, not the key's name or ID shown in the list (a real build pasted the ID and got 401 errors). Claude creates `.env.local` (git-ignored) and opens it in Notepad; you paste and save (never in chat):
   ```
   ELEVENLABS_API_KEY=paste_the_secret_key_text_here
   ```
   **You should now see:** Claude say the key works (it calls the read-only check below).
4. **Create the agent.** **Open** https://elevenlabs.io/app/agents → create a new assistant → enter a name → pick the **Blank template**. On the **Agent** tab:
   - **First message** (spoken when the call connects):
   ```
   Hi, this is the assistant for BUSINESS_NAME. How can I help you today?
   ```
   - **System prompt**: Claude drafts it from your script (role, tasks, what to refuse, when to say "I'll have a person call you back"). Keep answers to a couple of sentences, per ElevenLabs' own sample.
   - **Language**: set the language callers speak. Add more only if needed.
   - **Voice** tab: pick a voice from https://elevenlabs.io/voice-library. Higher-quality voices and models are slower, so for phone calls prefer fast.
   - **Knowledge Base** section: upload FAQs, price lists, opening hours. Keep it current.
   **You should now see:** the agent saved, with an `agent_...` ID in the page URL.
5. **Set the caps on the agent.** Open the **Advanced** tab → **Call limits**: set **Max conversation duration** (e.g. 300 seconds while testing). Also ask Claude to set the agent's daily conversation limit and concurrency by API (the default daily limit is 100000, and "bursting" is on by default, which charges double when over the limit). **You should now see:** the new limits when you reopen the tab. Claude records them in `.builder/SPEND.md`.
6. **Test in the browser first.** On the agent page press **Test AI agent**, allow the microphone, and talk for 1-2 minutes. Fix the prompt until it is right. **Expect:** a browser mic pop-up, click Allow. Browser tests cost credits too.
7. **Telnyx account.** **Open** https://telnyx.com/sign-up → sign up with `OWNER_EMAIL` → confirm email → log in at https://portal.telnyx.com/. **Add funds** under Billing/Payments (labels differ; ask Claude to read the page if unsure). Check **My Account > Verifications**: Level 1 is needed to assign a connection to a number and to attach it to an outbound voice profile (usually given when you confirm your email). Level 2 (a manual review) is needed for many outbound destinations and raises concurrent calls from 2 to 10.
8. **Buy the number.** In the portal go to **Numbers > Search & Buy Numbers** → choose **Country**, tick **Voice**, optionally area code → **Search** → **+ Add to Cart** → open the cart (top right) → **Place Order**. **Expect:** the upfront and monthly cost, deducted from balance; refunds are generally not given. **You should now see:** the number under **My Numbers**.
9. **Create an Outbound Voice Profile** (controls outbound calls and cost). Voice > **Outbound Voice Profiles** → create. Name it `agent-outbound`. Enable only the countries you will call; set a **daily spend limit** (resets 00:00 UTC) and a **max destination rate**. **You should now see:** the profile saved.
10. **Create the SIP connection** (ElevenLabs' Telnyx guide). Voice > **SIP Trunking** (https://portal.telnyx.com/#/voice/connections) → **Create SIP Connection** → type **FQDN** → save. Then:
    - **Authentication & Routing > Outbound Calls Authentication > Authentication Method: Credentials** → set a username and password (keep them for step 11; put the password only in `.env.local`).
    - **Add FQDN** and enter:
    ```
    sip.rtc.elevenlabs.io
    ```
    - **Inbound** tab: Destination Number Format `+E.164`; SIP Transport Protocol `TCP`; pick your **SIP Region**.
    - **Outbound** tab: choose the `agent-outbound` profile.
    - **Numbers** tab: assign your number to this connection.
11. **Import the number into ElevenLabs.** **Open** https://elevenlabs.io/app/agents/phone-numbers → **Import number** → **From SIP Trunk**. Fill: **Label**; **Phone Number** (E.164); Inbound: leave Allowed Numbers empty for now, Media Encryption **Allowed**; Outbound: **Address**
    ```
    sip.telnyx.com
    ```
    **Transport Type** TCP, Media Encryption Allowed, **Authentication** = the Telnyx username/password from step 10 → **Import**. Then open the number → **Assign Agent** → pick your agent. **Expect:** ElevenLabs says Telnyx inbound trunks don't use digest authentication; fill credentials for outbound only. ElevenLabs documents Telnyx as a SIP trunk setup (steps 10-11); only Twilio has a separate native import in its docs.
12. **Test call.** From your **mobile** (screen on, not battery-saver, no Do Not Disturb), dial the Telnyx number. **You should now see:** the agent greet you within a few rings. Talk for under 2 minutes. Stop; Claude runs the checks below.

## How Claude checks it worked (read-only; keys read from `.env.local`, never printed)
- Balance: `GET https://api.elevenlabs.io/v1/user/subscription` with header `xi-api-key` → report `status`, `character_limit - character_count`, `next_character_count_reset_unix`, and `max_credit_limit_extension` (0 = overage billing off, good). HTTP 401 = wrong key text (often the ID was pasted).
- Agent in this account: `GET /v1/convai/agents/{agent_id}` returns 200 (404/403 = wrong account). Check `conversation_config.conversation.max_duration_seconds` and `call_limits`.
- Number: `GET /v1/convai/phone-numbers` shows the number and its assigned agent.
- Call happened: `GET /v1/convai/conversations?agent_id=...` shows status and `call_duration_secs`; transcript at `GET /v1/convai/conversations/{id}`. Telnyx: `GET https://api.telnyx.com/v2/balance` (key in `.env.local`) for cost.
- Spend guard: before every test batch Claude reads the balance, compares it to the stop line in `.builder/SPEND.md`, and appends the figure after. Ask-the-user fallback: "What does the Subscription page show for credits left?"

## Recordings, transcripts, latency
- **Open** your agent > **Call history** (`Conversations` in API) to read transcripts and play audio. Audio saving is on by default; to change it use the agent's **Advanced** tab > **Privacy Settings**. Ask the caller's consent where law requires it.
- Judge speed by **listening to the recording of a real phone call**, not the browser test. Time the gap between the caller stopping and the agent starting; over about a second feels slow. Claude can pull transcript timestamps, but your ears decide.

## Twilio instead (short)
Buy a number at https://console.twilio.com/ (Phone Numbers). In ElevenLabs: **Phone Numbers > Import number** → Twilio: Label, Phone Number, **Twilio SID**, **Twilio Token**. ElevenLabs recommends a limited Twilio **API key** (SID starts `SK`, plus its secret) instead of the account Auth Token. Bought Twilio numbers support inbound and outbound; a **verified caller ID** only supports outbound. ElevenLabs sets up the Twilio number's webhook itself. Never paste the token in chat.

## Traps (from real builds and the docs)
- Unguarded testing burned 9,000 of 10,000 credits and took the live line down → step 2 balance, step 3 key quota, step 5 call limits, step 9 Telnyx daily spend limit. Test in 2-minute calls.
- Pasted the key's ID instead of the secret → 401 on every call. The secret is shown once; if lost, create a new key and delete the old one.
- Two ElevenLabs accounts mixed up → one owner email; Claude checks the agent ID returns 200 with this key.
- Calls fail only on some tests → the phone or softphone app was asleep or logged out. Use a real mobile, screen on; if using a softphone, open it and see "registered" first.
- "Common mistake" per ElevenLabs: SIP calls must include a number or ID before the `@`, never just `sip@...`.
- No audio or one-way audio → firewall/NAT on the other side; try Media Encryption "Disabled" briefly to isolate.
- Telnyx default is 2 concurrent calls until Level 2 verification; error `403 User channel limit exceeded D1` means you hit it.
- Overage: if `max_credit_limit_extension` is not 0 or you turned on Pay As You Go top-ups, running out will charge you instead of stopping. Decide this on purpose.

## Could not verify
Exact ElevenLabs dashboard layout for the key-list labels and the daily-limit field (set by API if not visible), the agents price per minute, Telnyx Billing page names, an outbound-call test button in ElevenLabs, and whether your country needs Telnyx paperwork.

## If a screen looks different
Screens change. Search "ElevenLabs agents telnyx SIP trunk docs" or "Telnyx buy number" and follow the official page; tell Claude what you see and it adapts.
