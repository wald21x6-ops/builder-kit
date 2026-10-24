"""Plain HTTP + BeautifulSoup. Free, fast, and right about 70% of the web.

Ported from lead-gen/research_contacts.py, which was the only crawler in the
codebase that cost nothing. The page-budget (5), the error classification, the
email filters and the contact-path guessing are all carried over unchanged --
they were tuned against ~700 real clinic sites and every value in here is the
answer to something that went wrong once.

Two things changed in the port:

1. The identity blocklist (see IDENTITY_EMAILS). This is the fix for a real bug.
2. `requests`/`bs4` missing is an unavailable provider, not an ImportError. The
   router runs on the system interpreter, which is not guaranteed to have them.
"""

from __future__ import annotations

import re
from urllib.parse import urljoin, urlparse

import state
from providers.base import Clock, classify_status, lost, won

try:
    import requests
    from bs4 import BeautifulSoup
    _IMPORT_ERROR = ""
except ImportError as exc:  # pragma: no cover -- depends on the machine
    requests = None  # type: ignore[assignment]
    BeautifulSoup = None  # type: ignore[assignment]
    _IMPORT_ERROR = str(exc)

NAME = "local_static"
CAPABILITIES = {"static_html"}
COST_PER_CALL = {"static_html": 0.0}

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36 BuilderKitResearch/1.0"
HEADERS = {"User-Agent": UA, "Accept": "text/html,application/xhtml+xml"}

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
# Anchored form, identical to the one the apply step enforces, so a ragged match
# scraped out of raw HTML can never reach an apply-ready batch and abort it.
EMAIL_STRICT = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
OBFUS_RE = re.compile(
    r"([A-Za-z0-9._%+-]+)\s*[\(\[\{]\s*at\s*[\)\]\}]\s*([A-Za-z0-9.-]+)\s*[\(\[\{]\s*dot\s*[\)\]\}]\s*([A-Za-z]{2,})",
    re.I,
)

# THE BUG THIS FIXES: some sites echo the request User-Agent back into the page
# they serve. The old crawler scanned raw HTML, found the contact address out of
# its own header, and wrote the sender's own address into an apply-ready
# outreach batch as if a business had published it. It was caught by hand, once.
# Anything we send in a header can never come back out as a finding.
IDENTITY_EMAILS = {e.lower() for e in EMAIL_RE.findall(" ".join([UA, *HEADERS.values()]))}

BAD = (
    "sentry", "wixpress", "example.", "schema.org", "w3.org", ".png", ".jpg", ".jpeg",
    ".gif", ".svg", ".webp", "godaddy", "yourdomain", "placeholder", "domain.com",
    "@2x", "sentry.io", "googleusercontent", "core.min", "@sentry",
)
# Site-template defaults and role addresses that are never a real inbox. Matched
# against the exact local part / exact domain, not as substrings, so a genuine
# address like "newuser@clinic.com" or "info@testudoortho.com" still passes.
PLACEHOLDER_LOCAL = {
    "mymail", "mail", "youremail", "your-email", "your_email", "emailaddress", "email",
    "yourname", "your-name", "firstname", "lastname", "name", "user", "username",
    "test", "testing", "sample", "demo", "example", "changeme", "placeholder",
    "noreply", "no-reply", "no_reply", "donotreply", "do-not-reply", "postmaster", "abuse",
}
PLACEHOLDER_DOMAIN = {
    "mailservice.com", "yourdomain.com", "your-domain.com", "domain.com", "mydomain.com",
    "example.com", "example.org", "example.net", "email.com", "yourcompany.com",
    "company.com", "website.com", "yoursite.com", "sentry.io", "localhost", "test.com",
}
ASSET_TLDS = {"png", "jpg", "jpeg", "gif", "svg", "webp", "js", "css", "min", "map", "ico"}
CONTACT_HINTS = ("contact", "about", "appointment", "book", "schedule", "new-patient",
                 "patients", "location", "staff", "team")
COMMON_PATHS = ["", "/contact", "/contact-us", "/about", "/about-us", "/appointments",
                "/book", "/book-online", "/schedule", "/new-patients"]
BOOKING_HOSTS = ("calendly.com", "cal.com", "acuityscheduling", "squareup.com", "square.site",
                 "zocdoc.com", "vagaro.com", "mindbody", "janeapp.com", "nexhealth",
                 "setmore", "simplybook", "schedulicity", "healthie")
MAX_PAGES = 5
TIMEOUT = 12


def available() -> tuple[bool, str]:
    if requests is None or BeautifulSoup is None:
        return False, f"requests + beautifulsoup4 not installed on this interpreter ({_IMPORT_ERROR})"
    return True, "requests + bs4 present"


