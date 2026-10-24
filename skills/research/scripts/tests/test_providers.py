"""Tests for the 2026-10-10 repair: local_chrome, any-actor Apify, ScrapeGraph v2,
Firecrawl account rotation, domain preferences and the low-credit warnings.

    python -m unittest discover -s tests -v      (from scripts/)

Same rule as test_router.py: nothing here opens a socket or starts a browser.
Every HTTP call and every subprocess is replaced with a stub.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import router as router_module  # noqa: E402
import state  # noqa: E402
from providers import apify, firecrawl, local_chrome, scrapegraph  # noqa: E402
from providers.base import lost, won  # noqa: E402
from router import Router  # noqa: E402

KEY_NAMES = ("APIFY_TOKEN", "APIFY_API_TOKEN", "APIFY_TOKEN_2", "APIFY_API_TOKEN_2", "APIFY_TOKEN_3",
             "APIFY_API_TOKEN_3", "FIRECRAWL_API_KEY", "FIRECRAWL_API_KEY_2", "FIRECRAWL_API_KEY_3",
             "SGAI_API_KEY", "SCRAPEGRAPH_API_KEY")


class Fake:
    """A provider that answers however the test wants."""

    def __init__(self, name, jobs, cost=0.0, result="ok", runs_js=False, self_accounting=False):
        self.NAME = name
        self.CAPABILITIES = set(jobs)
        self.COST_PER_CALL = {job: cost for job in jobs}
        self.RUNS_JS = runs_js
        self.SELF_ACCOUNTING = self_accounting
        self.result = result
        self.calls = []

    def available(self, root=None):
        return True, "ready"

    def fetch(self, job, url, **opts):
        self.calls.append((job, url))
        if self.result == "ok":
            return won(self.NAME, job, url, content="hello", cost=self.COST_PER_CALL.get(job, 0.0))
        return lost(self.NAME, job, url, "nope", self.result)


class Case(unittest.TestCase):
    """A private state directory, no keys in the environment, patches undone after."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        state.ensure_state(self.root)
        saved = {name: os.environ.pop(name, None) for name in KEY_NAMES}
        self.addCleanup(lambda: [os.environ.pop(n, None) if v is None else os.environ.__setitem__(n, v)
                                 for n, v in saved.items()])
        router_module._WARNED.clear()

    def patch(self, obj, name, value):
        original = getattr(obj, name)
        self.addCleanup(setattr, obj, name, original)
        setattr(obj, name, value)

    def router(self, providers, routes=None):
        r = Router(root=self.root, loader=lambda n: providers.get(n))
        if routes:
            r.config["routes"] = routes
        self.warnings = []
        r.warn = self.warnings.append
        return r

    def set_budget(self, provider, **fields):
        budget = state.load_budget(self.root)
        budget.setdefault(provider, {}).update(fields)
        state.save_budget(budget, self.root)


# --------------------------------------------------------------------------
# local_chrome
# --------------------------------------------------------------------------

