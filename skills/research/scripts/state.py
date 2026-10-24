"""The four state files in ~/.claude/builder/scrape/, and the rules for reading them.

Skill code lives in ~/.claude/skills/scrape/, skill DATA lives here -- same split
as the mentor skill. Every file is plain JSON that a human can open and edit.

    config.json    job type -> ordered provider ladder
    budget.json    per provider: quota, used, reset date
    domains.json   per domain: what worked, what hard-failed, when
    log.jsonl      one line per provider call -- the credit accounting

Nothing in here is ever eval()'d or exec()'d. A config file is data. If a config
file could run code, a config file could do anything.
"""

from __future__ import annotations

import json
import os
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

CONFIG_NAME = "config.json"
BUDGET_NAME = "budget.json"
DOMAINS_NAME = "domains.json"
LOG_NAME = "log.jsonl"

# How long a hard failure on a domain keeps a provider benched.
DEFAULT_MEMORY_DAYS = 7


def home() -> Path:
    """Where the state lives. Overridable so tests never touch the real files."""
    override = os.environ.get("CLAUDE_SCRAPE_HOME")
    if override:
        return Path(override)
    config = os.environ.get("CLAUDE_CONFIG_DIR")
    base = Path(config) if config else Path.home() / ".claude"
    return base / "builder" / "scrape"


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _parse_iso(value: str) -> datetime | None:
    try:
        parsed = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def first_of_next_month(today: date | None = None) -> str:
    today = today or datetime.now(timezone.utc).date()
    year, month = (today.year + 1, 1) if today.month == 12 else (today.year, today.month + 1)
    return date(year, month, 1).isoformat()


# --------------------------------------------------------------------------
# defaults -- written once, on first run, then owned by the user
# --------------------------------------------------------------------------

def default_config() -> dict:
    return {
        "version": 1,
        # Free first, every time. Escalation only happens because the free rung
        # actually failed and said why -- never because a paid provider is
        # easier to call.
        "routes": {
            "static_html": ["local_static", "local_render", "firecrawl", "scrapegraph"],
            # local_chrome is the installed Chrome: free, and it reads pages
            # (Facebook, Meta Ad Library) that 403 Crawl4AI's bundled Chromium.
            "rendered_page": ["local_render", "local_chrome", "firecrawl", "scrapegraph"],
            "hard_page": ["local_render", "local_chrome", "firecrawl", "scrapegraph"],
            "extract": ["local_render", "firecrawl", "scrapegraph"],
            "crawl_site": ["local_render", "firecrawl"],
            # `websearch` is the agent's own WebSearch tool, not a CLI provider.
            # It stays in the ladder so `status` keeps telling the truth about
            # the intended order; the router reports it as agent-side and moves on.
            # Three scripted rungs behind it, on three separate allowances: on
            # 2026-10-08 firecrawl was the only one and every search died at 0.
            "search": ["websearch", "firecrawl", "apify", "scrapegraph"],
            "listing_bulk": ["apify"],
            # Any Apify actor, named by the caller (`scrape.py apify <actor>`).
            "actor": ["apify"],
        },
        # Options forced on for a job type regardless of which rung answers.
        "job_options": {
            "hard_page": {"stealth": True},
        },
        # Our own addresses. A site that echoes the request User-Agent back into
        # its HTML once made a crawler harvest the sender's own address as a lead.
        # Add your own email addresses and domains here so they are never reported.
        "identity_blocklist": [],
        "identity_domains": [],
        "domain_memory_days": DEFAULT_MEMORY_DAYS,
        # domain -> the provider to try first there, whatever the job. Hand-set.
        "prefer": {},
        "providers": {
            # Apify runs an "actor" you have to name. `actors` maps a short name
            # (or a job type) to an actor id; `actor` is the fallback for
            # listing_bulk. max_usd_per_run caps any run that names no cap of
            # its own, so one mistyped input cannot drain an account.
            "apify": {"actor": "", "actors": {}, "max_usd_per_run": 0.5},
        },
    }