# --------------------------------------------------------------------------
# email hygiene
# --------------------------------------------------------------------------

def _blocked_identity(root=None) -> tuple[set[str], set[str]]:
    """Our own addresses and domains: the header-derived ones plus config."""
    try:
        config = state.load_config(root)
    except Exception:  # noqa: BLE001 -- a missing config must not stop a crawl
        config = {}
    emails = set(IDENTITY_EMAILS)
    emails.update(e.lower() for e in config.get("identity_blocklist", []))
    domains = {d.lower() for d in config.get("identity_domains", [])}
    domains.update(e.partition("@")[2] for e in IDENTITY_EMAILS)
    return emails, domains


def clean_email(value: str) -> str:
    return value.strip().strip(".").lower()


def is_identity(email: str, blocked: set[str], blocked_domains: set[str]) -> bool:
    email = email.lower()
    return email in blocked or email.partition("@")[2] in blocked_domains


def good_email(email: str, blocked: set[str] | None = None,
               blocked_domains: set[str] | None = None) -> bool:
    """True only for an address that could plausibly be a real, sendable inbox.

    Expects an already-cleaned string; go through _add_email rather than calling
    this directly. The identity check runs FIRST because it is the one whose
    failure ends up in an outbound email.
    """
    if blocked is None or blocked_domains is None:
        default_blocked, default_domains = _blocked_identity()
        blocked = default_blocked if blocked is None else blocked
        blocked_domains = default_domains if blocked_domains is None else blocked_domains
    if is_identity(email, blocked, blocked_domains):
        return False
    if not EMAIL_STRICT.match(email):
        return False
    if any(b in email for b in BAD):
        return False
    local, _, domain = email.partition("@")
    if local in PLACEHOLDER_LOCAL or domain in PLACEHOLDER_DOMAIN:
        return False
    return domain.rsplit(".", 1)[-1] not in ASSET_TLDS


def clean_root(url: str) -> str:
    parsed = urlparse(url if "://" in url else "https://" + url)
    return f"{parsed.scheme}://{parsed.netloc}"


def base_token(url: str) -> str:
    host = urlparse(url if "://" in url else "https://" + url).netloc.lower().replace("www.", "")
    return host.split(".")[0]


def domain_matches(email: str, token: str) -> bool:
    """Is the address on the site's own domain? A flag for review, not a filter --
    businesses legitimately use alternate brand domains and free mailboxes."""
    return bool(email) and bool(token) and token in email.lower().partition("@")[2]


# --------------------------------------------------------------------------
# scanning
# --------------------------------------------------------------------------

def _strip_identity(html: str) -> str:
    """Remove our own UA string from the page before anything reads it.

    Belt and braces on top of the blocklist: if the header never appears in the
    text, the echo bug cannot even be attempted.
    """
    return html.replace(UA, " ") if UA in html else html


def _add_email(result: dict, email: str, source: str, blocked: set[str],
               blocked_domains: set[str]) -> None:
    """Normalize, then validate, then record -- so the value stored is exactly the
    value that passed the check, and nothing unvalidated can reach the output."""
    email = clean_email(email)
    if not good_email(email, blocked, blocked_domains):
        return
    result["email_source"].setdefault(email, source)
    if email not in result["emails"]:
        result["emails"].append(email)


def scan(html: str, page_url: str, result: dict, blocked: set[str],
         blocked_domains: set[str]) -> None:
    html = _strip_identity(html)
    soup = BeautifulSoup(html, "html.parser")
    for anchor in soup.find_all("a", href=True):
        href = anchor["href"].strip()
        low = href.lower()
        if low.startswith("mailto:"):
            _add_email(result, low[7:].split("?")[0], page_url, blocked, blocked_domains)
        elif low.startswith("tel:"):
            result["phones"].append(href[4:].strip())
        elif not result["booking_url"] and any(h in low for h in BOOKING_HOSTS):
            result["booking_url"] = urljoin(page_url, href)
    text = soup.get_text(" ")
    for email in EMAIL_RE.findall(text) + EMAIL_RE.findall(html):
        _add_email(result, email, page_url, blocked, blocked_domains)
    for user, dom, tld in OBFUS_RE.findall(text):
        _add_email(result, f"{user}@{dom}.{tld}", page_url, blocked, blocked_domains)


def _blank_result() -> dict:
    return {"emails": [], "email_source": {}, "phones": [], "booking_url": "",
            "pages": 0, "error": "", "html": ""}