class TestLocalChrome(Case):
    def chrome(self, stdout, **opts):
        seen = {}

        def fake_run(argv, **kwargs):
            seen["argv"] = argv
            return subprocess.CompletedProcess(argv, 0, stdout=stdout, stderr="")

        self.patch(local_chrome, "available", lambda root=None: (True, "stub"))
        self.patch(local_chrome.subprocess, "run", fake_run)
        result = local_chrome.fetch("rendered_page", "https://page.test/x", **opts)
        return result, seen["argv"]

    def envelope(self, value, status=200):
        page = {"status": status, "url": "https://page.test/final", "title": "T", "value": value}
        return json.dumps(page) + "\nwrote C:/tmp/x.png\n"

    def test_a_plain_read_returns_the_page_text_free(self):
        result, argv = self.chrome(self.envelope({"text": "Library ID: 1\nSponsored", "html": "<html/>"}))
        self.assertTrue(result.ok)
        self.assertEqual(result.cost, 0)
        self.assertIn("Library ID", result.content)
        self.assertEqual(result.data["status"], 200)
        self.assertEqual(result.data["final_url"], "https://page.test/final")
        self.assertIn("--eval", argv)

    def test_html_is_returned_only_when_asked_for(self):
        result, _ = self.chrome(self.envelope({"text": "visible", "html": "<html>raw</html>"}), html=True)
        self.assertEqual(result.content, "<html>raw</html>")

    def test_a_js_snippet_runs_in_the_page_and_its_value_comes_back(self):
        result, argv = self.chrome(self.envelope({"cards": [1, 2, 3]}), js="readCards()", wait_for=6000)
        self.assertTrue(result.ok)
        self.assertEqual(result.data["value"], {"cards": [1, 2, 3]})
        self.assertIn("readCards()", argv[argv.index("--eval") + 1])
        self.assertEqual(argv[argv.index("--wait") + 1], "6000")

    def test_a_403_is_a_block_not_an_empty_page(self):
        result, _ = self.chrome(self.envelope({"text": "", "html": ""}, status=403))
        self.assertFalse(result.ok)
        self.assertEqual(result.error_kind, "blocked_403")

    def test_a_page_with_no_text_fails_instead_of_winning_with_nothing(self):
        result, _ = self.chrome(self.envelope({"text": "   ", "html": "<html/>"}))
        self.assertEqual(result.error_kind, "empty_or_js")

    def test_output_that_is_not_json_is_a_provider_error(self):
        result, _ = self.chrome("shot.mjs: no Chrome or Edge found\n")
        self.assertEqual(result.error_kind, "provider_error")
        self.assertIn("no Chrome", result.error)


# --------------------------------------------------------------------------
# router: preferences, JS-only rungs, accounting
# --------------------------------------------------------------------------

class TestRouterPreferences(Case):
    def test_a_preferred_provider_goes_first_even_off_the_jobs_route(self):
        chrome = Fake("local_chrome", ["static_html", "hard_page"], runs_js=True)
        static = Fake("local_static", ["static_html"])
        r = self.router({"local_chrome": chrome, "local_static": static},
                        {"static_html": ["local_static"]})
        r.config["prefer"] = {"facebook.com": "local_chrome"}
        self.assertEqual(r.ladder("static_html", "https://www.facebook.com/ads/library/?q=x")[0], "local_chrome")
        final, _ = r.run("static_html", "https://www.facebook.com/ads/library/?q=x")
        self.assertEqual(final.provider, "local_chrome")
        self.assertEqual(static.calls, [])
        # Other domains are untouched.
        self.assertEqual(r.ladder("static_html", "https://example.test/"), ["local_static"])

    def test_a_preference_does_not_override_a_recent_hard_failure(self):
        r = self.router({}, {"hard_page": ["local_chrome", "firecrawl"]})
        r.config["prefer"] = {"facebook.com": "local_chrome"}
        state.record_failure(r.domains, "https://facebook.com/x", "local_chrome", "blocked_403")
        self.assertEqual(r.ladder("hard_page", "https://facebook.com/y"), ["firecrawl"])

    def test_a_403_on_crawl4ai_does_not_bench_the_installed_chrome(self):
        """Facebook blocks Crawl4AI by fingerprint, not by IP: the real Chrome still gets in."""
        render = Fake("local_render", ["hard_page"], result="blocked_403")
        chrome = Fake("local_chrome", ["hard_page"], runs_js=True)
        routes = {"hard_page": ["local_render", "local_chrome"]}
        r = self.router({"local_render": render, "local_chrome": chrome}, routes)
        r.run("hard_page", "https://fb.test/a")
        r2 = self.router({"local_render": render, "local_chrome": chrome}, routes)
        self.assertEqual(r2.ladder("hard_page", "https://fb.test/b"), ["local_chrome"])

    def test_a_js_snippet_skips_every_rung_that_cannot_run_it(self):
        render = Fake("local_render", ["rendered_page"])
        chrome = Fake("local_chrome", ["rendered_page"], runs_js=True)
        paid = Fake("firecrawl", ["rendered_page"], cost=1)
        r = self.router({"local_render": render, "local_chrome": chrome, "firecrawl": paid},
                        {"rendered_page": ["local_render", "local_chrome", "firecrawl"]})
        final, _ = r.run("rendered_page", "https://page.test", js="1+1")
        self.assertEqual(final.provider, "local_chrome")
        self.assertEqual(render.calls + paid.calls, [], "a rung that ignores the snippet was called")

    def test_a_self_accounting_provider_is_not_charged_twice(self):
        class Billing(Fake):
            def fetch(inner, job, url, **opts):
                budget = state.load_budget(opts["state_root"])
                state.charge_account(budget, "apify", "2", 0.25, opts["state_root"])
                return won("apify", job, url, content="x", cost=0.25)

        r = self.router({"apify": Billing("apify", ["actor"], cost=0.5, self_accounting=True)},
                        {"actor": ["apify"]})
        r.run("actor", "apify://x")
        budget = state.load_budget(self.root)
        self.assertEqual(budget["apify"]["accounts"]["2"]["used"], 0.25, "the per-account counter was wiped")
        self.assertEqual(budget["apify"]["used"], 0.25, "charged twice")
        self.assertEqual(state.load_domains(self.root), {}, "an actor name was remembered as a domain")

    def test_a_charge_does_not_overwrite_what_another_run_saved_meanwhile(self):
        paid = Fake("scrapegraph", ["static_html"], cost=1)
        r = self.router({"scrapegraph": paid}, {"static_html": ["scrapegraph"]})
        self.set_budget("scrapegraph", used=40)          # another batch, after this router loaded
        r.run("static_html", "https://a.test")
        self.assertEqual(state.load_budget(self.root)["scrapegraph"]["used"], 41)