def default_budget() -> dict:
    """Quotas default to each provider's FREE tier.

    This is the safety rail. The router runs unattended, so the thing stopping it
    from spending real money is that these numbers start at the free allowance
    and only a human raises them. `monthly_quota: null` = unlimited (local
    tools), `resets_on: null` = a one-time allowance that never comes back.
    """
    reset = first_of_next_month()
    return {
        "local_static": {"monthly_quota": None, "used": 0, "resets_on": None},
        "local_render": {"monthly_quota": None, "used": 0, "resets_on": None},
        "firecrawl": {"monthly_quota": 1000, "used": 0, "resets_on": reset},
        # Scrapegraph's free tier is a one-time grant, not a monthly refill.
        "scrapegraph": {"monthly_quota": 500, "used": 0, "resets_on": None},
        # Three accounts, each with Apify's free $5/month of compute. The unit
        # is US dollars, and `used` is overwritten with Apify's own figure on
        # every sync -- the old count-one-per-run ledger read 0/15 on 2026-10-10
        # while the accounts had really spent $6.20. Slots with
        # no token in .env are simply never picked, so seeding all three costs
        # nothing and means adding a second key is a .env edit, not a code edit.
        "apify": {"monthly_quota": 15, "used": 0, "resets_on": reset,
                  "accounts": {
                      "1": {"monthly_quota": 5, "used": 0, "resets_on": reset},
                      "2": {"monthly_quota": 5, "used": 0, "resets_on": reset},
                      "3": {"monthly_quota": 5, "used": 0, "resets_on": reset},
                  }},
        "local_chrome": {"monthly_quota": None, "used": 0, "resets_on": None},
    }


# --------------------------------------------------------------------------
# read / write
# --------------------------------------------------------------------------

def _read_json(path: Path, fallback: Any) -> Any:
    if not path.exists():
        return fallback
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        # A corrupt state file must not take the scraper down. Fall back to the
        # defaults and let `doctor` be the thing that complains.
        return fallback


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def ensure_state(root: Path | None = None) -> Path:
    """Create the state directory and its files on first run. Idempotent."""
    root = Path(root) if root else home()
    root.mkdir(parents=True, exist_ok=True)
    if not (root / CONFIG_NAME).exists():
        _write_json(root / CONFIG_NAME, default_config())
    if not (root / BUDGET_NAME).exists():
        _write_json(root / BUDGET_NAME, default_budget())
    if not (root / DOMAINS_NAME).exists():
        _write_json(root / DOMAINS_NAME, {})
    (root / LOG_NAME).touch(exist_ok=True)
    return root


def load_config(root: Path | None = None) -> dict:
    root = Path(root) if root else home()
    config = _read_json(root / CONFIG_NAME, default_config())
    # Merge in any key a newer version of this skill added, so an old config
    # file on disk never silently drops a whole job type.
    base = default_config()
    for key, value in base.items():
        config.setdefault(key, value)
    for job, ladder in base["routes"].items():
        config["routes"].setdefault(job, ladder)
    return config


def save_config(config: dict, root: Path | None = None) -> None:
    _write_json((Path(root) if root else home()) / CONFIG_NAME, config)


def load_budget(root: Path | None = None, today: date | None = None) -> dict:
    """Budget with the month rollover already applied.

    The reset happens on read, not on a timer, because nothing schedules this
    tool -- it only exists while a command is running.
    """
    root = Path(root) if root else home()
    budget = _read_json(root / BUDGET_NAME, default_budget())
    for name, entry in default_budget().items():
        budget.setdefault(name, entry)
    if roll_over(budget, today):
        save_budget(budget, root)
    return budget


def roll_over(budget: dict, today: date | None = None) -> bool:
    """Zero `used` for any provider whose reset date has arrived. True if changed."""
    today = today or datetime.now(timezone.utc).date()
    changed = False

    def refill(entry: dict) -> bool:
        resets_on = entry.get("resets_on")
        if not resets_on:
            return False  # unlimited, or a one-time grant that never refills
        try:
            due = date.fromisoformat(str(resets_on))
        except ValueError:
            return False
        if today < due:
            return False
        entry["used"] = 0
        entry["resets_on"] = first_of_next_month(today)
        return True

    for entry in budget.values():
        changed = refill(entry) or changed
        # Sub-accounts refill on their own dates. Three Apify accounts opened in
        # different months do not reset together, and treating them as one clock
        # would silently ban an account that had already refilled.
        for sub in (entry.get("accounts") or {}).values():
            changed = refill(sub) or changed
    return changed


def save_budget(budget: dict, root: Path | None = None) -> None:
    _write_json((Path(root) if root else home()) / BUDGET_NAME, budget)


