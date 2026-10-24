"""Apify: run ANY actor on the free monthly credit of up to three accounts.

Apify does not scrape a URL, it runs an "actor" -- someone else's scraper, named
by id. Until 2026-10-10 this module could only reach one of them (Google Maps,
job `listing_bulk`); the accounts could run thousands. Three jobs now:

    listing_bulk   the Google Maps actor, as before
    actor          whatever actor the caller names -- `scrape.py apify <actor>`
    search         a Google search through the actor filed under actors.search

Name an actor by its short name in ~/.claude/builder/scrape/config.json, or by its full
id (`user/name` or `user~name`) with no config edit at all:

    "providers": {"apify": {"actor": "compass~crawler-google-places",
                            "max_usd_per_run": 0.5,
                            "actors": {"listing_bulk": "compass~crawler-google-places",
                                       "search": "apify~google-search-scraper",
                                       "facebook_ads": "curious_coder~facebook-ads-library-scraper"}}}

MONEY. The unit is US dollars. Every account's `used` is overwritten with
Apify's own month-to-date figure before and after each run, because a local
count cannot see runs started from the Apify console or another tool: on
2026-10-10 the old one-per-run ledger read "0 of 15 used" while the three
accounts had really spent $6.20. Every `actor` and `search` run is started with
a hard cap (maxTotalChargeUsd), so a mistyped input cannot drain an account.

Tokens: APIFY_TOKEN, APIFY_TOKEN_2, APIFY_TOKEN_3 in the environment or
~/.claude/builder/scrape/.env. Sent as a Bearer header, never in the URL.
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta

import state
from providers.base import Clock, lost, won

NAME = "apify"
CAPABILITIES = {"listing_bulk", "actor", "search"}
SELF_ACCOUNTING = True  # bills per account itself; the router must not charge again

# USD estimates, for `plan` and the low-credit warning. The real spend is read
# back from Apify after the run. A Google search page is $0.0045 + a start fee.
COST_PER_CALL = {"listing_bulk": 1.0, "actor": 0.5, "search": 0.005}

# The cap for a run that names none. Also what an account must have left to be
# picked -- several store actors refuse a cap under $0.50, so an account below
# that is treated as spent for the cycle.
DEFAULT_CAP_USD = 0.5

BASE = "https://api.apify.com/v2"
TIMEOUT = 600          # a whole run, start to dataset
POLL_SECONDS = 60      # Apify holds a waitForFinish request open this long, at most
HTTP_TIMEOUT = 90


# Three Apify accounts is three times the free $5/month of compute - but only if
# the router knows which one is spent. Slot "1" is the plain APIFY_TOKEN so a
# single-account setup keeps working untouched; 2 and 3 are optional.
SLOTS = (("1", ("APIFY_TOKEN", "APIFY_API_TOKEN")),
         ("2", ("APIFY_TOKEN_2", "APIFY_API_TOKEN_2")),
         ("3", ("APIFY_TOKEN_3", "APIFY_API_TOKEN_3")))

# Apify says "you are out" with these. Their answer beats our local counter,
# which can lag whenever the account is also used outside this router.
OUT_OF_CREDIT = (402, 403)
OUT_OF_CREDIT_WORDS = ("usage limit", "monthly usage", "exceeded", "insufficient",
                       "credit", "quota", "not enough")


def accounts(root=None) -> list[tuple[str, str]]:
    """Every (slot, token) that is actually configured, in slot order."""
    out = []
    for slot, names in SLOTS:
        found = state.api_key(*names, root=root)
        if found:
            out.append((slot, found))
    return out


def _is_out_of_credit(code: int, body: str) -> bool:
    if code not in OUT_OF_CREDIT:
        return False
    low = (body or "").lower()
    return any(word in low for word in OUT_OF_CREDIT_WORDS)


# --------------------------------------------------------------------------
# which actor
# --------------------------------------------------------------------------

def _config(root=None) -> dict:
    return state.load_config(root).get("providers", {}).get("apify", {}) or {}


def known_actors(root=None) -> dict[str, str]:
    """short name -> actor id, straight from config.json."""
    return dict(_config(root).get("actors") or {})


def resolve_actor(name: str, root=None) -> str:
    """A short name from config, or a full id. Apify's API spells ids user~name."""
    if not name:
        return ""
    return str(known_actors(root).get(name, name)).replace("/", "~")


