"""The one shape every provider returns.

Providers disagree about everything else -- transport, auth, cost, what they call
an error -- so the router only ever sees a `Result`. Adding a provider means
filling this dataclass, nothing more.

Contract each provider module must satisfy:

    NAME            str
    CAPABILITIES    set[str]                 -- job types it can serve
    COST_PER_CALL   dict[str, float]         -- credits by job type, 0 = free
    available()     -> (bool, str)           -- usable here? if not, why not
    fetch(job, url, **opts) -> Result

Optional:

    cost_for(job, **opts) -> float           -- when opts change the price
"""

from __future__ import annotations

import time
from dataclasses import asdict, dataclass, field
from typing import Any

# The job vocabulary. Config routes, provider CAPABILITIES and the CLI all speak
# these exact strings -- a typo anywhere else should fail loudly, not silently
# route to nothing.
JOBS = (
    "static_html",
    "rendered_page",
    "hard_page",
    "extract",
    "crawl_site",
    "search",
    "listing_bulk",
    "actor",
)

# A hard failure is one that will still be true tomorrow for the same domain, so
# it is worth remembering. Timeouts and connection resets are NOT here on
# purpose: they are usually the network having a bad minute, and blacklisting a
# provider over one is how a working free path gets abandoned. Nor is
# blocked_429: a rate limit is the provider asking us to slow down for a minute,
# and on 2026-09-27 remembering one benched firecrawl for 20 searches for a week.
HARD_FAIL_KINDS = frozenset({
    "blocked_401",
    "blocked_403",
    "blocked_406",
    "captcha",
    "paywall",
    "no_key",
    "unsupported",
})


@dataclass
class Result:
    """One provider's attempt at one job. Always returned -- never raised."""

    ok: bool
    provider: str
    job: str
    url: str
    content: str = ""
    data: Any = None
    cost: float = 0.0
    ms: int = 0
    error: str = ""
    error_kind: str = ""

    def to_dict(self) -> dict:
        return asdict(self)

    def summary(self) -> str:
        if self.ok:
            return f"{self.provider} ok  {self.ms}ms  cost={self.cost:g}  {len(self.content)} chars"
        return f"{self.provider} FAIL {self.ms}ms  {self.error_kind or 'error'}: {self.error}"


def won(provider: str, job: str, url: str, *, content: str = "", data: Any = None,
        cost: float = 0.0, ms: int = 0) -> Result:
    return Result(ok=True, provider=provider, job=job, url=url,
                  content=content, data=data, cost=cost, ms=ms)


def lost(provider: str, job: str, url: str, error: str, kind: str = "error",
         *, ms: int = 0, cost: float = 0.0, data: Any = None) -> Result:
    return Result(ok=False, provider=provider, job=job, url=url, data=data,
                  cost=cost, ms=ms, error=str(error), error_kind=kind)


def classify_status(code: int) -> str:
    """HTTP status -> error kind, using the same names research_contacts.py used.

    Keeping the strings identical matters: `blocked_403` is the key the domain
    memory looks up to decide that a headless browser is pointless here.
    """
    if code in (401, 403, 406, 429):
        return f"blocked_{code}"
    if code == 402:
        return "paywall"
    if code == 200:
        return "empty_or_js"
    return f"http_{code}"


class Clock:
    """Elapsed milliseconds, without every provider reinventing the two lines."""

    def __init__(self) -> None:
        self.start = time.perf_counter()

    def ms(self) -> int:
        return int((time.perf_counter() - self.start) * 1000)