def remaining(budget: dict, provider: str) -> float | None:
    """Credits left, or None for unlimited.

    With sub-accounts this is the sum across them, because that is what the
    caller means by "can this provider still do the job" - the router only needs
    to know some account can pay, not which one.
    """
    entry = budget.get(provider) or {}
    accounts = entry.get("accounts") or {}
    if accounts:
        total = 0.0
        for sub in accounts.values():
            quota = sub.get("monthly_quota")
            if quota is None:
                return None
            total += float(quota) - float(sub.get("used", 0))
        return total
    quota = entry.get("monthly_quota")
    if quota is None:
        return None
    return float(quota) - float(entry.get("used", 0))


def can_afford(budget: dict, provider: str, cost: float) -> bool:
    left = remaining(budget, provider)
    return True if left is None else left >= cost


# Below this share of its allowance a paid provider is "nearly out": `status`
# says so, and the router warns before leaning on it.
LOW_WATER = 0.10


def quota_of(budget: dict, provider: str) -> float | None:
    """The whole allowance, summed across sub-accounts. None for unlimited."""
    entry = budget.get(provider) or {}
    accounts = entry.get("accounts") or {}
    quotas = ([sub.get("monthly_quota") for sub in accounts.values()] if accounts
              else [entry.get("monthly_quota")])
    if not quotas or any(q is None for q in quotas):
        return None
    return float(sum(quotas))


def low_credit(budget: dict, provider: str, fraction: float = LOW_WATER) -> tuple[float, float] | None:
    """(left, quota) when a paid provider is under `fraction` of its allowance."""
    quota = quota_of(budget, provider)
    left = remaining(budget, provider)
    if quota is None or left is None or quota <= 0:
        return None
    left = max(left, 0.0)
    return (left, quota) if left < fraction * quota else None


def set_usage(budget: dict, provider: str, used: float, resets_on: str | None = None,
              slot: str | None = None) -> None:
    """Overwrite a counter with the provider's own number. Their ledger beats
    ours: ours only sees calls made through this router, theirs sees them all.
    Does not save -- the caller batches several of these into one write."""
    entry = budget.setdefault(provider, {"monthly_quota": None, "used": 0, "resets_on": None})
    target = entry
    if slot is not None:
        target = entry.setdefault("accounts", {}).setdefault(
            slot, {"monthly_quota": None, "used": 0, "resets_on": None})
    target["used"] = round(float(used), 4)
    if resets_on:
        target["resets_on"] = resets_on
    target["synced_at"] = now_iso()
    if slot is not None:
        subs = entry["accounts"].values()
        entry["used"] = round(sum(float(sub.get("used", 0)) for sub in subs), 4)
        # The headline shows the next refill, whichever account it belongs to.
        entry["resets_on"] = min((str(sub["resets_on"]) for sub in subs if sub.get("resets_on")),
                                 default=entry.get("resets_on"))


def charge(budget: dict, provider: str, cost: float, root: Path | None = None) -> None:
    if cost <= 0:
        return
    entry = budget.setdefault(provider, {"monthly_quota": None, "used": 0, "resets_on": None})
    entry["used"] = float(entry.get("used", 0)) + float(cost)
    save_budget(budget, root)


# --------------------------------------------------------------------------
# sub-accounts: several keys for one provider
# --------------------------------------------------------------------------
# One provider, several logins. Apify gives $5 of free compute per account, so
# three accounts is three times the free tier - but only if the router knows
# which one is exhausted. Each slot keeps its own quota, used and reset date;
# the provider walks them in order and the first that can pay does the work.

def account_ids(budget: dict, provider: str) -> list[str]:
    """Slot ids in a stable order. Empty when the provider has no sub-accounts."""
    accounts = (budget.get(provider) or {}).get("accounts") or {}
    return sorted(accounts, key=lambda k: (len(k), k))


def account_remaining(budget: dict, provider: str, slot: str) -> float | None:
    sub = ((budget.get(provider) or {}).get("accounts") or {}).get(slot) or {}
    quota = sub.get("monthly_quota")
    if quota is None:
        return None
    return float(quota) - float(sub.get("used", 0))


def account_can_afford(budget: dict, provider: str, slot: str, cost: float) -> bool:
    left = account_remaining(budget, provider, slot)
    return True if left is None else left >= cost


def charge_account(budget: dict, provider: str, slot: str, cost: float,
                   root: Path | None = None) -> None:
    """Bill one slot, and mirror it into the provider total so `status` still
    shows one honest headline number without having to know about slots."""
    entry = budget.setdefault(provider, {"monthly_quota": None, "used": 0, "resets_on": None})
    sub = entry.setdefault("accounts", {}).setdefault(
        slot, {"monthly_quota": None, "used": 0, "resets_on": first_of_next_month()})
    if cost > 0:
        sub["used"] = float(sub.get("used", 0)) + float(cost)
        entry["used"] = float(entry.get("used", 0)) + float(cost)
    save_budget(budget, root)


