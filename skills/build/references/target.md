# Target: the question bank

Goal: after one question round you can write BRIEF.md without guessing. Infer first and ask second. Every question
you can answer from the request, the files or an earlier message is one the user shouldn't see.

## What BRIEF.md needs (and how to get each)

| Field | Infer from | Ask if missing (plain options) |
|---|---|---|
| **Goal sentence** (user's words) | Their request, if it names an outcome | "What should happen because this exists?" Offer 2–3 likely outcomes plus Other |
| **Who it's for** | Business type, wording | "Who will use it most?" e.g. new customers on phones / existing customers / staff / you |
| **What they should do** | Business type | "What's the one action you want them to take?" e.g. book / call / WhatsApp / buy / sign up |
| **Priority order** | Rarely inferable | "Rank these" (only when two goals compete, like more bookings vs. looking premium) |
| **First real use** | Goal | "What would prove it works in real life?" e.g. first real enquiry / first customer login / first answered call |
| **Final domain and accounts** | Existing site, files | Only for login, payment or email jobs: "Will this live on your own domain? Which one?" |
| **References** | Links in the message | "Send a link, screenshot or screen recording of something you'd love this to feel like." Research will also find some, but the user's own example works best |
| **Budget** | n/a | Only if paid services are involved: "Monthly limit for paid tools?" e.g. $0 / $20 / $50 |
| **Deadline** | n/a | Only if they mention timing |

## Job-specific additions
- **Website:** what makes customers trust this business; what competitors do badly; real photos, logo and text available? Where do visitors come from (Google, Instagram, a link you send)?
- **App/dashboard:** who logs in, and what each person must be able to do; what decision each screen helps someone make; where the data comes from today.
- **Login/backend:** which sign-in options (Google, email, phone); what each signed-in person may see; who owns the accounts (Google Cloud, Supabase, domain).
- **Document, PDF, proposal or video:** who reads or watches it, on what (a phone over WhatsApp, a laptop, printed),
  maximum length, what they've already seen, what they should do after, and what must stay out (prices, deal terms).
  In one build a 9-page A4 proposal was unreadable on the owner's phone. The right answer was 2 pages, built for a phone.
- **Voice agent:** inbound or outbound; what a successful call ends with (booking, transfer, message); languages; which number; what the agent must never say (prices, legal claims).

## Turning vague into testable
- "Make it 10/10" → "What would a 10 look like? Name a site, app or video that's a 10 to you."
- "Make it better" → one question: "Polish what's there, redesign the look, or rebuild it?" A polish delivered when a
  redesign was wanted cost a full restart in the data.
- "Make it convert" → "Convert into what: a call, a WhatsApp message, a form, a purchase?"
- "Everything" (as a scope) → "Where does this system's job end? What do you handle yourself?"

## Pasted lists, plans and handoffs
Ask "what outcome is this list for?" before anything else, and copy the user's answer into the goal sentence. When the
list comes from another AI tool, plan to check its claims against the real files or site (stage 4).

## Writing the options
- Each option is one idea in one short sentence, understandable with no technical knowledge.
- Recommended option first, labelled "(Recommended)".
- If the user's answer contradicts your recommendation or the goal, say so in one line before building.