def actor_for(job: str, root=None) -> str:
    config = _config(root)
    return (config.get("actors", {}) or {}).get(job) or (config.get("actor", "") if job == "listing_bulk" else "")


def default_cap(root=None) -> float:
    return float(_config(root).get("max_usd_per_run") or DEFAULT_CAP_USD)


def cost_for(job: str, **opts) -> float:
    if opts.get("max_usd"):
        return float(opts["max_usd"])
    return COST_PER_CALL.get(job, DEFAULT_CAP_USD)


def available(root=None) -> tuple[bool, str]:
    found = accounts(root)
    if not found:
        return False, "no APIFY_TOKEN in env or ~/.claude/builder/scrape/.env"
    if not known_actors(root) and not actor_for("listing_bulk", root):
        return False, "no actor configured (config.json -> providers.apify.actors)"

    budget = state.load_budget(root)
    floor = default_cap(root)
    live = [slot for slot, _ in found if state.account_can_afford(budget, NAME, slot, floor)]
    if not live:
        return False, f"all {len(found)} account(s) out of budget this cycle (under ${floor:g} each)"
    word = "account" if len(found) == 1 else "accounts"
    return True, f"{len(found)} {word} configured, {len(live)} with budget (slots {', '.join(live)})"


# --------------------------------------------------------------------------
# talking to Apify
# --------------------------------------------------------------------------

