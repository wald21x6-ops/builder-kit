"""The machine's own Chrome, driven headless by ~/.claude/tools/shot.mjs. Free.

Why a second browser rung next to local_render: Crawl4AI's bundled Chromium is
recognised and 403'd by Facebook (plain, stealth, magic and undetected modes,
2026-08-16 and again 2026-10-08), while the installed Chrome reads the Meta Ad
Library and Facebook page Intro boxes logged out. Same laptop, same exit IP --
so this is NOT covered by the router's "a 403 means skip every browser" rule,
and it is deliberately left out of router.BROWSER_PROVIDERS.

It also runs a caller's JavaScript in the page (`js=`), which no other rung can:
that is how ad cards are read out of a page whose markup is all hashed classes.

Every read goes through the router, so it reaches the cost ledger like any other rung.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from providers.base import Clock, classify_status, lost, won

NAME = "local_chrome"
CAPABILITIES = {"static_html", "rendered_page", "hard_page"}
COST_PER_CALL = {job: 0.0 for job in CAPABILITIES}
RUNS_JS = True  # the router skips rungs without this when the caller passes js=

# The kit ships shot.mjs in <kit>/tools; this file is <kit>/skills/research/scripts/providers/local_chrome.py.
SHOT = Path(__file__).resolve().parents[4] / "tools" / "shot.mjs"
VIEWPORT = "1440x900"

# Sites that hide content from logged-out visitors. If the user signed in once with a spare account
# (tools/browser-login.mjs), pages on these domains are read through that saved profile.
LOGIN_DOMAINS = ("instagram.com", "linkedin.com", "x.com", "twitter.com", "facebook.com", "threads.net",
                 "tiktok.com", "reddit.com", "pinterest.com", "dribbble.com")


def login_profile(url: str):
    """The saved research profile, when the URL is on a login-walled site and the profile exists."""
    from urllib.parse import urlparse
    host = (urlparse(url).hostname or "").lower()
    if not any(host == d or host.endswith("." + d) for d in LOGIN_DOMAINS):
        return None
    config = os.environ.get("CLAUDE_CONFIG_DIR")
    base = Path(config) if config else Path.home() / ".claude"
    profile = base / "builder" / "browser-profile"
    return profile if profile.exists() else None
DEFAULT_WAIT_MS = 3000
TIMEOUT = 150

# What a plain read returns. innerText rather than markdown: it is what a person
# sees, footer included, and it survives pages whose markup is unreadable.
PAGE_JS = "({text: document.body ? document.body.innerText : '', html: document.documentElement.outerHTML})"

# shot.mjs awaits whatever --eval evaluates to, so the caller's snippet is nested
# inside one envelope that also carries the HTTP status -- the only way to tell a
# real 403 from a page that merely rendered nothing.
ENVELOPE = ("(async () => ({status: (performance.getEntriesByType('navigation')[0] || {}).responseStatus || 0, "
            "url: location.href, title: document.title, value: await (%s)}))()")


def available(root=None) -> tuple[bool, str]:
    if not shutil.which("node"):
        return False, "no `node` on PATH"
    if not SHOT.exists():
        return False, f"shot.mjs missing at {SHOT}"
    return True, f"node + {SHOT.name} (the installed Chrome)"


def fetch(job: str, url: str, **opts):
    usable, reason = available()
    if not usable:
        return lost(NAME, job, url, reason, "unsupported")
    if job not in CAPABILITIES:
        return lost(NAME, job, url, f"{NAME} does not do {job}", "unsupported")

    clock = Clock()
    js = opts.get("js")
    wait = int(opts.get("wait_for") or DEFAULT_WAIT_MS)
    # shot.mjs always writes a screenshot; point it somewhere disposable.
    handle, png = tempfile.mkstemp(prefix="scrape-chrome-", suffix=".png")
    os.close(handle)
    try:
        cmd = ["node", str(SHOT), "--url", url, "--size", VIEWPORT, "--wait", str(wait),
               "--out", png, "--eval", ENVELOPE % (js or PAGE_JS)]
        profile = login_profile(url)
        if profile:
            cmd += ["--profile", str(profile)]
        proc = subprocess.run(
            cmd,
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=int(opts.get("timeout") or TIMEOUT),
        )
    except subprocess.TimeoutExpired:
        return lost(NAME, job, url, "chrome timed out", "timeout", ms=clock.ms())
    except (OSError, subprocess.SubprocessError) as exc:
        return lost(NAME, job, url, repr(exc), "provider_error", ms=clock.ms())
    finally:
        try:
            os.unlink(png)
        except OSError:
            pass

    # stdout is the JSON envelope, then shot.mjs's own "wrote ..." lines.
    try:
        page = json.JSONDecoder().raw_decode((proc.stdout or "").lstrip())[0]
    except ValueError:
        tail = ((proc.stdout or "") + (proc.stderr or "")).strip().splitlines()
        return lost(NAME, job, url, (tail[0] if tail else "chrome printed nothing")[:400],
                    "provider_error", ms=clock.ms())
    if not isinstance(page, dict):
        return lost(NAME, job, url, f"page script failed: {str(page)[:300]}",
                    "provider_error", ms=clock.ms())

    status = int(page.get("status") or 0)
    meta = {"status": status, "final_url": page.get("url", ""), "title": page.get("title", "")}
    if status >= 400:
        return lost(NAME, job, url, f"HTTP {status}", classify_status(status), ms=clock.ms(), data=meta)

    value = page.get("value")
    if js:
        content = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
        return won(NAME, job, url, content=content, data={**meta, "value": value}, ms=clock.ms())

    value = value if isinstance(value, dict) else {}
    text = value.get("text") or ""
    if not text.strip():
        return lost(NAME, job, url, "page rendered no text", "empty_or_js", ms=clock.ms(), data=meta)
    if opts.get("html"):
        return won(NAME, job, url, content=value.get("html") or "", data=meta, ms=clock.ms())
    return won(NAME, job, url, content=text, data=meta, ms=clock.ms())
