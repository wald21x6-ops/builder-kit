"""Firecrawl over plain urllib. Paid, and the rung that actually gets hard pages.

Proven on the Meta Ad Library, which is why it sits at the bottom of most
ladders rather than being removed. It is also the only provider here that can
quietly cost money, so every call is priced before it is made and charged to
budget.json after -- the router will not start a call it cannot afford.

Endpoints used (Firecrawl v2):
    POST /v2/scrape       one page
    POST /v2/search       web search
    POST /v2/crawl        start a crawl, then GET /v2/crawl/{id} until done

Keys: FIRECRAWL_API_KEY, and optionally FIRECRAWL_API_KEY_2 / _3 for further
accounts, in the environment or in ~/.claude/builder/scrape/.env. They are spent in
slot order and rotated when one runs out, the same way Apify's are.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request

import state
from providers.base import Clock, lost, won

NAME = "firecrawl"
CAPABILITIES = {"static_html", "rendered_page", "hard_page", "extract", "crawl_site", "search"}

# Firecrawl's own pricing: 1 credit for a markdown scrape, 5 when the stealth
# proxy is used, 5 for a JSON/schema extraction. hard_page IS the stealth job,
# hence 5 -- see cost_for() for the case where stealth is asked for explicitly.
COST_PER_CALL = {
    "static_html": 1.0,
    "rendered_page": 1.0,
    "hard_page": 5.0,
    "extract": 5.0,
    "crawl_site": 1.0,   # per page; the real total is charged after the run
    "search": 1.0,
}

# Host only. Every call site already writes the full "/v2/..." path, so
# baking /v2 in here produced POST /v2/v2/scrape and a 404 on the first
# real call. Verified 2026-08-16.
BASE = "https://api.firecrawl.dev"
TIMEOUT = 120
CRAWL_POLL_SECONDS = 5
CRAWL_MAX_POLLS = 60


SELF_ACCOUNTING = True  # bills per account itself; the router must not charge again
# One slot per account. Slot "1" is the plain FIRECRAWL_API_KEY, so a one-account
# setup behaves exactly as it always did; a slot with no key is never picked.
SLOTS = (("1", ("FIRECRAWL_API_KEY",)),
         ("2", ("FIRECRAWL_API_KEY_2",)),
         ("3", ("FIRECRAWL_API_KEY_3",)))
FREE_TIER = 1000  # what a newly added account is allowed until a human says otherwise


def accounts(root=None) -> list[tuple[str, str]]:
    """Every (slot, key) that is actually configured, in slot order."""
    out = []
    for slot, names in SLOTS:
        found = state.api_key(*names, root=root)
        if found:
            out.append((slot, found))
    return out


def key(root=None) -> str:
    found = accounts(root)
    return found[0][1] if found else ""


def _ensure_slots(budget: dict, root=None) -> bool:
    """Give every configured key its own counter. True if the budget changed.

    Slots exist only for keys that exist: an empty slot with a quota would make
    `status` promise credits no account can spend. Slot 1 inherits whatever the
    old single-account entry had already used.
    """
    entry = budget.setdefault(NAME, {"monthly_quota": FREE_TIER, "used": 0, "resets_on": None})
    subs = entry.setdefault("accounts", {})
    changed = False
    for slot, _ in accounts(root):
        if slot in subs:
            continue
        first = slot == "1"
        subs[slot] = {"monthly_quota": entry.get("monthly_quota") if first else FREE_TIER,
                      "used": entry.get("used", 0) if first else 0,
                      "resets_on": entry.get("resets_on") or state.first_of_next_month()}
        changed = True
    if changed:
        entry["monthly_quota"] = sum(float(sub.get("monthly_quota") or 0) for sub in subs.values())
        entry["used"] = sum(float(sub.get("used", 0)) for sub in subs.values())
    return changed


def available(root=None) -> tuple[bool, str]:
    found = accounts(root)
    if not found:
        return False, "no FIRECRAWL_API_KEY in env or ~/.claude/builder/scrape/.env"
    if len(found) == 1:
        return True, "API key present"
    return True, f"{len(found)} accounts configured (slots {', '.join(slot for slot, _ in found)})"


def sync_budget(root=None) -> bool:
    """Replace each account's counter with Firecrawl's own. True if any answered."""
    budget = state.load_budget(root)
    changed = _ensure_slots(budget, root)
    synced = False
    for slot, api_key in accounts(root):
        status, payload = _call("/v2/team/credit-usage", None, api_key, method="GET")
        data = payload.get("data") if isinstance(payload, dict) else None
        if status != 200 or not isinstance(data, dict) or data.get("remainingCredits") is None:
            continue
        quota = float(budget[NAME]["accounts"][slot].get("monthly_quota") or 0)
        state.set_usage(budget, NAME, max(quota - float(data["remainingCredits"]), 0.0),
                        resets_on=str(data.get("billingPeriodEnd") or "")[:10] or None, slot=slot)
        synced = True
    if synced or changed:
        state.save_budget(budget, root)
    return synced


def cost_for(job: str, **opts) -> float:
    base = COST_PER_CALL.get(job, 1.0)
    if opts.get("stealth") and base < 5.0:
        return 5.0
    if opts.get("schema") and base < 5.0:
        return 5.0
    if job == "crawl_site":
        # Charged per page, so reserve the whole cap up front. Under-reserving is
        # how a 50-page crawl walks past a quota that said it had 10 credits left.
        return float(opts.get("max") or opts.get("max_pages") or 50)
    return base


def _call(path: str, body: dict | None, api_key: str, method: str = "POST") -> tuple[int, dict]:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    request = urllib.request.Request(
        f"{BASE}{path}", data=data, method=method,
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            return response.status, json.loads(response.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", "replace")
        try:
            payload = json.loads(raw or "{}")
        except json.JSONDecodeError:
            payload = {"error": raw[:400]}
        if isinstance(payload, dict) and exc.headers.get("Retry-After"):
            payload["retry_after"] = exc.headers.get("Retry-After")
        return exc.code, payload


def _kind_for(status: int) -> str:
    if status == 401:
        return "no_key"
    if status == 402:
        return "paywall"          # out of credits -- a budget problem, not a site problem
    if status in (403, 406, 429):
        return f"blocked_{status}"
    return f"http_{status}"


def _scrape_body(job: str, url: str, opts: dict) -> dict:
    formats: list = ["markdown"]
    if job == "extract" or opts.get("schema"):
        schema = opts.get("schema")
        entry: dict = {"type": "json"}
        if isinstance(schema, dict) and schema.get("prompt"):
            entry["prompt"] = schema["prompt"]
        if isinstance(schema, dict) and schema.get("schema"):
            entry["schema"] = schema["schema"]
        elif isinstance(schema, dict) and "prompt" not in schema:
            entry["schema"] = schema
        formats = [entry, "markdown"]
    body: dict = {"url": url, "formats": formats, "onlyMainContent": bool(opts.get("main_only", False))}
    if opts.get("stealth") or job == "hard_page":
        body["proxy"] = "stealth"
    if opts.get("wait_for"):
        body["waitFor"] = int(opts["wait_for"])
    return body


def fetch(job: str, url: str, **opts):
    """Walk the accounts until one can pay. A 402 from Firecrawl benches that
    account for the cycle and the next one takes the call."""
    root = opts.get("state_root")
    slots = accounts(root)
    if not slots:
        return lost(NAME, job, url, "no FIRECRAWL_API_KEY", "no_key")
    if job not in CAPABILITIES:
        return lost(NAME, job, url, f"{NAME} does not do {job}", "unsupported")

    budget = state.load_budget(root)
    if _ensure_slots(budget, root):
        state.save_budget(budget, root)
    price = cost_for(job, **opts)
    for slot, api_key in slots:
        if not state.account_can_afford(budget, NAME, slot, price):
            continue
        result = _fetch_one(job, url, api_key, opts)
        if result.ok:
            state.charge_account(budget, NAME, slot, result.cost, root)
            return result
        if result.error_kind != "paywall":
            return result
        # Their ledger beats ours: this account is out, whatever we had counted.
        state.exhaust_account(budget, NAME, slot, root)
        budget = state.load_budget(root)
    # "quota", not "paywall": out of credits is about us, not about this site,
    # and must not bench firecrawl on the domain for a week.
    return lost(NAME, job, url, f"all {len(slots)} Firecrawl account(s) are out of credits this cycle", "quota")


def _fetch_one(job: str, url: str, api_key: str, opts: dict):
    clock = Clock()
    price = cost_for(job, **opts)

    if job == "search":
        status, payload = _call("/v2/search", {"query": url, "limit": int(opts.get("limit") or opts.get("n") or 10)}, api_key)
    elif job == "crawl_site":
        return _crawl(url, opts, api_key, clock)
    else:
        status, payload = _call("/v2/scrape", _scrape_body(job, url, opts), api_key)

    if status >= 400 or not payload.get("success", status < 400):
        message = payload.get("error") or payload.get("message") or f"HTTP {status}"
        # A failed call is not billed by Firecrawl, so it is not charged here
        # either -- the router only charges what the provider reports as done.
        # data["retry_after"] paces the router's one retry after a 429.
        hint = {"retry_after": payload["retry_after"]} if payload.get("retry_after") else None
        return lost(NAME, job, url, str(message)[:400], _kind_for(status), ms=clock.ms(), data=hint)

    data = payload.get("data", payload)
    if job == "search":
        results = data.get("web", data) if isinstance(data, dict) else data
        return won(NAME, job, url, content=json.dumps(results, ensure_ascii=False)[:200000],
                   data=results, cost=price, ms=clock.ms())

    content = (data.get("markdown") or data.get("html") or "") if isinstance(data, dict) else ""
    extracted = data.get("json") if isinstance(data, dict) else None
    return won(NAME, job, url, content=content,
               data={"extracted": extracted, "metadata": (data or {}).get("metadata")},
               cost=price, ms=clock.ms())


def _crawl(url: str, opts: dict, api_key: str, clock):
    """Start a crawl, then poll until it finishes. Bounded -- never waits forever."""
    import time

    limit = int(opts.get("max") or opts.get("max_pages") or 50)
    body = {"url": url, "limit": limit, "maxDiscoveryDepth": int(opts.get("depth") or 2),
            "scrapeOptions": {"formats": ["markdown"]}}
    status, payload = _call("/v2/crawl", body, api_key)
    if status >= 400 or not payload.get("id"):
        message = payload.get("error") or payload.get("message") or f"HTTP {status}"
        return lost(NAME, "crawl_site", url, str(message)[:400], _kind_for(status), ms=clock.ms())

    job_id = payload["id"]
    for _ in range(CRAWL_MAX_POLLS):
        time.sleep(CRAWL_POLL_SECONDS)
        status, payload = _call(f"/v2/crawl/{job_id}", None, api_key, method="GET")
        if status >= 400:
            return lost(NAME, "crawl_site", url, f"poll failed: HTTP {status}",
                        _kind_for(status), ms=clock.ms())
        if payload.get("status") in ("completed", "failed", "cancelled"):
            break
    else:
        return lost(NAME, "crawl_site", url, "crawl still running after the poll budget",
                    "timeout", ms=clock.ms())

    if payload.get("status") != "completed":
        return lost(NAME, "crawl_site", url, f"crawl {payload.get('status')}", "error", ms=clock.ms())

    pages = payload.get("data") or []
    content = "\n\n---\n\n".join((p.get("markdown") or "") for p in pages)
    # Crawls bill per page actually fetched, so charge the real count, not the cap.
    spent = float(payload.get("creditsUsed") or len(pages) or 1)
    return won(NAME, "crawl_site", url, content=content,
               data={"pages": len(pages), "urls": [p.get("metadata", {}).get("sourceURL", "") for p in pages]},
               cost=spent, ms=clock.ms())