# --------------------------------------------------------------------------
# apify: any actor
# --------------------------------------------------------------------------

class TestApifyActors(Case):
    def setUp(self):
        super().setUp()
        os.environ["APIFY_TOKEN"] = "t1"
        os.environ["APIFY_TOKEN_2"] = "t2"
        config = state.load_config(self.root)
        config["providers"]["apify"] = {
            "actor": "compass~crawler-google-places", "max_usd_per_run": 0.5,
            "actors": {"listing_bulk": "compass~crawler-google-places",
                       "search": "apify~google-search-scraper",
                       "facebook_ads": "curious_coder~facebook-ads-library-scraper"}}
        state.save_config(config, self.root)
        self.patch(apify, "_limits", lambda api_token: None)   # balance endpoint "unreachable"
        self.runs = []

        def fake_run(actor, api_token, payload, max_usd=None, max_items=None):
            self.runs.append({"actor": actor, "token": api_token, "payload": payload,
                              "max_usd": max_usd, "max_items": max_items})
            return self.items, 0, "", 0.0075

        self.items = [{"row": 1}]
        self.patch(apify, "_run_once", fake_run)

    def test_a_short_name_from_config_picks_the_actor(self):
        result = apify.fetch("actor", "apify://facebook_ads", state_root=self.root,
                             actor="facebook_ads", input={"urls": [{"url": "https://fb.test"}], "count": 10})
        self.assertTrue(result.ok)
        self.assertEqual(self.runs[0]["actor"], "curious_coder~facebook-ads-library-scraper")
        self.assertEqual(self.runs[0]["payload"]["count"], 10)
        self.assertEqual(result.data["actor"], "curious_coder~facebook-ads-library-scraper")

    def test_any_full_id_runs_without_a_config_edit(self):
        apify.fetch("actor", "apify://x", state_root=self.root, actor="apify/instagram-scraper",
                    input={"usernames": ["x"]})
        self.assertEqual(self.runs[0]["actor"], "apify~instagram-scraper")

    def test_every_actor_run_is_capped_and_the_caller_can_lower_the_cap(self):
        apify.fetch("actor", "apify://x", state_root=self.root, actor="facebook_ads", input={"a": 1})
        apify.fetch("actor", "apify://x", state_root=self.root, actor="facebook_ads", input={"a": 1},
                    max_usd=0.05, max_items=10)
        self.assertEqual(self.runs[0]["max_usd"], 0.5, "a run started without a spending cap")
        self.assertEqual((self.runs[1]["max_usd"], self.runs[1]["max_items"]), (0.05, 10))

    def test_google_maps_keeps_its_default_actor_and_is_not_capped_behind_the_callers_back(self):
        apify.fetch("listing_bulk", "gmaps://jaipur", state_root=self.root, input={"searchStringsArray": ["x"]})
        self.assertEqual(self.runs[0]["actor"], "compass~crawler-google-places")
        self.assertIsNone(self.runs[0]["max_usd"])

    def test_the_run_is_billed_at_its_own_price_to_the_account_that_ran_it(self):
        result = apify.fetch("actor", "apify://x", state_root=self.root, actor="facebook_ads", input={"a": 1})
        self.assertEqual(result.cost, 0.0075)
        budget = state.load_budget(self.root)
        self.assertEqual(budget["apify"]["accounts"]["1"]["used"], 0.0075)
        self.assertEqual(budget["apify"]["accounts"]["2"]["used"], 0)

    def test_an_account_that_cannot_cover_the_cap_is_skipped(self):
        budget = state.load_budget(self.root)
        state.charge_account(budget, "apify", "1", 4.8, self.root)     # $0.20 left, cap is $0.50
        result = apify.fetch("actor", "apify://x", state_root=self.root, actor="facebook_ads", input={"a": 1})
        self.assertEqual(self.runs[0]["token"], "t2")
        self.assertEqual(result.data["account"], "2")

    def test_no_account_with_enough_left_means_no_run_at_all(self):
        budget = state.load_budget(self.root)
        for slot in ("1", "2", "3"):
            state.charge_account(budget, "apify", slot, 4.8, self.root)
        result = apify.fetch("actor", "apify://x", state_root=self.root, actor="facebook_ads", input={"a": 1})
        self.assertFalse(result.ok)
        self.assertEqual(result.error_kind, "quota")
        self.assertEqual(self.runs, [])
        self.assertFalse(apify.available(self.root)[0])

    def test_an_actor_job_with_no_actor_named_lists_what_is_known(self):
        result = apify.fetch("actor", "apify://", state_root=self.root, input={"a": 1})
        self.assertEqual(result.error_kind, "unsupported")
        self.assertIn("facebook_ads", result.error)
        self.assertEqual(self.runs, [])

    def test_search_returns_the_same_rows_firecrawl_does(self):
        self.items = [{"searchQuery": {"term": "q"}, "organicResults": [
            {"url": f"https://r{i}.test", "title": f"T{i}", "description": "d", "position": i} for i in range(1, 9)]}]
        result = apify.fetch("search", "dental clinic jaipur", state_root=self.root, limit=5)
        self.assertTrue(result.ok)
        self.assertEqual(self.runs[0]["actor"], "apify~google-search-scraper")
        self.assertEqual(self.runs[0]["payload"], {"queries": "dental clinic jaipur", "maxPagesPerQuery": 1})
        self.assertEqual(len(result.data), 5)
        self.assertEqual(set(result.data[0]), {"url", "title", "description", "position"})

    def test_a_search_with_no_results_is_a_failure_so_the_next_rung_gets_a_turn(self):
        self.items = [{"searchQuery": {"term": "q"}, "organicResults": []}]
        result = apify.fetch("search", "zzzz", state_root=self.root)
        self.assertFalse(result.ok)
        self.assertEqual(result.error_kind, "empty_or_js")

    def test_the_ledger_takes_apifys_own_number_over_its_count(self):
        """The old ledger read 0/15 used while the accounts had really spent $6.20."""
        live = {"t1": 3.545, "t2": 2.648}
        self.patch(apify, "_limits", lambda tok: {"used": live[tok], "cycle_start": "2026-09-16T00:00:00.000Z",
                                                  "resets_on": "2099-10-16"})
        self.assertTrue(apify.sync_budget(self.root))
        budget = state.load_budget(self.root)
        self.assertEqual(budget["apify"]["accounts"]["1"]["used"], 3.545)
        self.assertEqual(budget["apify"]["accounts"]["1"]["resets_on"], "2099-10-16")
        self.assertAlmostEqual(state.account_remaining(budget, "apify", "2"), 2.352)
        self.assertEqual(budget["apify"]["used"], 6.193)

    def test_an_account_apify_refused_stays_benched_until_its_cycle_turns(self):
        budget = state.load_budget(self.root)
        state.exhaust_account(budget, "apify", "1", self.root)
        self.patch(apify, "_limits", lambda tok: {"used": 1.0, "cycle_start": "2026-09-16T00:00:00.000Z",
                                                  "resets_on": "2099-10-16"})
        apify.sync_budget(self.root)
        self.assertLessEqual(state.account_remaining(state.load_budget(self.root), "apify", "1"), 0)

    def test_a_run_is_priced_from_its_charged_events(self):
        run = {"usageTotalUsd": 0.0001, "chargedEventCounts": {"apify-default-dataset-item": 10, "apify-actor-start": 1,
                                                                 "tiered": 2},
               "pricingInfo": {"pricingPerEvent": {"actorChargeEvents": {
                   "apify-default-dataset-item": {"eventPriceUsd": 0.00075},
                   "apify-actor-start": {"eventPriceUsd": 0.00005},
                   "tiered": {"eventTieredPricingUsd": {"FREE": {"tieredEventPriceUsd": 0.01}}}}}}}
        self.assertAlmostEqual(apify._run_usd(run), 0.02755)
        self.assertEqual(apify._run_usd({"usageTotalUsd": 0.006}), 0.006)