def _api(method: str, path: str, api_token: str, body: dict | None = None,
         timeout: int = HTTP_TIMEOUT):
    """One request. Returns (status, parsed JSON or None, error text); status -1
    when the request never got an HTTP answer."""
    request = urllib.request.Request(
        f"{BASE}{path}", method=method,
        data=json.dumps(body).encode("utf-8") if body is not None else None,
        headers={"Authorization": f"Bearer {api_token}", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, json.loads(response.read().decode("utf-8") or "null"), ""
    except urllib.error.HTTPError as exc:
        return exc.code, None, exc.read().decode("utf-8", "replace")[:400] or str(exc)
    except (urllib.error.URLError, json.JSONDecodeError, OSError) as exc:
        return -1, None, repr(exc)


def _limits(api_token: str) -> dict | None:
    """This account's month-to-date spend, straight from Apify. None if unreachable."""
    code, payload, _ = _api("GET", "/users/me/limits", api_token, timeout=20)
    data = (payload or {}).get("data") if code == 200 else None
    if not isinstance(data, dict):
        return None
    cycle = data.get("monthlyUsageCycle") or {}
    try:
        resets_on = (datetime.fromisoformat(cycle["endAt"]) + timedelta(days=1)).date().isoformat()
    except (KeyError, TypeError, ValueError):
        resets_on = None
    return {"used": float((data.get("current") or {}).get("monthlyUsageUsd") or 0.0),
            "cycle_start": cycle.get("startAt") or "", "resets_on": resets_on}


def sync_budget(root=None) -> bool:
    """Overwrite each account's counter with Apify's own. True if any answered."""
    budget = state.load_budget(root)
    synced = False
    for slot, api_token in accounts(root):
        live = _limits(api_token)
        if live is None:
            continue
        sub = ((budget.get(NAME) or {}).get("accounts") or {}).get(slot) or {}
        used = live["used"]
        # An account Apify refused this cycle stays benched until its cycle
        # turns over: its limit can sit below the $5 this ledger assumes.
        if sub.get("exhausted_at"):
            if str(sub["exhausted_at"]) >= live["cycle_start"] and sub.get("monthly_quota") is not None:
                used = max(used, float(sub["monthly_quota"]))
            else:
                sub.pop("exhausted_at", None)
        state.set_usage(budget, NAME, used, resets_on=live["resets_on"], slot=slot)
        synced = True
    if synced:
        state.save_budget(budget, root)
    return synced


def _run_usd(run: dict) -> float:
    """What a run cost. Pay-per-event actors settle `usageTotalUsd` some seconds
    after they finish (a $0.0045 search read back as $0.0001 on 2026-10-10), so
    the charged events are priced here from the run's own price list as well."""
    events = ((run.get("pricingInfo") or {}).get("pricingPerEvent") or {}).get("actorChargeEvents") or {}
    priced = 0.0
    for name, count in (run.get("chargedEventCounts") or {}).items():
        event = events.get(name) or {}
        price = event.get("eventPriceUsd")
        if price is None:  # tiered by plan; these accounts are on the free one
            price = ((event.get("eventTieredPricingUsd") or {}).get("FREE") or {}).get("tieredEventPriceUsd")
        priced += float(count or 0) * float(price or 0)
    return max(priced, float(run.get("usageTotalUsd") or 0.0))


def _run_once(actor: str, api_token: str, payload: dict,
              max_usd: float | None = None, max_items: int | None = None):
    """Start a run on one account, wait for it, read its dataset.

    Returns (items, error_code, error_body, usd). error_code 0 is success, an
    HTTP status means Apify refused the request, -1 means the run started and
    did not succeed. usd is the run's own price (see _run_usd); the ledger
    itself is overwritten with the account-level figure on every sync.
    """
    query: dict = {"waitForFinish": POLL_SECONDS}
    if max_usd:
        query["maxTotalChargeUsd"] = max_usd
    if max_items:
        query["maxItems"] = int(max_items)
    code, body, error = _api(
        "POST", f"/acts/{urllib.parse.quote(actor, safe='')}/runs?{urllib.parse.urlencode(query)}",
        api_token, payload)
    if code >= 400 or code < 0 or not isinstance(body, dict):
        return None, code if code else -1, error or "unexpected response", 0.0
    run = body.get("data") or {}

    deadline = time.monotonic() + TIMEOUT
    while run.get("status") in ("READY", "RUNNING"):
        if time.monotonic() > deadline:
            # A run nobody is waiting for keeps billing. Stop it.
            _api("POST", f"/actor-runs/{run.get('id')}/abort", api_token)
            return (None, -1, f"run {run.get('id')} still going after {TIMEOUT}s -- aborted so it stops spending",
                    _run_usd(run))
        code, body, error = _api("GET", f"/actor-runs/{run.get('id')}?waitForFinish={POLL_SECONDS}", api_token)
        if code != 200 or not isinstance(body, dict):
            return None, -1, f"lost track of run {run.get('id')}: {error}", _run_usd(run)
        run = body.get("data") or {}

    usd = _run_usd(run)
    if run.get("status") != "SUCCEEDED":
        return None, -1, f"run {run.get('status')}: {run.get('statusMessage') or 'no message'}", usd
    code, items, error = _api("GET", f"/datasets/{run.get('defaultDatasetId')}/items?clean=true&format=json",
                              api_token)
    if code != 200 or not isinstance(items, list):
        return None, -1, f"run succeeded but its dataset would not read: {error}", usd
    return items, 0, "", usd


# --------------------------------------------------------------------------
# the job
# --------------------------------------------------------------------------

def _input_for(job: str, url: str, opts: dict) -> dict:
    # The actor's input is its own business -- pass whatever the caller gave us
    # and let the actor validate it, rather than pretending to know its schema.
    if opts.get("input"):
        return opts["input"]
    if job == "search":
        return {"queries": url, "maxPagesPerQuery": 1}
    return {"startUrls": [{"url": url}], "maxItems": int(opts.get("max") or 50)}


def _search_rows(items: list, limit: int) -> list[dict]:
    """The Google actor's pages -> the row shape firecrawl's search returns."""
    rows = []
    for page in items:
        for hit in (page.get("organicResults") or []) if isinstance(page, dict) else []:
            rows.append({"url": hit.get("url", ""), "title": hit.get("title", ""),
                         "description": hit.get("description", ""), "position": hit.get("position")})
    return rows[:limit]


def fetch(job: str, url: str, **opts):
    """Walk the accounts until one pays for the run.

    Order is slot order, skipping any slot that cannot cover the run's cap. If
    Apify itself reports the account is out mid-call, that slot is marked
    exhausted and the next one is tried immediately - the run still happens, and
    the dead account stops being picked on later runs too.
    """
    root = opts.get("state_root")
    slots = accounts(root)
    if not slots:
        return lost(NAME, job, url, "no APIFY_TOKEN", "no_key")
    if job not in CAPABILITIES:
        return lost(NAME, job, url, f"{NAME} does not do {job}", "unsupported")
    actor = resolve_actor(opts.get("actor") or "", root) or actor_for(job, root)
    if not actor:
        names = ", ".join(sorted(known_actors(root))) or "none yet"
        return lost(NAME, job, url, f"no apify actor named for {job} (config.json has: {names})", "unsupported")

    clock = Clock()
    # What a slot must have left. listing_bulk keeps its old uncapped behaviour
    # unless the caller names a cap; everything else is capped on Apify's side.
    need = float(opts.get("max_usd") or (COST_PER_CALL["listing_bulk"] if job == "listing_bulk" else default_cap(root)))
    cap = float(opts["max_usd"]) if opts.get("max_usd") else (None if job == "listing_bulk" else need)
    payload = _input_for(job, url, opts)

    sync_budget(root)  # their numbers, before deciding who can pay
    budget = state.load_budget(root)
    tried: list[str] = []
    last_error = f"no account has ${need:g} left for this run"
    last_kind = "quota"

    for slot, api_token in slots:
        if not state.account_can_afford(budget, NAME, slot, need):
            tried.append(f"{slot}:no-budget")
            continue

        items, code, body, usd = _run_once(actor, api_token, payload, max_usd=cap,
                                           max_items=opts.get("max_items"))
        synced = sync_budget(root)
        budget = state.load_budget(root)
        # The run's own price, not the account's before/after difference: the
        # account figure lags, and other tools spend on these accounts too.
        spent = round(usd, 4)

        if code == 0:
            if not synced:
                # Apify would not report the balance, so fall back to our own count.
                state.charge_account(budget, NAME, slot, spent or need, root)
            meta = {"count": len(items), "actor": actor, "account": slot, "usd": spent,
                    "accounts_tried": tried + [slot]}
            if job == "search":
                rows = _search_rows(items, int(opts.get("limit") or opts.get("n") or 10))
                if not rows:
                    return lost(NAME, job, url, "search returned no results", "empty_or_js",
                                ms=clock.ms(), cost=spent, data=meta)
                return won(NAME, job, url, content=json.dumps(rows, ensure_ascii=False),
                           data=rows, cost=spent, ms=clock.ms())
            return won(NAME, job, url,
                       content=json.dumps(items, ensure_ascii=False)[:200000],
                       data={"items": items, **meta}, cost=spent, ms=clock.ms())

        if _is_out_of_credit(code, body):
            # Their ledger beats ours. Bench this slot and keep going.
            state.exhaust_account(budget, NAME, slot, root)
            budget = state.load_budget(root)
            tried.append(f"{slot}:out-of-credit")
            last_error, last_kind = body, "quota"
            continue

        if code == 401:
            tried.append(f"{slot}:bad-token")
            last_error, last_kind = body, "no_key"
            continue

        # A real failure (bad actor input, actor crash, network). Rotating would
        # just repeat it on another account and bill twice, so stop here.
        tried.append(f"{slot}:http_{code}" if code > 0 else f"{slot}:run-failed")
        return lost(NAME, job, url, body, f"http_{code}" if code > 0 else "provider_error",
                    ms=clock.ms(), cost=spent, data={"accounts_tried": tried, "actor": actor})

    return lost(NAME, job, url, f"{last_error} (tried {', '.join(tried) or 'nothing'})",
                last_kind, ms=clock.ms(), data={"accounts_tried": tried})
