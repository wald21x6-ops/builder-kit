"""Runs INSIDE ~/.claude/builder/scrape/venv (Python 3.11). Never imported by the router.

One JSON job in (argv[1] or stdin), exactly one JSON object out on the last line
of stdout. Crawl4AI is chatty on stderr and prints banners on stdout, so the
caller reads the LAST line only and everything here writes its answer there.

Every crawl4ai import is guarded. Its API moves between releases, and a renamed
symbol should come back as "unsupported, here is why" rather than a traceback
the router has to parse.
"""

from __future__ import annotations

import asyncio
import inspect
import json
import sys


def emit(payload: dict) -> None:
    sys.stdout.write("\n" + json.dumps(payload, ensure_ascii=False, default=str))
    sys.stdout.flush()


def fail(error: str, kind: str = "provider_error") -> None:
    emit({"ok": False, "error": error, "error_kind": kind})
    raise SystemExit(0)  # the router reads the JSON, not the exit code


def _filtered(cls, **kwargs):
    """Build a config object with only the kwargs this crawl4ai version accepts."""
    try:
        allowed = set(inspect.signature(cls.__init__).parameters)
    except (TypeError, ValueError):
        allowed = set(kwargs)
    return cls(**{k: v for k, v in kwargs.items() if k in allowed and v is not None})


def _page_payload(result) -> dict:
    markdown = getattr(result, "markdown", "") or ""
    # crawl4ai returns either a string or a MarkdownGenerationResult depending on
    # version and config; both expose the text, one behind an attribute.
    text = getattr(markdown, "raw_markdown", None) or str(markdown)
    return {
        "url": getattr(result, "url", ""),
        "status": getattr(result, "status_code", None),
        "markdown": text,
        "extracted": getattr(result, "extracted_content", None),
        "links": (getattr(result, "links", None) or {}),
    }


async def run(job: dict) -> dict:
    try:
        from crawl4ai import AsyncWebCrawler, BrowserConfig, CacheMode, CrawlerRunConfig
    except ImportError as exc:
        fail(f"crawl4ai not importable: {exc}", "unsupported")

    mode = job.get("mode", "fetch")
    url = job["url"]

    browser = _filtered(
        BrowserConfig,
        headless=True,
        browser_type="chromium",
        # Stealth is the whole reason this provider outranks local_static on a
        # hard page. Name differs across releases, so pass both and let
        # _filtered drop whichever this version does not know.
        enable_stealth=bool(job.get("stealth")),
        stealth=bool(job.get("stealth")) or None,
        verbose=False,
    )

    run_kwargs = {
        "cache_mode": CacheMode.BYPASS,
        "page_timeout": int(job.get("timeout", 180)) * 1000,
        # A number (ms, Firecrawl's waitFor shape) is a delay here; crawl4ai's
        # wait_for only takes "css:"/"js:" strings and crashes on an int.
        "wait_for": job.get("wait_for") if isinstance(job.get("wait_for"), str) and job.get("wait_for") else None,
        "delay_before_return_html": (int(job["wait_for"]) / 1000) if str(job.get("wait_for") or "").isdigit() else None,
        "verbose": False,
    }

    if mode == "extract":
        schema = job.get("schema")
        if not schema:
            fail("extract mode needs a schema", "unsupported")
        try:
            from crawl4ai.extraction_strategy import JsonCssExtractionStrategy
        except ImportError as exc:
            fail(f"JsonCssExtractionStrategy unavailable: {exc}", "unsupported")
        run_kwargs["extraction_strategy"] = JsonCssExtractionStrategy(schema)

    if mode == "deep":
        try:
            from crawl4ai.deep_crawling import BFSDeepCrawlStrategy
        except ImportError as exc:
            fail(f"deep crawling unavailable in this crawl4ai: {exc}", "unsupported")
        run_kwargs["deep_crawl_strategy"] = _filtered(
            BFSDeepCrawlStrategy,
            max_depth=int(job.get("depth", 2)),
            max_pages=int(job.get("max_pages", 50)),
            include_external=False,
        )

    config = _filtered(CrawlerRunConfig, **run_kwargs)

    async with AsyncWebCrawler(config=browser) as crawler:
        outcome = await crawler.arun(url=url, config=config)

    # Deep crawls return a list (or an async container); single fetches return one.
    pages = list(outcome) if isinstance(outcome, (list, tuple)) else [outcome]
    good = [p for p in pages if getattr(p, "success", False)]

    if not good:
        first = pages[0] if pages else None
        status = getattr(first, "status_code", None)
        kind = "error"
        if status in (401, 403, 406, 429):
            kind = f"blocked_{status}"
        elif status:
            kind = f"http_{status}"
        return {"ok": False,
                "error": getattr(first, "error_message", "") or f"no page rendered (status {status})",
                "error_kind": kind}

    payloads = [_page_payload(p) for p in good]
    content = "\n\n---\n\n".join(p["markdown"] for p in payloads if p["markdown"])

    extracted = None
    for page in payloads:
        if page["extracted"]:
            try:
                extracted = json.loads(page["extracted"])
            except (TypeError, ValueError):
                extracted = page["extracted"]
            break

    return {
        "ok": True,
        "content": content,
        "data": {
            "pages": len(payloads),
            "urls": [p["url"] for p in payloads],
            "status": payloads[0]["status"],
            "extracted": extracted,
        },
    }


def main() -> None:
    raw = sys.argv[1] if len(sys.argv) > 1 else sys.stdin.read()
    try:
        job = json.loads(raw)
    except (TypeError, ValueError) as exc:
        fail(f"bad job JSON: {exc}", "unsupported")

    try:
        emit(asyncio.run(run(job)))
    except SystemExit:
        raise
    except Exception as exc:  # noqa: BLE001 -- the router needs JSON, not a traceback
        emit({"ok": False, "error": f"{type(exc).__name__}: {exc}", "error_kind": "provider_error"})


if __name__ == "__main__":
    main()
