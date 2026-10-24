"""ScrapeGraphAI v2 over plain urllib. Paid; the last rung on most ladders.

Written against the v2 reference at docs.scrapegraphai.com/api-reference, read
on 2026-10-10. The v1 host (api.scrapegraphai.com/v1, `smartscraper`,
`markdownify`, `searchscraper`) is deprecated -- which is why this module sat
unimplemented for two months rather than post a key to a remembered URL.

Endpoints used:
    POST /api/scrape     one page -> markdown            1 credit, +5 with stealth
    POST /api/extract    one page -> JSON from a prompt  5 credits, +5 with stealth
    POST /api/search     web search, pages inline        2 credits per result
    GET  /api/credits    balance; costs nothing

Failed requests are not charged (their docs), so nothing is charged here either.
Key: SGAI_API_KEY in the environment, or in ~/.claude/builder/scrape/.env.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request

import state
from providers.base import Clock, lost, won

NAME = "scrapegraph"
CAPABILITIES = {"static_html", "rendered_page", "hard_page", "extract", "search"}
COST_PER_CALL = {
    "static_html": 1.0,
    "rendered_page": 1.0,
    "hard_page": 6.0,    # hard_page IS the stealth job
    "extract": 5.0,
    "search": 10.0,      # 2 per result at SEARCH_MAX; see cost_for()
}
STEALTH_EXTRA = 5.0
SEARCH_PER_RESULT = 2.0
# Every search result is billed AND fetched, so ten results is twenty credits
# out of a 500 one-time grant. Five is plenty for a rung of last resort.
SEARCH_MAX = 5

BASE = "https://v2-api.scrapegraphai.com/api"
TIMEOUT = 120


def key(root=None) -> str:
    return state.api_key("SGAI_API_KEY", "SCRAPEGRAPH_API_KEY", root=root)


def available(root=None) -> tuple[bool, str]:
    if not key(root):
        return False, "no SGAI_API_KEY in env or ~/.claude/builder/scrape/.env"
    return True, "API key present"


def _results_wanted(opts: dict) -> int:
    return max(1, min(int(opts.get("limit") or opts.get("n") or SEARCH_MAX), SEARCH_MAX))


def cost_for(job: str, **opts) -> float:
    if job == "search":
        return SEARCH_PER_RESULT * _results_wanted(opts)
    base = COST_PER_CALL.get(job, 1.0)
    if opts.get("stealth") and job != "hard_page":
        return base + STEALTH_EXTRA
    return base


def _call(path: str, body: dict | None, api_key: str) -> tuple[int, dict]:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    request = urllib.request.Request(
        f"{BASE}{path}", data=data, method="POST" if body is not None else "GET",
        headers={"SGAI-APIKEY": api_key, "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            payload = json.loads(response.read().decode("utf-8") or "{}")
            return response.status, payload if isinstance(payload, dict) else {"error": "unexpected response shape"}
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", "replace")
        try:
            payload = json.loads(raw or "{}")
        except json.JSONDecodeError:
            payload = {"error": raw[:400]}
        if not isinstance(payload, dict):
            payload = {"error": str(payload)[:400]}
        if exc.headers.get("Retry-After"):
            payload["retry_after"] = exc.headers.get("Retry-After")
        return exc.code, payload
    except (urllib.error.URLError, json.JSONDecodeError, OSError) as exc:
        return -1, {"error": repr(exc)}


def _kind_for(status: int) -> str:
    # Here 401/403 are about OUR key, not the target site (their error table),
    # so they must not read as blocked_403 and bench every browser rung.
    if status in (401, 403):
        return "no_key"
    if status == 402:
        return "quota"
    if status == 429:
        return "blocked_429"
    return f"http_{status}" if status > 0 else "provider_error"


def _message(payload: dict, status: int) -> str:
    error = payload.get("error")
    if isinstance(error, dict):
        error = error.get("message") or error.get("type")
    return str(error or payload.get("message") or f"HTTP {status}")[:400]


def _fetch_config(job: str, opts: dict) -> dict:
    # mode is always named. Left on "auto" their pricing lists a worst case of
    # +9 credits, and a ledger needs the price known before the call is made.
    config: dict = {"mode": "fast" if job == "static_html" else "js"}
    if opts.get("stealth") or job == "hard_page":
        config["stealth"] = True
    if opts.get("wait_for"):
        config["wait"] = max(0, min(int(opts["wait_for"]), 30000))
    return config


def sync_budget(root=None) -> bool:
    """Replace the ledger's counter with ScrapeGraph's own. True when it answered."""
    api_key = key(root)
    if not api_key:
        return False
    status, payload = _call("/credits", None, api_key)
    if status != 200 or payload.get("remaining") is None:
        return False
    budget = state.load_budget(root)
    quota = float((budget.get(NAME) or {}).get("monthly_quota") or 0)
    state.set_usage(budget, NAME, max(quota - float(payload["remaining"]), 0.0))
    state.save_budget(budget, root)
    return True


def fetch(job: str, url: str, **opts):
    api_key = key(opts.get("state_root"))
    if not api_key:
        return lost(NAME, job, url, "no SGAI_API_KEY", "no_key")
    if job not in CAPABILITIES:
        return lost(NAME, job, url, f"{NAME} does not do {job}", "unsupported")

    clock = Clock()
    price = cost_for(job, **opts)
    schema = opts.get("schema") if isinstance(opts.get("schema"), dict) else None
    extracting = job == "extract" or bool(schema)

    if job == "search":
        status, payload = _call("/search", {"query": url, "numResults": _results_wanted(opts)}, api_key)
    elif extracting:
        body: dict = {"url": url, "fetchConfig": _fetch_config(job, opts),
                      "prompt": (schema or {}).get("prompt") or "Extract the fields described by the schema."}
        # Same three shapes firecrawl accepts: {prompt}, {prompt, schema}, or a bare schema.
        if schema and schema.get("schema"):
            body["schema"] = schema["schema"]
        elif schema and "prompt" not in schema:
            body["schema"] = schema
        status, payload = _call("/extract", body, api_key)
    else:
        status, payload = _call("/scrape", {"url": url, "formats": [{"type": "markdown"}],
                                            "fetchConfig": _fetch_config(job, opts)}, api_key)

    if status != 200:
        hint = {"retry_after": payload["retry_after"]} if payload.get("retry_after") else None
        return lost(NAME, job, url, _message(payload, status), _kind_for(status), ms=clock.ms(), data=hint)

    if job == "search":
        # Same row shape as firecrawl's search, so a caller never cares which rung answered.
        rows = [{"url": row.get("url", ""), "title": row.get("title", ""),
                 "description": (row.get("content") or "")[:300], "content": row.get("content") or ""}
                for row in payload.get("results") or []]
        if not rows:
            return lost(NAME, job, url, "search returned no results", "empty_or_js", ms=clock.ms())
        return won(NAME, job, url, content=json.dumps(rows, ensure_ascii=False)[:200000],
                   data=rows, cost=SEARCH_PER_RESULT * len(rows), ms=clock.ms())

    if extracting:
        extracted = payload.get("json")
        return won(NAME, job, url, content=json.dumps(extracted, ensure_ascii=False),
                   data={"extracted": extracted, "metadata": payload.get("metadata")},
                   cost=price, ms=clock.ms())

    pieces = ((payload.get("results") or {}).get("markdown") or {}).get("data") or []
    content = "\n\n".join(piece for piece in pieces if isinstance(piece, str))
    if not content.strip():
        return lost(NAME, job, url, "scrape returned no markdown", "empty_or_js", ms=clock.ms())
    return won(NAME, job, url, content=content,
               data={"extracted": None, "metadata": payload.get("metadata")},
               cost=price, ms=clock.ms())
