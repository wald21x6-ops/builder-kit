---
name: voice-agent
description: >-
  Playbook for AI voice and chat agents: phone receptionists and front desks, outbound sales callers, WhatsApp, website or Instagram chat agents, built on ElevenLabs, Telnyx, Twilio, Vapi, Retell, Grok/OpenAI voice, or a custom server. Adds a test-rig check before every call, judging calls from the recordings, hard spend caps on credits, scripted practice calls before real ones, and a rule-book the agent must never break. Use it with the build skill whenever the user wants an AI that talks to customers on the phone or in chat, or says "voice agent", "AI receptionist", "answer my calls", "cold caller", "WhatsApp bot", "chatbot for my site".
---

# Voice and chat agent playbook

Use this with `build`. `<kit>` = the Builder Kit folder named in the session-start notice (usually `~/.claude/skills/builder-kit`).

In the source data the agent's *thinking* was rarely the problem. These were:
- **The test setup.** Only 3 of 15 test calls ran clean, and the failures came from mic level, laptop echo, a sleeping softphone, Wi-Fi and empty credit.
- **Unguarded spending.** One day of testing burned 9,000 of 10,000 credits and took the live phone line offline.
- **Claims not checked against recordings.** "Under a second" on the server was 2–3 seconds heard. A made-up caller name was praised as a success.

## Target (extra questions)
- Inbound or outbound? What does a successful call end with: a booking, a transfer, a message taken, a WhatsApp follow-up?
- Which number, in which country, and is it already bought and verified?
- Languages, and who checks quality in each (a native speaker for non-English).
- **What the agent must never do:** quote prices, promise dates, make legal or medical claims. These become hard rules and are tested.
- The rules of the market (calling hours, AI disclosure, do-not-call lists). Flag them, and let the user decide.

## Research (extra)
Compare platforms on **cost per minute** and **latency measured from recordings**. Look at what fails on real calls (Reddit,
X, YouTube build videos), and read the vendor docs for transfers, voicemail detection and WhatsApp limits. Some things
aren't possible on some channels (for example, transferring a WhatsApp voice call). Check that before planning it.

**Setup guides:** `backend-login/consoles/elevenlabs-telnyx.md` (agent, number, spend limits) and
`backend-login/consoles/meta-whatsapp.md` (WhatsApp Business, templates, limits, calling). Follow them screen by screen.

## Plan (extra)
- **Put the infrastructure that removes test flakiness first:** host the server in the cloud (not on a laptop), get a reliable test
  phone, and confirm the routing. In one build the cloud host was step 10 of 10 and arrived after days of flaky tests.
- **Hosting the agent's server:** a small cloud host (Render, Fly.io, Railway). Check whether the free tier sleeps when idle,
  because a sleeping server drops the first call. Use a paid tier or a keep-alive for a live line.
- **Knowledge comes from the owner,** not invented. Draft the fact sheet from their site and get their OK on it. Put "owner
  confirmed facts" on LAUNCH.md as a blocker.
- **Budget:** a SPEND.md row for every metered service (voice, LLM, phone minutes, numbers), with a cap and a test plan cost.

## Build and test
1. **Scripted practice calls first:** a simulated caller runs 10–30 scenarios, including rule-breaking attempts
   ("how much does it cost?", wrong language, rude, silent, voicemail). Score them against the hard rules. Use the cheapest model
   for the fake caller.
2. **Pre-dial check before every real test call** (`references/test-rig.md`): softphone registered, mic level, server reachable,
   credit above the floor, routing correct, the user ready (ask; don't ring someone who's asleep).
3. **Judge every real call from its recording:** what the caller heard, how long the agent took to respond as heard, and the words
   actually said. Fix the cause shown in the recording, not a guess. "Are you sure you got the issue you're fixing is the
   right one?" happened because a fix was made before the recording was checked.
4. Report spend after each batch: "This batch: 12 calls, $0.84; total $3.10 of the $10 cap."

## Prove it
- A real end-to-end call or chat on the real number or channel, matching the goal sentence (a booking made, a transfer completed).
- The hard rules held in practice calls (show the count).
- Latency as heard, measured from the recording.
- Every "can't do" stated plainly.

Put anything not yet live (WhatsApp calling, a local number, owner facts) in LAUNCH.md.
