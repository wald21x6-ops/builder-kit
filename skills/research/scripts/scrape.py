"""scrape.py - one door for every scrape, with the spending written down.

    python scrape.py get <url> [--job auto|static|rendered|hard] [--extract SCHEMA]
                               [--js "<expr>" | --js-file f.js] [--wait MS] [--html]
    python scrape.py search "<query>" [--n 10]
    python scrape.py crawl <url> [--depth 2] [--max 50]
    python scrape.py apify <actor|list> [--input f.json | --input-json '{..}' | --url U]
                                        [--max-usd 0.5] [--max-items N]
    python scrape.py status [--log 20] [--no-sync]
    python scrape.py doctor
    python scrape.py plan <target> [--job hard|search|...] [--count N]

WHY THIS EXISTS
    Before this, every scrape was a fresh judgement call and nothing counted the
    cost. Four separate city audits in this codebase record the same failure: a
    paid provider silently hit zero mid-batch and the work was lost. Now every
    call walks a cheapest-first ladder, the spend lands on disk before the caller
    sees the answer, and a provider that cannot afford a call is skipped rather
    than warned about.

EXAMPLES
    python scrape.py get https://someclinic.in --job static
    python scrape.py get "https://www.facebook.com/ads/library/?..." --job hard
    python scrape.py get https://site.com --json | jq .data
    python scrape.py plan https://site.com --job hard      # what WOULD run, spends nothing
    python scrape.py plan "any query" --job search --count 300   # will a batch of 300 finish?
    python scrape.py apify facebook_ads --input ads.json --max-usd 0.10
    python scrape.py status                                # credits left, recent calls

OUTPUT
    Human-readable lines by default; --json prints the full Result for piping.

EXIT CODES
    0 ok · 2 bad arguments · 3 no provider available · 4 every provider failed
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import providers as provider_registry  # noqa: E402
import state  # noqa: E402
from router import Router, resolve_job, _available  # noqa: E402

OK, BAD_ARGS, NO_PROVIDER, ALL_FAILED = 0, 2, 3, 4


def die(message: str, code: int = BAD_ARGS) -> int:
    print(f"scrape.py: {message}", file=sys.stderr)
    return code


# --------------------------------------------------------------------------
# reporting
# --------------------------------------------------------------------------

def report(final, attempts, as_json: bool, out: Path | None) -> int:
    """Print the outcome. Failed rungs are always shown - a silent fallback is
    how you end up believing the free path worked when it did not."""
    # Save first. The credits are already spent; a print that dies on an odd
    # character must not take the paid page down with it (2026-09-27, Indeed).
    if out and final.ok:
        out.parent.mkdir(parents=True, exist_ok=True)
        payload = final.content if final.content else json.dumps(final.data, indent=2)
        out.write_text(payload or "", encoding="utf-8")

    if as_json:
        print(json.dumps({
            "ok": final.ok,
            **final.to_dict(),
            "attempts": [a.to_dict() for a in attempts],
        }, ensure_ascii=False, indent=2))
    else:
        for attempt in attempts[:-1] if attempts else []:
            print(f"  tried {attempt.summary()}")
        print(final.summary())
        if final.ok and final.data:
            preview = json.dumps(final.data, ensure_ascii=False)
            print(f"  data: {preview[:400]}{'...' if len(preview) > 400 else ''}")

    if out and final.ok:
        print(f"wrote {out}")

    if final.ok:
        return OK
    return NO_PROVIDER if final.error_kind == "no_provider" else ALL_FAILED


# --------------------------------------------------------------------------
# commands
# --------------------------------------------------------------------------

def cmd_get(args) -> int:
    schema = None
    if args.extract:
        path = Path(args.extract)
        if not path.exists():
            return die(f"no schema file at {path}")
        try:
            schema = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            return die(f"schema is not valid JSON: {exc}")

    js = args.js
    if args.js_file:
        path = Path(args.js_file)
        if not path.exists():
            return die(f"no JS file at {path}")
        js = path.read_text(encoding="utf-8")

    job = resolve_job(args.job, extract=bool(schema))
    router = Router()
    final, attempts = router.run(job, args.url, schema=schema, js=js,
                                 wait_for=args.wait, html=args.html or None)
    return report(final, attempts, args.json, Path(args.out) if args.out else None)


def cmd_search(args) -> int:
    router = Router()
    final, attempts = router.run("search", args.query, limit=args.n)
    return report(final, attempts, args.json, Path(args.out) if args.out else None)


def cmd_crawl(args) -> int:
    router = Router()
    final, attempts = router.run("crawl_site", args.url, depth=args.depth, max_pages=args.max)
    return report(final, attempts, args.json, Path(args.out) if args.out else None)


def cmd_apify(args) -> int:
    """Run any Apify actor: a short name from config.json, or a full id."""
    from providers import apify

    if args.actor == "list":
        known = apify.known_actors()
        print("short names in config.json (providers.apify.actors):")
        for name, actor in sorted(known.items()):
            print(f"  {name:<16} {actor}")
        print("\nany other actor: pass its full id, e.g. apify/instagram-scraper")
        return OK

    payload = None
    if args.input:
        path = Path(args.input)
        if not path.exists():
            return die(f"no input file at {path}")
        raw = path.read_text(encoding="utf-8")
    else:
        raw = args.input_json
    if raw:
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError as exc:
            return die(f"actor input is not valid JSON: {exc}")
    if payload is None and not args.url:
        return die("give the actor its input: --input FILE, --input-json JSON, or --url URL")

    router = Router()
    final, attempts = router.run("actor", args.url or f"apify://{args.actor}", actor=args.actor,
                                 input=payload, max_usd=args.max_usd, max_items=args.max_items)
    return report(final, attempts, args.json, Path(args.out) if args.out else None)


def cmd_plan(args) -> int:
    """Dry run. Shows the ladder and every verdict without making a call."""
    job = resolve_job(args.job)
    router = Router()
    if args.count:
        router.sync()  # a batch verdict on stale numbers is the bug this flag exists to stop
    steps = router.plan(job, args.url)
    if not steps:
        return die(f"no ladder configured for job {job!r}", NO_PROVIDER)
    print(f"job: {job}   url: {args.url}")
    for i, step in enumerate(steps, 1):
        mark = "->" if step.usable else "  "
        cost = f"{step.cost:g} credits" if step.cost else "free"
        print(f" {mark} {i}. {step.provider:<14} {cost:<12} {step.reason}")
    usable = [s for s in steps if s.usable]
    print(f"\nwould use: {usable[0].provider}" if usable else "\nnothing usable")
    if args.count:
        covered, notes = router.preflight(job, args.count, args.url)
        print(f"\nbatch of {args.count}: " + ("covered." if covered else "NOT COVERED -- do not start it"))
        if covered and notes:
            print("  fallbacks that would not last the batch, if it came to them:")
        for note in notes:
            print(f"  ! {note}")
        if not covered:
            return NO_PROVIDER
    return OK if usable else NO_PROVIDER


def cmd_status(args) -> int:
    root = state.ensure_state()
    synced = {} if args.no_sync else Router().sync()
    budget = state.load_budget(root)
    print(f"state: {root}\n")
    live = sorted(name for name, ok in synced.items() if ok)
    dark = sorted(name for name, ok in synced.items() if not ok)
    print("BUDGETS" + (f"   (live from: {', '.join(live)})" if live else "   (local ledger, not checked with the providers)"))
    if dark:
        print(f"  could not reach: {', '.join(dark)} -- those rows are our own count")
    for name, row in sorted(budget.items()):
        if not isinstance(row, dict):
            continue
        quota = row.get("monthly_quota")
        used = row.get("used", 0)
        if quota is None:
            print(f"  {name:<14} unlimited (free/local)     used {used:g}")
        else:
            left = state.remaining(budget, name)
            print(f"  {name:<14} {used:g}/{quota:g} used, {left:g} left   resets {row.get('resets_on','?')}")
        # Per-account, so an exhausted login is visible rather than hidden
        # inside a healthy-looking total.
        for slot in state.account_ids(budget, name):
            sub = row["accounts"][slot]
            sleft = state.account_remaining(budget, name, slot)
            flag = "  SPENT" if (sleft is not None and sleft <= 0) else ""
            print(f"  {'':<14}   account {slot}: {sub.get('used',0):g}/"
                  f"{sub.get('monthly_quota','?')} used, {sleft:g} left"
                  f"   resets {sub.get('resets_on','?')}{flag}")

    warnings = []
    for name, row in sorted(budget.items()):
        low = state.low_credit(budget, name) if isinstance(row, dict) else None
        if low:
            word = "OUT" if low[0] <= 0 else "LOW"
            warnings.append(f"  {name:<14} {word}: {low[0]:g} of {low[1]:g} left"
                            f" (under {state.LOW_WATER:.0%}), resets {row.get('resets_on') or 'never'}")
    if warnings:
        print("\nWARNINGS")
        print("\n".join(warnings))

    entries = state.read_log(root, limit=args.log)
    print(f"\nLAST {len(entries)} CALLS")
    if not entries:
        print("  (nothing yet)")
    for row in entries:
        flag = "ok  " if row.get("ok") else "FAIL"
        print(f"  {row.get('ts','')[:19]}  {flag} {row.get('provider',''):<14}"
              f" {row.get('job',''):<14} cost={row.get('cost',0):g}"
              f"  {row.get('error_kind','') or ''}")

    spent = sum(r.get("cost", 0) or 0 for r in state.read_log(root))
    print(f"\ntotal credits spent, all time: {spent:g}")
    return OK


def cmd_doctor(args) -> int:
    """Which rungs actually work on this machine, right now."""
    root = state.ensure_state()
    print(f"state: {root}")
    print(f"python: {sys.version.split()[0]}\n")
    any_up = False
    for name in provider_registry.KNOWN:
        module = provider_registry.load(name)
        if module is None:
            print(f"  {name:<14} DOWN   module failed to import")
            continue
        usable, reason = _available(module, root)
        jobs = ",".join(sorted(getattr(module, "CAPABILITIES", set()))) or "-"
        print(f"  {name:<14} {'UP  ' if usable else 'DOWN'}   {reason}")
        print(f"  {'':<14}        does: {jobs}")
        any_up = any_up or usable

    config = state.load_config(root)
    print("\nLADDERS")
    for job, ladder in config.get("routes", {}).items():
        print(f"  {job:<14} {' -> '.join(ladder)}")
    return OK if any_up else NO_PROVIDER


# --------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    # --json and --out are accepted on BOTH sides of the sub-command. Making them
    # top-level only meant `get <url> --out f` died with "unrecognized arguments",
    # which is a trap nobody should have to learn. SUPPRESS is what makes it work:
    # without it the sub-parser's unset default would overwrite a value given
    # before the sub-command.
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--json", action="store_true", default=argparse.SUPPRESS,
                        help="print the full Result as JSON")
    common.add_argument("--out", default=argparse.SUPPRESS,
                        help="write the fetched content to this file")

    parser = argparse.ArgumentParser(
        prog="scrape.py", description=__doc__, parents=[common],
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.set_defaults(json=False, out=None)
    subs = parser.add_subparsers(dest="command", parser_class=lambda **kw: argparse.ArgumentParser(parents=[common], **kw))

    get = subs.add_parser("get", help="fetch one page")
    get.add_argument("url")
    get.add_argument("--job", default="auto",
                     choices=["auto", "static", "rendered", "hard"])
    get.add_argument("--extract", help="JSON schema file -> structured extraction")
    get.add_argument("--js", help="JS expression to run in the page; its value is the result "
                                  "(only the installed Chrome can do this)")
    get.add_argument("--js-file", help="same, read from a file")
    get.add_argument("--wait", type=int, help="ms to let the page settle before reading it")
    get.add_argument("--html", action="store_true", help="return the page's HTML instead of its text")
    get.set_defaults(func=cmd_get)

    search = subs.add_parser("search", help="web search")
    search.add_argument("query")
    search.add_argument("--n", type=int, default=10)
    search.set_defaults(func=cmd_search)

    crawl = subs.add_parser("crawl", help="many pages of one site")
    crawl.add_argument("url")
    crawl.add_argument("--depth", type=int, default=2)
    crawl.add_argument("--max", type=int, default=50)
    crawl.set_defaults(func=cmd_crawl)

    apify = subs.add_parser("apify", help="run any Apify actor on the accounts' free credit")
    apify.add_argument("actor", help="short name from config.json, a full id (user/name), or `list`")
    apify.add_argument("--input", help="JSON file holding the actor's input")
    apify.add_argument("--input-json", help="the actor's input as a JSON string")
    apify.add_argument("--url", help="shortcut input: one start URL")
    apify.add_argument("--max-usd", type=float, help="hard cap for this run (default: config, $0.50)")
    apify.add_argument("--max-items", type=int, help="stop after this many results")
    apify.set_defaults(func=cmd_apify)

    plan = subs.add_parser("plan", help="show the ladder, spend nothing")
    plan.add_argument("url", help="a URL, or the query when --job search")
    plan.add_argument("--job", default="auto",
                      choices=["auto", "static", "rendered", "hard", "extract", "crawl",
                               "search", "listing", "actor"])
    plan.add_argument("--count", type=int, help="size of the batch you are about to run: "
                                                "checks real balances and says how far it will get")
    plan.set_defaults(func=cmd_plan)

    status = subs.add_parser("status", help="budgets and recent calls")
    status.add_argument("--log", type=int, default=15)
    status.add_argument("--no-sync", action="store_true",
                        help="print the local ledger without asking the providers")
    status.set_defaults(func=cmd_status)

    doctor = subs.add_parser("doctor", help="what works on this machine")
    doctor.set_defaults(func=cmd_doctor)
    return parser


def main(argv: list[str] | None = None) -> int:
    # A Windows console is cp1252; scraped pages are not. Never let printing
    # a result raise UnicodeEncodeError.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    raw = list(sys.argv[1:] if argv is None else argv)
    parser = build_parser()
    args = parser.parse_args(raw)

    # argparse hands the sub-command its own namespace and copies it back over
    # the parent's, so a flag given BEFORE the sub-command loses to the
    # sub-parser's default. Rather than rely on that ordering, settle both flags
    # from the raw argv - whichever side they were written on.
    if "--json" in raw:
        args.json = True
    if "--out" in raw and not getattr(args, "out", None):
        position = raw.index("--out")
        if position + 1 < len(raw):
            args.out = raw[position + 1]
    if not getattr(args, "command", None):
        parser.print_help()
        return BAD_ARGS
    try:
        return args.func(args)
    except KeyboardInterrupt:
        return die("interrupted", 130)


if __name__ == "__main__":
    sys.exit(main())