# --------------------------------------------------------------------------
# scrapegraph v2
# --------------------------------------------------------------------------

class TestScrapegraph(Case):
    def setUp(self):
        super().setUp()
        os.environ["SGAI_API_KEY"] = "sgai-test"
        self.sent = []
        self.answer = (200, {})

        def fake_call(path, body, api_key):
            self.sent.append((path, body, api_key))
            return self.answer

        self.patch(scrapegraph, "_call", fake_call)

    def test_nothing_about_it_says_not_implemented_any_more(self):
        self.assertEqual(scrapegraph.available(self.root), (True, "API key present"))
        self.assertTrue(scrapegraph.BASE.startswith("https://v2-api.scrapegraphai.com/"))

    def test_a_page_read_asks_for_markdown_and_costs_one_credit(self):
        self.answer = (200, {"results": {"markdown": {"data": ["# Title\n\nbody"]}}, "metadata": {"contentType": "text/html"}})
        result = scrapegraph.fetch("rendered_page", "https://a.test", state_root=self.root)
        path, body, key = self.sent[0]
        self.assertEqual((path, key), ("/scrape", "sgai-test"))
        self.assertEqual(body["formats"], [{"type": "markdown"}])
        self.assertEqual(body["fetchConfig"], {"mode": "js"})
        self.assertEqual((result.ok, result.cost, result.content), (True, 1.0, "# Title\n\nbody"))

    def test_a_hard_page_turns_stealth_on_and_is_priced_for_it(self):
        self.answer = (200, {"results": {"markdown": {"data": ["x"]}}})
        result = scrapegraph.fetch("hard_page", "https://a.test", state_root=self.root, stealth=True, wait_for=99999)
        self.assertEqual(self.sent[0][1]["fetchConfig"], {"mode": "js", "stealth": True, "wait": 30000})
        self.assertEqual(result.cost, 6.0)
        self.assertEqual(scrapegraph.cost_for("rendered_page", stealth=True), 6.0)

    def test_search_is_capped_at_five_results_and_billed_per_result_returned(self):
        self.answer = (200, {"results": [{"url": "https://r.test", "title": "R", "content": "c" * 900}] * 3})
        result = scrapegraph.fetch("search", "some query", state_root=self.root, limit=10)
        self.assertEqual(self.sent[0][:2], ("/search", {"query": "some query", "numResults": 5}))
        self.assertEqual(scrapegraph.cost_for("search", limit=10), 10.0)
        self.assertEqual(result.cost, 6.0)
        self.assertEqual(len(result.data[0]["description"]), 300)
        self.assertEqual(set(result.data[0]), {"url", "title", "description", "content"})

    def test_extract_sends_the_prompt_and_schema(self):
        self.answer = (200, {"json": {"title": "T"}})
        schema = {"prompt": "the title", "schema": {"type": "object"}}
        result = scrapegraph.fetch("extract", "https://a.test", state_root=self.root, schema=schema)
        path, body, _ = self.sent[0]
        self.assertEqual(path, "/extract")
        self.assertEqual((body["prompt"], body["schema"]), ("the title", {"type": "object"}))
        self.assertEqual((result.data["extracted"], result.cost), ({"title": "T"}, 5.0))

    def test_a_refused_key_is_our_problem_not_a_site_block(self):
        self.answer = (403, {"error": {"type": "auth_invalid_key", "message": "Invalid or deprecated API key"}})
        result = scrapegraph.fetch("rendered_page", "https://a.test", state_root=self.root)
        self.assertEqual((result.error_kind, result.cost), ("no_key", 0.0))
        self.assertIn("deprecated", result.error)

    def test_out_of_credits_is_quota_and_costs_nothing(self):
        self.answer = (402, {"error": "insufficient_credits", "message": "You have run out of credits."})
        result = scrapegraph.fetch("rendered_page", "https://a.test", state_root=self.root)
        self.assertEqual((result.error_kind, result.cost), ("quota", 0.0))

    def test_the_ledger_takes_scrapegraphs_own_balance(self):
        self.answer = (200, {"remaining": 497, "used": 3, "plan": "Free Plan"})
        self.assertTrue(scrapegraph.sync_budget(self.root))
        self.assertEqual(state.load_budget(self.root)["scrapegraph"]["used"], 3)


