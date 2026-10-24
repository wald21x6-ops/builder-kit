# Pre-dial check (run before every real test call)

Twelve of fifteen test calls in one build failed for reasons unrelated to the agent. Run this checklist, and fix
anything ❌ before dialling.

| Check | How |
|---|---|
| Credit above the floor on every metered service | Read the balance through each provider's API (read-only); compare with SPEND.md |
| Server reachable from the internet | Hit its health URL from outside (not localhost). A laptop on Wi-Fi or a sleeping tunnel drops calls |
| Number routing points at the right place | Read the number's settings through the provider's API, and say where it routes |
| Test phone ready | Softphone signed in and registered (phones put softphone apps to sleep); or a real mobile |
| The person is ready | Ask "Ready for a test call now?" and wait for yes. Never call someone who said they're busy or asleep |
| Audio sanity | Headphones on (laptop speakers echo into the mic), mic not muted, input level normal |
| Recording on | The call will be recorded (with the tester's consent) so it can be judged afterwards |
| What this call tests | One line: "This call checks the opening line and the transfer" |

After the call:
- Download the recording and measure the response time as heard (from when the caller stops talking to when the agent starts).
- Write down the words actually said where they matter.
- Note the cost of this call.
- Record the cause in LOG.md, or "cause unknown". Never a guess written as fact.
