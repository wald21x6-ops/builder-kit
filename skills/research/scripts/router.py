"""The router. Every scrape goes through here, and nothing else does budget maths.

Three ideas, in order of importance:

1. **Free first.** The ladder for a job type is ordered cheapest-first in
   config.json. A paid rung is only reached because a free rung failed and said
   why -- never because it was more convenient to call.
2. **The quota is the safety rail.** Budgets default to each provider's free
   tier. A provider that cannot afford the call is skipped, not warned about, so
   an unattended run cannot spend money nobody approved.
3. **Domains are remembered.** The same site, tomorrow, starts with whatever
   worked last time and skips whatever hard-failed. This is where the
   blocked_403 lesson lives -- see ladder().
"""

from __future__ import annotations

import re
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import providers as provider_registry
import state
from providers.base import HARD_FAIL_KINDS, Result, lost

# Jobs whose target is not a URL: a query, or an actor's name. domain_key() of a
# query is the query itself, so remembering it would give every search its own
# bench entry -- which is what 20 rate-limited searches did on 2026-09-27.
QUERY_JOBS = {"search", "actor"}

# A 429 is retried once on the same rung, after the provider's Retry-After when
# it gives one. Capped so a bad hint cannot stall a batch for an hour.
RETRY_429_DEFAULT_S = 10.0
RETRY_429_MAX_S = 60.0

# An IP-level block is not a JavaScript problem. Verified 2026-07-26: a
# WordPress firewall that refuses non-US traffic 403s before serving a byte, and
# a headless browser on the same laptop inherits the same egress IP and the same
# block. So once a domain has 403'd, the browser rung is a guaranteed waste of
# 20 seconds -- jump to a provider with its own exit IP.
#
# local_chrome is NOT listed, on purpose: Facebook 403s Crawl4AI's bundled
# Chromium by its fingerprint, not by IP, and the installed Chrome gets through
# from the same laptop. It benches itself the ordinary way if it is ever 403'd.
NO_BROWSER_AFTER = {"blocked_403", "blocked_401", "blocked_406"}
BROWSER_PROVIDERS = ("local_render",)

# Not a provider module: the agent's own WebSearch tool. Listed in the search
# ladder so `status` shows the intended order, reported honestly here.
AGENT_SIDE = {
    "websearch": "agent-side tool -- call WebSearch directly, it costs no credits",
}

# Providers already warned about in this process, so a 500-call batch says
# "nearly out" once at its start and not 500 times.
_WARNED: set[str] = set()


@dataclass
class Step:
    """One rung, and whether it can run right now."""
    provider: str
    usable: bool
    reason: str
    cost: float