# --------------------------------------------------------------------------
# firecrawl: several accounts
# --------------------------------------------------------------------------

class TestFirecrawlAccounts(Case):
    def serve(self, answers):
        """answers: key -> 'ok' or an error kind. Records the keys tried."""
        tried = []

        def fake_one(job, url, api_key, opts):
            tried.append(api_key)
            if answers[api_key] == "ok":
                return won("firecrawl", job, url, content="page", cost=1.0)
            return lost("firecrawl", job, url, "Insufficient credits", answers[api_key])

        self.patch(firecrawl, "_fetch_one", fake_one)
        return tried

    def test_one_key_behaves_as_it_always_did_and_keeps_what_was_already_used(self):
        os.environ["FIRECRAWL_API_KEY"] = "k1"
        self.set_budget("firecrawl", used=400)
        tried = self.serve({"k1": "ok"})
        result = firecrawl.fetch("static_html", "https://a.test", state_root=self.root)
        self.assertTrue(result.ok)
        budget = state.load_budget(self.root)
        self.assertEqual(list(budget["firecrawl"]["accounts"]), ["1"], "a slot was invented for a key that is not there")
        self.assertEqual(budget["firecrawl"]["accounts"]["1"]["used"], 401)
        self.assertEqual(state.remaining(budget, "firecrawl"), 599)
        self.assertEqual(tried, ["k1"])

    def test_an_account_out_of_credits_hands_the_call_to_the_next_one(self):
        os.environ["FIRECRAWL_API_KEY"] = "k1"
        os.environ["FIRECRAWL_API_KEY_2"] = "k2"
        tried = self.serve({"k1": "paywall", "k2": "ok"})
        result = firecrawl.fetch("static_html", "https://a.test", state_root=self.root)
        self.assertTrue(result.ok)
        self.assertEqual(tried, ["k1", "k2"])
        budget = state.load_budget(self.root)
        self.assertLessEqual(state.account_remaining(budget, "firecrawl", "1"), 0)
        self.assertEqual(budget["firecrawl"]["accounts"]["2"]["used"], 1)
        # Next call does not even try the spent account.
        firecrawl.fetch("static_html", "https://b.test", state_root=self.root)
        self.assertEqual(tried, ["k1", "k2", "k2"])

    def test_every_account_out_is_a_quota_problem_not_a_week_long_bench_of_the_site(self):
        from providers.base import HARD_FAIL_KINDS
        os.environ["FIRECRAWL_API_KEY"] = "k1"
        os.environ["FIRECRAWL_API_KEY_2"] = "k2"
        self.serve({"k1": "paywall", "k2": "paywall"})
        result = firecrawl.fetch("static_html", "https://a.test", state_root=self.root)
        self.assertEqual(result.error_kind, "quota")
        self.assertNotIn(result.error_kind, HARD_FAIL_KINDS)

    def test_a_site_block_is_not_mistaken_for_an_empty_account(self):
        os.environ["FIRECRAWL_API_KEY"] = "k1"
        os.environ["FIRECRAWL_API_KEY_2"] = "k2"
        tried = self.serve({"k1": "blocked_403", "k2": "ok"})
        result = firecrawl.fetch("static_html", "https://a.test", state_root=self.root)
        self.assertEqual(result.error_kind, "blocked_403")
        self.assertEqual(tried, ["k1"], "rotated accounts on an error that was not about credit")