def crawl_site(website: str, max_pages: int = MAX_PAGES, root=None) -> dict:
    """The multi-page contact crawl, carried over intact from research_contacts.py."""
    blocked, blocked_domains = _blocked_identity(root)
    stored = website if "://" in website else "https://" + website
    site_root = clean_root(website)
    token = base_token(website)
    session = requests.Session()
    session.headers.update(HEADERS)
    result = _blank_result()

    def fetch_page(url: str, probe: bool = False) -> str:
        """Fetch one page. `error` records only what happened reaching the site's
        own stored URL; `probe=True` marks a guessed path, where a 404 is expected
        and recording it would mask the real outcome (the old bug: sites that
        crawled fine and yielded an email were still labelled http_404 because
        /appointments did not exist)."""
        try:
            response = session.get(url, timeout=TIMEOUT, allow_redirects=True)
            content_type = response.headers.get("content-type", "")
            if response.status_code == 200 and "html" in content_type and len(response.content) < 3_000_000:
                return response.text
            if probe or result["error"]:
                return ""
            result["error"] = classify_status(response.status_code)
        except requests.RequestException as exc:
            if not probe:
                result["error"] = result["error"] or type(exc).__name__
        return ""

    # Visit the exact stored URL first -- for a deep listing link (a per-location
    # or per-practitioner page) that page carries the local contact details, and
    # reducing it to the bare domain throws them away. Root is the fallback, then
    # discovered in-site contact links, then guessed common paths.
    seen: set[str] = set()
    to_visit: list[str] = []
    primary = [stored] + ([site_root] if site_root.rstrip("/") != stored.rstrip("/") else [])

    for index, url in enumerate(primary):
        seen.add(url)
        html = fetch_page(url, probe=index > 0)
        if not html:
            continue
        result["pages"] += 1
        result["html"] = result["html"] or html
        scan(html, url, result, blocked, blocked_domains)
        soup = BeautifulSoup(_strip_identity(html), "html.parser")
        for anchor in soup.find_all("a", href=True):
            href = anchor["href"]
            text = (anchor.get_text() or "").lower()
            if any(h in href.lower() or h in text for h in CONTACT_HINTS):
                full = urljoin(url, href)
                if urlparse(full).netloc == urlparse(site_root).netloc and full not in seen:
                    to_visit.append(full)
                    seen.add(full)

    for path in COMMON_PATHS[1:]:
        candidate = site_root + path
        if candidate not in seen:
            to_visit.append(candidate)
            seen.add(candidate)

    for url in to_visit:
        if result["pages"] >= max_pages or (result["emails"] and result["booking_url"]):
            break
        html = fetch_page(url, probe=True)
        if html:
            result["pages"] += 1
            scan(html, url, result, blocked, blocked_domains)

    ordered = sorted(dict.fromkeys(result["emails"]), key=lambda e: (token not in e.lower(), e))
    result["emails"] = ordered
    result["email"] = ordered[0] if ordered else ""
    result["source"] = result["email_source"].get(result["email"], stored) if ordered else ""
    result["phone"] = result["phones"][0] if result["phones"] else ""
    result["domain_match"] = domain_matches(result["email"], token)
    # `error` means "a reason this site may still be missing data". Once an email
    # is in hand there is nothing left to chase, so a partial wall along the way
    # is not a finding.
    if result["email"]:
        result["error"] = ""
    return result


def fetch(job: str, url: str, **opts):
    """One page by default; the full contact crawl with `contacts=True`."""
    usable, reason = available()
    if not usable:
        return lost(NAME, job, url, reason, "unsupported")
    if job not in CAPABILITIES:
        return lost(NAME, job, url, f"{NAME} does not do {job}", "unsupported")

    clock = Clock()
    root = opts.get("state_root")
    if opts.get("contacts"):
        data = crawl_site(url, int(opts.get("max_pages") or MAX_PAGES), root)
        html = data.pop("html", "")
        if data["pages"] == 0:
            return lost(NAME, job, url, "no page reached", data["error"] or "error",
                        ms=clock.ms(), data=data)
        return won(NAME, job, url, content=html, data=data, ms=clock.ms())

    blocked, blocked_domains = _blocked_identity(root)
    result = _blank_result()
    session = requests.Session()
    session.headers.update(HEADERS)
    try:
        response = session.get(url if "://" in url else "https://" + url,
                               timeout=int(opts.get("timeout") or TIMEOUT), allow_redirects=True)
    except requests.RequestException as exc:
        return lost(NAME, job, url, repr(exc), type(exc).__name__, ms=clock.ms())

    if response.status_code != 200 or "html" not in response.headers.get("content-type", ""):
        return lost(NAME, job, url, f"HTTP {response.status_code}",
                    classify_status(response.status_code), ms=clock.ms())

    html = response.text
    scan(html, url, result, blocked, blocked_domains)
    result.pop("html", None)
    result["pages"] = 1
    return won(NAME, job, url, content=html, data=result, ms=clock.ms())
