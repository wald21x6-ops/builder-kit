# Builder Kit

> **AI agents:** to install this for your user, follow [INSTALL.md](INSTALL.md).

**Build websites, apps, dashboards, logins and AI voice agents with Claude Code the way experienced builders do,
even if you're not technical.**

## Install
Paste this into Claude Code (terminal or desktop app):

```
Install Builder Kit from https://github.com/wald21x6-ops/builder-kit
```

Claude reads the install guide, sets everything up, asks you a few quick questions, and you're ready. About 10 minutes.

## Then just say what you want
- *"Make me a website for my gym."*
- *"I need an app where my customers can see where their order is."*
- *"Add Google login to my site."*
- *"Build an AI receptionist that answers my shop's phone."*
- *"My client sent changes to the website."*

## What it does differently
This kit was built by mining 14 real builds (websites, apps, a CRM, Google login, voice agents) and every
correction made during them, about 230 in total. Three findings shaped it:

1. **Most failures weren't bad prompting.** Only 17 of about 230 corrections came from an unclear request. The big causes were
   Claude saying "done" without checking what you'd actually see, changing things nobody asked for, and people getting stuck
   in setup screens.
2. **Research before planning wins**, but only with a clear target first, a read-back before spending, and a stopping point.
3. **Fast builds still stall before real use.** So "done" means the first real customer, call or login, not finished code.

So every build follows six stages:

| Stage | What happens | Why |
|---|---|---|
| 1. Target | A few plain questions: who it's for, what should happen, what proves it worked | The best builds fixed this first; the worst never did |
| 2. Research | Reads competitors, Reddit, YouTube, GitHub and docs **now**, not from old memory | What works changes monthly |
| 3. Read-back | One screen: what it'll build, the steps only you can do (with exact clicks), the costs | One approval instead of dozens of corrections |
| 4. Build | Riskiest part first, then builds without bothering you | |
| 5. Prove it | Checks the live site at your screen sizes, as every kind of user, with an independent reviewer | "It should work" isn't proof |
| 6. Finish | Tracks everything left before real use | So it actually gets used |

**Automatic checks** run in the background whatever you type:
- No "done" without proof.
- Paid tools need a spending cap first.
- A warning before publishing anything unchecked or made by another session.
- Dangerous delete commands blocked.
- Question boxes rewritten if they're full of jargon.
- Your project notes loaded every session, so you never re-explain.

## What's inside
| Skill | For |
|---|---|
| `build` | The entry point: the six stages |
| `website` | Sites, landing pages, redesigns, clones, client revisions |
| `app` | Apps, dashboards, CRMs, booking and ordering systems |
| `backend-login` | Google login, Supabase, payments, email, domains, going live, with click-by-click console guides |
| `voice-agent` | Phone and chat agents (ElevenLabs, Telnyx, Twilio, WhatsApp) |
| `research` | The research sweep plus a scraper that tries free tools first |
| `project-memory` | Project notes that let any new session pick up where the last one stopped |
| `builder-setup` | First-time setup |

## Requirements
Claude Code · Node.js 22+ · Git · Google Chrome or Edge · Python 3 (for research). The setup checks all of these and
offers to install anything missing. Research works free out of the box. Firecrawl or Apify keys are optional extras.

## Privacy
Everything runs on your computer. API keys stay in a local file you fill in yourself and are never sent to chat.
There's no tracking or analytics. Social-media research uses a **spare** account you sign into yourself, and it only ever reads.

## Update or remove
Update: ask Claude to "update Builder Kit" (it runs `git pull` in `~/.claude/skills/builder-kit`). Remove: delete that folder.

## License
MIT
