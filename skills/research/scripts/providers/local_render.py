"""Crawl4AI in its own venv, driven over a subprocess. Free, handles JavaScript.

Why a subprocess and not an import: the system interpreter is Python 3.14 and
Crawl4AI's wheels stop at 3.13. The venv at ~/.claude/builder/scrape/venv is CPython
3.11 and holds Crawl4AI plus its Chromium. The router stays stdlib-only and
never sees those dependencies -- the only contract between the two is one JSON
object on stdout.

What it will NOT fix: an IP-level block. Verified 2026-07-26 -- a WordPress
firewall refusing non-US traffic 403s before serving a byte, and a headless
browser running from the same laptop inherits the same block. That lesson lives
in the router's domain memory, which skips this provider entirely after a
blocked_403.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import state
from providers.base import Clock, lost, won

NAME = "local_render"
CAPABILITIES = {"static_html", "rendered_page", "hard_page", "extract", "crawl_site"}
COST_PER_CALL = {job: 0.0 for job in CAPABILITIES}

RUNNER = Path(__file__).resolve().parent.parent / "_crawl4ai_runner.py"
STARTUP_TIMEOUT = 60
DEFAULT_TIMEOUT = 180

_probe_cache: tuple[bool, str] | None = None


def venv_python(root: Path | None = None) -> Path:
    """The venv interpreter. pathlib, because this has to be right on Windows."""
    base = Path(root) if root else state.home()
    windows = (base / "venv" / "Scripts" / "python.exe")
    return windows if sys.platform == "win32" else (base / "venv" / "bin" / "python")


def available(root: Path | None = None, recheck: bool = False) -> tuple[bool, str]:
    """Does the venv exist, and can it import crawl4ai?

    The import probe costs about a second, so it is cached for the life of the
    process -- `doctor` and a real fetch in the same run only pay for it once.
    """
    global _probe_cache
    if _probe_cache is not None and not recheck:
        return _probe_cache

    python = venv_python(root)
    if not python.exists():
        _probe_cache = (False, f"no venv interpreter at {python}")
        return _probe_cache
    if not RUNNER.exists():
        _probe_cache = (False, f"runner script missing at {RUNNER}")
        return _probe_cache
    try:
        proc = subprocess.run(
            # crawl4ai.__version__ is a SUBMODULE, not a string, so writing it
            # straight to stdout raises TypeError -- and the rung then reports
            # "not importable" while being perfectly installed. Unwrap one level,
            # then str() whatever is left.
            [str(python), "-c",
             "import crawl4ai, sys; v = getattr(crawl4ai, '__version__', None); "
             "v = getattr(v, '__version__', v); sys.stdout.write(str(v or 'unknown'))"],
            capture_output=True, text=True, timeout=STARTUP_TIMEOUT,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        _probe_cache = (False, f"venv python would not run: {exc}")
        return _probe_cache

    if proc.returncode != 0:
        tail = (proc.stderr or "").strip().splitlines()
        _probe_cache = (False, f"crawl4ai not importable in the venv: {tail[-1] if tail else 'unknown error'}")
        return _probe_cache
    _probe_cache = (True, f"crawl4ai {proc.stdout.strip()} in {python}")
    return _probe_cache


def _mode_for(job: str, opts: dict) -> str:
    if job == "crawl_site":
        return "deep"
    if job == "extract" or opts.get("schema"):
        return "extract"
    return "fetch"


def fetch(job: str, url: str, **opts):
    usable, reason = available(opts.get("state_root"))
    if not usable:
        return lost(NAME, job, url, reason, "unsupported")
    if job not in CAPABILITIES:
        return lost(NAME, job, url, f"{NAME} does not do {job}", "unsupported")

    clock = Clock()
    payload = {
        "mode": _mode_for(job, opts),
        "url": url,
        # hard_page turns on Patchright's undetected mode. It is off by default
        # because it is slower and, on a plain page, buys nothing.
        "stealth": bool(opts.get("stealth") or job == "hard_page"),
        "depth": int(opts.get("depth") or 2),
        "max_pages": int(opts.get("max") or opts.get("max_pages") or 50),
        "schema": opts.get("schema"),
        "timeout": int(opts.get("timeout") or DEFAULT_TIMEOUT),
        "wait_for": opts.get("wait_for") or "",
    }

    try:
        proc = subprocess.run(
            [str(venv_python(opts.get("state_root"))), str(RUNNER), json.dumps(payload)],
            # utf-8 on both ends. Left to the Windows default the parent decoded
            # the runner's JSON as cp1252, died on the first byte outside it, and
            # the rung reported "runner printed nothing" for a page it had fetched.
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            env={**os.environ, "PYTHONIOENCODING": "utf-8"},
            timeout=payload["timeout"] + 30,
        )
    except subprocess.TimeoutExpired:
        return lost(NAME, job, url, f"crawl4ai timed out after {payload['timeout']}s",
                    "timeout", ms=clock.ms())
    except (OSError, subprocess.SubprocessError) as exc:
        return lost(NAME, job, url, repr(exc), "provider_error", ms=clock.ms())

    if not (proc.stdout or "").strip():
        tail = (proc.stderr or "").strip().splitlines()
        return lost(NAME, job, url, tail[-1] if tail else "runner printed nothing",
                    "provider_error", ms=clock.ms())
    try:
        out = json.loads(proc.stdout.strip().splitlines()[-1])
    except json.JSONDecodeError as exc:
        return lost(NAME, job, url, f"runner output was not JSON: {exc}",
                    "provider_error", ms=clock.ms())

    if not out.get("ok"):
        return lost(NAME, job, url, out.get("error", "unknown"),
                    out.get("error_kind") or "error", ms=clock.ms(), data=out.get("data"))
    return won(NAME, job, url, content=out.get("content", ""), data=out.get("data"),
               ms=clock.ms())