class Router:
    def __init__(self, root: Path | None = None, loader=None):
        self.root = state.ensure_state(root)
        # Injectable so tests can stub providers and never touch the network.
        self.loader = loader or provider_registry.load
        self.sleep = time.sleep  # swapped in tests so a 429 retry does not wait
        self.warn = lambda message: print(message, file=sys.stderr)
        self.config = state.load_config(self.root)
        self.budget = state.load_budget(self.root)
        self.domains = state.load_domains(self.root)

    # ------------------------------------------------------------------
    # ordering
    # ------------------------------------------------------------------

    def ladder(self, job: str, url: str = "") -> list[str]:
        """The provider order for this job on this domain."""
        order = list(self.config["routes"].get(job, []))
        if not url or job in QUERY_JOBS:
            return order

        days = int(self.config.get("domain_memory_days", state.DEFAULT_MEMORY_DAYS))
        failures = state.recent_failures(self.domains, url, days)

        # A rung that hard-failed on this domain recently is benched. Soft
        # failures (timeouts, resets) are not remembered -- they are usually the
        # network having a bad minute, and benching on one throws away a free path.
        order = [name for name in order if name not in failures]

        if any(kind in NO_BROWSER_AFTER for kind in failures.values()):
            order = [name for name in order if name not in BROWSER_PROVIDERS]

        entry = self.domains.get(state.domain_key(url)) or {}
        last_ok = entry.get("last_ok")
        if last_ok in order:
            order.remove(last_ok)
            order.insert(0, last_ok)

        # A standing preference, config.json -> "prefer": {domain: provider}.
        # It outranks last_ok and is added even when the job's own route does
        # not list it -- so facebook.com goes to the installed Chrome whatever
        # --job the caller guessed. A recent hard failure still benches it;
        # plan() still checks it can do the job. It lives in config.json and
        # not domains.json because every running batch rewrites domains.json
        # from its own memory: a hand edit there lasted 40 seconds on 2026-10-10.
        prefer = (self.config.get("prefer") or {}).get(state.domain_key(url))
        if prefer and prefer not in failures:
            if prefer in order:
                order.remove(prefer)
            order.insert(0, prefer)
        return order

    def cost_of(self, name: str, job: str, opts: dict) -> float:
        module = self.loader(name)
        if module is None:
            return 0.0
        pricer = getattr(module, "cost_for", None)
        if callable(pricer):
            try:
                return float(pricer(job, **opts))
            except TypeError:
                pass
        return float(getattr(module, "COST_PER_CALL", {}).get(job, 0.0))

    def plan(self, job: str, url: str = "", **opts) -> list[Step]:
        """Every rung with a verdict, in order. Read-only -- makes no calls."""
        opts = self.options(job, opts)
        steps: list[Step] = []
        for name in self.ladder(job, url):
            if name in AGENT_SIDE:
                steps.append(Step(name, False, AGENT_SIDE[name], 0.0))
                continue
            module = self.loader(name)
            if module is None:
                steps.append(Step(name, False, "no provider module by that name", 0.0))
                continue
            if job not in getattr(module, "CAPABILITIES", set()):
                steps.append(Step(name, False, f"does not do {job}", 0.0))
                continue
            if opts.get("js") and not getattr(module, "RUNS_JS", False):
                # A rung that ignores the snippet would "succeed" with the wrong answer.
                steps.append(Step(name, False, "cannot run a JS snippet in the page", 0.0))
                continue
            usable, reason = _available(module, self.root)
            cost = self.cost_of(name, job, opts)
            if not usable:
                steps.append(Step(name, False, reason, cost))
                continue
            if not state.can_afford(self.budget, name, cost):
                left = state.remaining(self.budget, name)
                steps.append(Step(name, False, f"quota reached ({left:g} left, needs {cost:g})", cost))
                continue
            steps.append(Step(name, True, reason, cost))
        return steps

    def options(self, job: str, opts: dict) -> dict:
        """Caller options on top of the job's forced defaults (hard_page -> stealth)."""
        merged = dict(self.config.get("job_options", {}).get(job, {}))
        merged.update({k: v for k, v in opts.items() if v is not None})
        return merged

    # ------------------------------------------------------------------
    # budget truth and warnings
    # ------------------------------------------------------------------

    def sync(self) -> dict[str, bool]:
        """Ask every paid provider for its real balance and write it to the
        ledger. provider -> whether it answered. A few small free requests."""
        outcome: dict[str, bool] = {}
        for name in provider_registry.KNOWN:
            syncer = getattr(self.loader(name), "sync_budget", None)
            if not callable(syncer):
                continue
            try:
                outcome[name] = bool(syncer(self.root))
            except Exception:  # noqa: BLE001 -- a balance check must never stop a scrape
                outcome[name] = False
        self.budget = state.load_budget(self.root)
        return outcome

    def preflight(self, job: str, count: int, url: str = "", **opts) -> tuple[bool, list[str]]:
        """Will a batch of `count` calls of this job finish? Read-only.

        Returns (covered, notes). Call it at the top of any batch and stop on
        False: the failure this exists for is a run that starts with too few
        credits and dies half way (four city audits, then 2026-10-08). Notes on
        a covered batch name the fallbacks that would not last if needed.
        """
        steps = self.plan(job, url, **opts)
        if not any(step.usable for step in steps):
            why = "; ".join(f"{s.provider}: {s.reason}" for s in steps) or f"no ladder for job {job!r}"
            return False, [f"nothing can run {job} right now -- {why}"]

        free = [s.provider for s in steps if s.usable and s.cost <= 0]
        notes: list[str] = []
        capacity = 0
        for step in steps:
            if step.cost <= 0 or step.provider in AGENT_SIDE:
                continue
            left = max(state.remaining(self.budget, step.provider) or 0.0, 0.0)
            covers = int(left // step.cost) if step.usable else 0
            capacity += covers
            if covers < count:
                why = "" if step.usable else f" ({step.reason})"
                notes.append(f"{step.provider}: covers {covers} of {count} calls "
                             f"({left:g} left, {step.cost:g} each){why}")
            elif state.low_credit(self.budget, step.provider):
                notes.append(f"{step.provider}: under {state.LOW_WATER:.0%} of its allowance ({left:g} left)")

        if free:
            return True, notes
        if capacity < count:
            notes.insert(0, f"NO free rung for {job}: the paid rungs together cover {capacity} of "
                            f"{count} calls -- this batch stops at call {capacity + 1}")
            return False, notes
        return True, notes

    def _warn_if_low(self, step: Step) -> None:
        if step.cost <= 0 or step.provider in _WARNED:
            return
        low = state.low_credit(self.budget, step.provider)
        if low:
            _WARNED.add(step.provider)
            self.warn(f"scrape: WARNING {step.provider} is nearly out -- {low[0]:g} of {low[1]:g} left. "
                      f"`scrape.py plan <target> --count N` shows how far a batch will get.")

    # ------------------------------------------------------------------
    # running
    # ------------------------------------------------------------------

    def run(self, job: str, url: str, **opts) -> tuple[Result, list[Result]]:
        """Walk the ladder until one rung wins. Returns (final, every attempt)."""
        merged = self.options(job, opts)
        merged["state_root"] = self.root
        steps = self.plan(job, url, **opts)
        usable = [step for step in steps if step.usable]

        if not usable:
            why = "; ".join(f"{s.provider}: {s.reason}" for s in steps) or f"no ladder for job {job!r}"
            return lost("router", job, url, why, "no_provider"), []

        remember = job not in QUERY_JOBS
        attempts: list[Result] = []
        for step in usable:
            module = self.loader(step.provider)
            self._warn_if_low(step)
            for attempt in range(2):
                try:
                    result = module.fetch(job, url, **merged)
                except Exception as exc:  # noqa: BLE001 -- a provider crash is one bad rung, not a dead router
                    result = lost(step.provider, job, url, f"{type(exc).__name__}: {exc}", "provider_error")

                # Log before anything else: the spend is on disk before the caller
                # sees the answer, which is the whole point of the accounting.
                state.append_log(result, self.root)
                attempts.append(result)

                if result.error_kind != "blocked_429" or attempt:
                    break
                self.sleep(_retry_after(result))

            if getattr(module, "SELF_ACCOUNTING", False):
                # Multi-account providers bill the right account themselves, on
                # disk. Charging again here would double-count, and saving this
                # router's older copy would wipe the per-account counters -- so
                # take theirs instead.
                self.budget = state.load_budget(self.root)

            if result.ok:
                # Only successful work is charged. Providers do not bill failed
                # fetches, and charging for them would shrink the free tier every
                # time somebody else's site was down.
                # Both files are re-read just before they are written. Two
                # batches often run at once, and each used to save the copy it
                # loaded at start-up over whatever the other had written since.
                if not getattr(module, "SELF_ACCOUNTING", False) and result.cost > 0:
                    self.budget = state.load_budget(self.root)
                    state.charge(self.budget, step.provider, result.cost, self.root)
                if remember:
                    self.domains = state.load_domains(self.root)
                    state.record_success(self.domains, url, step.provider)
                    state.save_domains(self.domains, self.root)
                return result, attempts

            if remember and result.error_kind in HARD_FAIL_KINDS:
                self.domains = state.load_domains(self.root)
                state.record_failure(self.domains, url, step.provider, result.error_kind)
                state.save_domains(self.domains, self.root)

        return attempts[-1], attempts


def _retry_after(result: Result) -> float:
    """Seconds to wait before retrying a 429: the provider's Retry-After, else a
    "retry after 23s" in its message, else the default -- never over the cap."""
    hint = result.data.get("retry_after") if isinstance(result.data, dict) else None
    if hint is None:
        found = re.search(r"retry after (\d+(?:\.\d+)?)\s*s", result.error, re.IGNORECASE)
        hint = found.group(1) if found else None
    try:
        wait = float(hint) if hint is not None else RETRY_429_DEFAULT_S
    except (TypeError, ValueError):
        wait = RETRY_429_DEFAULT_S  # an HTTP-date Retry-After; not worth parsing
    return max(0.0, min(wait, RETRY_429_MAX_S))


def _available(module, root) -> tuple[bool, str]:
    """Call available(), whether or not the provider takes a state root."""
    try:
        return module.available(root)
    except TypeError:
        return module.available()


def resolve_job(kind: str, extract: bool = False) -> str:
    """CLI words -> job types. `auto` starts at the cheapest rung that can work."""
    if extract:
        return "extract"
    return {
        "auto": "static_html",
        "static": "static_html",
        "rendered": "rendered_page",
        "hard": "hard_page",
        "crawl": "crawl_site",
        "listing": "listing_bulk",
    }.get(kind, kind)