# --------------------------------------------------------------------------
# low-credit warnings
# --------------------------------------------------------------------------

class TestLowCredit(Case):
    def test_under_ten_percent_is_low_and_free_tools_never_are(self):
        self.set_budget("firecrawl", used=950)
        budget = state.load_budget(self.root)
        self.assertEqual(state.low_credit(budget, "firecrawl"), (50.0, 1000.0))
        self.assertIsNone(state.low_credit(budget, "scrapegraph"))
        self.assertIsNone(state.low_credit(budget, "local_static"))
        # Sub-accounts are judged on their total: one spent account is not "low".
        state.charge_account(budget, "apify", "1", 5, self.root)
        self.assertIsNone(state.low_credit(state.load_budget(self.root), "apify"))

    def test_a_batch_the_paid_rungs_cannot_cover_is_refused_up_front(self):
        self.set_budget("firecrawl", used=990)
        self.set_budget("scrapegraph", used=480)
        fc = Fake("firecrawl", ["search"], cost=1)
        sg = Fake("scrapegraph", ["search"], cost=10)
        r = self.router({"firecrawl": fc, "scrapegraph": sg}, {"search": ["websearch", "firecrawl", "scrapegraph"]})
        covered, notes = r.preflight("search", 300, "any query")
        self.assertFalse(covered)
        self.assertIn("cover 12 of 300", notes[0])
        self.assertIn("stops at call 13", notes[0])
        self.assertEqual(fc.calls + sg.calls, [], "a preflight spent something")
        self.assertTrue(r.preflight("search", 12, "any query")[0])

    def test_a_batch_with_a_free_rung_is_covered_but_names_the_thin_fallback(self):
        self.set_budget("firecrawl", used=1000)
        free = Fake("local_static", ["static_html"])
        fc = Fake("firecrawl", ["static_html"], cost=1)
        r = self.router({"local_static": free, "firecrawl": fc}, {"static_html": ["local_static", "firecrawl"]})
        covered, notes = r.preflight("static_html", 500, "https://a.test")
        self.assertTrue(covered)
        self.assertTrue(any("firecrawl: covers 0 of 500" in note for note in notes))

    def test_nothing_usable_is_said_plainly(self):
        self.set_budget("firecrawl", used=1000)
        r = self.router({"firecrawl": Fake("firecrawl", ["search"], cost=1)}, {"search": ["websearch", "firecrawl"]})
        covered, notes = r.preflight("search", 10, "q")
        self.assertFalse(covered)
        self.assertIn("nothing can run search", notes[0])

    def test_a_batch_is_warned_once_when_it_leans_on_a_nearly_empty_provider(self):
        self.set_budget("firecrawl", used=960)
        fc = Fake("firecrawl", ["static_html"], cost=1)
        r = self.router({"firecrawl": fc}, {"static_html": ["firecrawl"]})
        for n in range(3):
            r.run("static_html", f"https://a.test/{n}")
        self.assertEqual(len(self.warnings), 1, "one warning per provider per batch, not one per call")
        self.assertIn("firecrawl is nearly out", self.warnings[0])

    def test_a_healthy_or_free_provider_warns_about_nothing(self):
        free = Fake("local_static", ["static_html"])
        fc = Fake("firecrawl", ["static_html"], cost=1)
        r = self.router({"local_static": free, "firecrawl": fc}, {"static_html": ["firecrawl"]})
        r.run("static_html", "https://a.test")
        self.assertEqual(self.warnings, [])

    def test_status_prints_a_warning_block_for_a_provider_that_is_out(self):
        import scrape
        self.set_budget("firecrawl", used=1000)
        os.environ["CLAUDE_SCRAPE_HOME"] = str(self.root)
        self.addCleanup(os.environ.pop, "CLAUDE_SCRAPE_HOME", None)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = scrape.main(["status", "--no-sync"])
        text = out.getvalue()
        self.assertEqual(code, 0)
        self.assertIn("WARNINGS", text)
        self.assertRegex(text, r"firecrawl\s+OUT: 0 of 1000 left")
        self.assertNotIn("scrapegraph     LOW", text)


if __name__ == "__main__":
    unittest.main()