def exhaust_account(budget: dict, provider: str, slot: str,
                    root: Path | None = None) -> None:
    """Mark a slot as spent for this cycle.

    Called when the provider itself says the account is out - their number beats
    ours. Without this the router would keep picking a dead account every run,
    because our local counter can lag behind real usage from other tools.
    """
    entry = budget.setdefault(provider, {"monthly_quota": None, "used": 0, "resets_on": None})
    sub = entry.setdefault("accounts", {}).setdefault(
        slot, {"monthly_quota": 0, "used": 0, "resets_on": first_of_next_month()})
    quota = sub.get("monthly_quota")
    sub["used"] = float(quota) if quota is not None else float(sub.get("used", 0))
    sub["exhausted_at"] = now_iso()
    save_budget(budget, root)


# --------------------------------------------------------------------------
# domain memory
# --------------------------------------------------------------------------

def load_domains(root: Path | None = None) -> dict:
    return _read_json((Path(root) if root else home()) / DOMAINS_NAME, {})


def save_domains(domains: dict, root: Path | None = None) -> None:
    _write_json((Path(root) if root else home()) / DOMAINS_NAME, domains)


def domain_key(url: str) -> str:
    from urllib.parse import urlparse
    parsed = urlparse(url if "://" in url else "https://" + url)
    return parsed.netloc.lower().replace("www.", "") or url.lower()


def record_success(domains: dict, url: str, provider: str) -> None:
    entry = domains.setdefault(domain_key(url), {"failures": {}})
    entry["last_ok"] = provider
    entry["last_ok_ts"] = now_iso()
    # A provider that just worked is no longer benched here.
    entry.get("failures", {}).pop(provider, None)


def record_failure(domains: dict, url: str, provider: str, kind: str) -> None:
    entry = domains.setdefault(domain_key(url), {"failures": {}})
    entry.setdefault("failures", {})[provider] = {"kind": kind, "ts": now_iso()}
    entry["last_error_kind"] = kind
    entry["last_error_provider"] = provider
    entry["last_error_ts"] = now_iso()


def recent_failures(domains: dict, url: str, days: int = DEFAULT_MEMORY_DAYS,
                    now: datetime | None = None) -> dict[str, str]:
    """provider -> error kind, for hard failures inside the memory window."""
    from providers.base import HARD_FAIL_KINDS

    entry = domains.get(domain_key(url)) or {}
    now = now or datetime.now(timezone.utc)
    out: dict[str, str] = {}
    for provider, record in (entry.get("failures") or {}).items():
        kind = record.get("kind", "")
        if kind not in HARD_FAIL_KINDS:
            continue
        stamped = _parse_iso(record.get("ts", ""))
        if stamped and (now - stamped).days >= days:
            continue
        out[provider] = kind
    return out


# --------------------------------------------------------------------------
# log
# --------------------------------------------------------------------------

def append_log(result, root: Path | None = None) -> None:
    """One line per provider call. This is the credit accounting that did not
    exist before -- every spend is on disk before the caller sees the answer."""
    root = Path(root) if root else home()
    root.mkdir(parents=True, exist_ok=True)
    line = {
        "ts": now_iso(),
        "provider": result.provider,
        "job": result.job,
        "url": result.url,
        "cost": result.cost,
        "ok": result.ok,
        "ms": result.ms,
        "error_kind": result.error_kind,
    }
    with (root / LOG_NAME).open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(line, ensure_ascii=False) + "\n")


def read_log(root: Path | None = None, limit: int = 0) -> list[dict]:
    path = (Path(root) if root else home()) / LOG_NAME
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return rows[-limit:] if limit else rows


def load_dotenv(root: Path | None = None) -> dict[str, str]:
    """Read ~/.claude/builder/scrape/.env into a dict. Never printed, never logged."""
    path = (Path(root) if root else home()) / ".env"
    values: dict[str, str] = {}
    if not path.exists():
        return values
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return values
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def api_key(*names: str, root: Path | None = None) -> str:
    """First of these keys found in the environment, then in the .env file."""
    for name in names:
        if os.environ.get(name):
            return os.environ[name]
    dotenv = load_dotenv(root)
    for name in names:
        if dotenv.get(name):
            return dotenv[name]
    return ""
