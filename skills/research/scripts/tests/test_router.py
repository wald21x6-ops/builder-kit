"""Router tests. Stdlib unittest, no network, no real keys.

    python -m unittest discover -s tests -v      (from scripts/)

Every provider is stubbed. A test that reaches the internet is a test that fails
on a train, so nothing here opens a socket.
"""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import state  # noqa: E402
from providers.base import lost, won  # noqa: E402
from router import NO_BROWSER_AFTER, Router  # noqa: E402


class FakeProvider:
    """A provider that answers however the test wants."""

    def __init__(self, name, jobs, cost=0.0, result="ok", reason="ready"):
        self.NAME = name
        self.CAPABILITIES = set(jobs)
        self.COST_PER_CALL = {job: cost for job in jobs}
        self.result = result
        self.reason = reason
        self.calls = []

    def available(self, root=None):
        return (self.result != "down"), self.reason

    def fetch(self, job, url, **opts):
        self.calls.append((job, url))
        if self.result == "ok":
            return won(self.NAME, job, url, content="hello",
                       cost=self.COST_PER_CALL.get(job, 0.0))
        if self.result == "boom":
            raise RuntimeError("provider exploded")
        return lost(self.NAME, job, url, "nope", self.result)


class RouterCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        state.ensure_state(self.root)
        self.addCleanup(self.tmp.cleanup)

    def router(self, providers, routes=None):
        r = Router(root=self.root, loader=lambda n: providers.get(n))
        if routes:
            r.config["routes"] = routes
        return r


class TestLadder(RouterCase):
    def test_free_rung_wins_and_paid_is_never_called(self):
        free = FakeProvider("local_static", ["static_html"], cost=0)
        paid = FakeProvider("firecrawl", ["static_html"], cost=5)
        r = self.router({"local_static": free, "firecrawl": paid},
                        {"static_html": ["local_static", "firecrawl"]})
        final, attempts = r.run("static_html", "https://a.test")
        self.assertTrue(final.ok)
        self.assertEqual(final.provider, "local_static")
        self.assertEqual(paid.calls, [], "paid rung ran while a free one worked")
        self.assertEqual(len(attempts), 1)

    def test_escalates_when_the_free_rung_fails(self):
        free = FakeProvider("local_static", ["static_html"], result="error")
        paid = FakeProvider("firecrawl", ["static_html"], cost=5)
        r = self.router({"local_static": free, "firecrawl": paid},
                        {"static_html": ["local_static", "firecrawl"]})
        final, attempts = r.run("static_html", "https://b.test")
        self.assertTrue(final.ok)
        self.assertEqual(final.provider, "firecrawl")
        self.assertEqual(len(attempts), 2)

    def test_a_crashing_provider_is_one_bad_rung_not_a_dead_router(self):
        boom = FakeProvider("local_static", ["static_html"], result="boom")
        paid = FakeProvider("firecrawl", ["static_html"])
        r = self.router({"local_static": boom, "firecrawl": paid},
                        {"static_html": ["local_static", "firecrawl"]})
        final, _ = r.run("static_html", "https://c.test")
        self.assertTrue(final.ok)
        self.assertEqual(final.provider, "firecrawl")

    def test_no_usable_rung_reports_every_reason(self):
        down = FakeProvider("firecrawl", ["static_html"], result="down", reason="no key")
        r = self.router({"firecrawl": down}, {"static_html": ["firecrawl"]})
        final, attempts = r.run("static_html", "https://d.test")
        self.assertFalse(final.ok)
        self.assertEqual(final.error_kind, "no_provider")
        self.assertIn("no key", final.error)
        self.assertEqual(attempts, [])


class TestBudget(RouterCase):
    def test_provider_at_quota_is_skipped_and_the_ladder_falls_through(self):
        budget = state.load_budget(self.root)
        budget["firecrawl"]["used"] = budget["firecrawl"]["monthly_quota"]
        state.save_budget(budget, self.root)

        paid = FakeProvider("firecrawl", ["static_html"], cost=5)
        other = FakeProvider("scrapegraph", ["static_html"], cost=1)
        r = self.router({"firecrawl": paid, "scrapegraph": other},
                        {"static_html": ["firecrawl", "scrapegraph"]})
        final, _ = r.run("static_html", "https://e.test")
        self.assertEqual(paid.calls, [], "spent provider was called anyway")
        self.assertEqual(final.provider, "scrapegraph")

    def test_only_successful_calls_are_charged(self):
        paid = FakeProvider("firecrawl", ["static_html"], cost=5, result="error")
        r = self.router({"firecrawl": paid}, {"static_html": ["firecrawl"]})
        r.run("static_html", "https://f.test")
        self.assertEqual(state.load_budget(self.root)["firecrawl"]["used"], 0)

    def test_month_rollover_zeroes_used(self):
        budget = state.load_budget(self.root)
        budget["firecrawl"]["used"] = 900
        budget["firecrawl"]["resets_on"] = "2026-01-01"
        state.save_budget(budget, self.root)
        fresh = state.load_budget(self.root, today=date(2026, 3, 5))
        self.assertEqual(fresh["firecrawl"]["used"], 0)
        self.assertEqual(fresh["firecrawl"]["resets_on"], "2026-04-01")

    def test_every_call_is_logged_with_its_cost(self):
        paid = FakeProvider("firecrawl", ["static_html"], cost=5)
        r = self.router({"firecrawl": paid}, {"static_html": ["firecrawl"]})
        r.run("static_html", "https://g.test")
        rows = state.read_log(self.root)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["cost"], 5)
        self.assertTrue(rows[0]["ok"])


class TestDomainMemory(RouterCase):
    def test_a_403_benches_every_browser_rung_on_that_domain(self):
        """The blocked_403 lesson: an IP block is not a JavaScript problem, so a
        headless browser on the same laptop inherits the same block."""
        self.assertIn("blocked_403", NO_BROWSER_AFTER)
        browser = FakeProvider("local_render", ["hard_page"], result="blocked_403")
        paid = FakeProvider("firecrawl", ["hard_page"], cost=5)
        r = self.router({"local_render": browser, "firecrawl": paid},
                        {"hard_page": ["local_render", "firecrawl"]})

        r.run("hard_page", "https://blocked.test/x")
        self.assertEqual(len(browser.calls), 1)

        r2 = self.router({"local_render": browser, "firecrawl": paid},
                         {"hard_page": ["local_render", "firecrawl"]})
        self.assertNotIn("local_render", r2.ladder("hard_page", "https://blocked.test/y"))
        r2.run("hard_page", "https://blocked.test/y")
        self.assertEqual(len(browser.calls), 1, "browser retried after an IP block")

    def test_what_worked_last_time_goes_first(self):
        a = FakeProvider("local_static", ["static_html"])
        b = FakeProvider("local_render", ["static_html"])
        r = self.router({"local_static": a, "local_render": b},
                        {"static_html": ["local_static", "local_render"]})
        state.record_success(r.domains, "https://known.test/p", "local_render")
        state.save_domains(r.domains, self.root)

        r2 = self.router({"local_static": a, "local_render": b},
                         {"static_html": ["local_static", "local_render"]})
        self.assertEqual(r2.ladder("static_html", "https://known.test/q")[0], "local_render")


class RateLimited(FakeProvider):
    """429s the first `fails` calls, with an optional Retry-After hint."""

    def __init__(self, name, jobs, fails=99, retry_after=None, message="Rate limit exceeded"):
        super().__init__(name, jobs)
        self.fails, self.retry_after, self.message = fails, retry_after, message

    def fetch(self, job, url, **opts):
        self.calls.append((job, url))
        if len(self.calls) <= self.fails:
            hint = {"retry_after": self.retry_after} if self.retry_after else None
            return lost(self.NAME, job, url, self.message, "blocked_429", data=hint)
        return won(self.NAME, job, url, content="hello")


class TestRateLimit(RouterCase):
    """2026-09-27: 20 rate-limited searches each got a week-long bench entry keyed
    on the query text, and the re-run found no provider at all."""

    def router(self, providers, routes=None):
        r = super().router(providers, routes)
        self.waits = []
        r.sleep = self.waits.append
        return r

    def test_a_429_search_benches_nothing_and_the_next_plan_still_has_firecrawl(self):
        fc = RateLimited("firecrawl", ["search"], retry_after="7")
        r = self.router({"firecrawl": fc}, {"search": ["websearch", "firecrawl"]})
        final, attempts = r.run("search", "acme roofing atlanta")

        self.assertEqual(final.error_kind, "blocked_429")
        self.assertEqual(len(fc.calls), 2, "429 should be retried exactly once")
        self.assertEqual(self.waits, [7.0], "Retry-After was not honoured")
        self.assertEqual(state.load_domains(self.root), {})

        r2 = self.router({"firecrawl": fc}, {"search": ["websearch", "firecrawl"]})
        usable = [s.provider for s in r2.plan("search", "acme roofing atlanta") if s.usable]
        self.assertEqual(usable, ["firecrawl"])

    def test_a_retry_that_wins_is_the_answer(self):
        fc = RateLimited("firecrawl", ["search"], fails=1)
        r = self.router({"firecrawl": fc}, {"search": ["firecrawl"]})
        final, attempts = r.run("search", "acme roofing atlanta")
        self.assertTrue(final.ok)
        self.assertEqual(len(attempts), 2)
        self.assertEqual(self.waits, [10.0])
        self.assertEqual(state.load_domains(self.root), {}, "a search wrote domain memory")

    def test_a_429_on_a_url_does_not_bench_the_domain(self):
        fc = RateLimited("firecrawl", ["static_html"])
        r = self.router({"firecrawl": fc}, {"static_html": ["firecrawl"]})
        r.run("static_html", "https://busy.test/a")
        r2 = self.router({"firecrawl": fc}, {"static_html": ["firecrawl"]})
        self.assertIn("firecrawl", r2.ladder("static_html", "https://busy.test/b"))

    def test_wait_comes_from_the_message_and_is_capped(self):
        from router import RETRY_429_MAX_S, _retry_after
        said = lost("firecrawl", "search", "q", "Rate limit exceeded ... please retry after 23s, resets at", "blocked_429")
        self.assertEqual(_retry_after(said), 23.0)
        huge = lost("firecrawl", "search", "q", "x", "blocked_429", data={"retry_after": "3600"})
        self.assertEqual(_retry_after(huge), RETRY_429_MAX_S)
        dated = lost("firecrawl", "search", "q", "x", "blocked_429",
                     data={"retry_after": "Wed, 21 Oct 2026 07:28:00 GMT"})
        self.assertEqual(_retry_after(dated), 10.0)


class TestApifyAccountRotation(RouterCase):
    """Three Apify logins, spent in order. The whole point is that running out
    of one account does not lose the job."""

    def setUp(self):
        super().setUp()
        import providers.apify as apify
        self.apify = apify
        for _, names in apify.SLOTS:
            for n in names:
                os.environ.pop(n, None)
        self.addCleanup(self._clear_env)
        # No socket: Apify's balance endpoint is "unreachable", so fetch falls
        # back to the local per-account count -- which is what these tests pin.
        real = (apify._limits, apify._run_once)
        self.addCleanup(lambda: (setattr(apify, "_limits", real[0]), setattr(apify, "_run_once", real[1])))
        apify._limits = lambda api_token: None

    def _clear_env(self):
        for _, names in self.apify.SLOTS:
            for n in names:
                os.environ.pop(n, None)

    def test_only_configured_slots_are_offered(self):
        os.environ["APIFY_TOKEN"] = "t1"
        os.environ["APIFY_TOKEN_3"] = "t3"
        found = self.apify.accounts(self.root)
        self.assertEqual([slot for slot, _ in found], ["1", "3"])

    def test_available_names_the_slots_that_still_have_budget(self):
        os.environ["APIFY_TOKEN"] = "t1"
        os.environ["APIFY_TOKEN_2"] = "t2"
        budget = state.load_budget(self.root)
        state.exhaust_account(budget, "apify", "1", self.root)

        config = state.load_config(self.root)
        config.setdefault("providers", {}).setdefault("apify", {})["actor"] = "some~actor"
        state.save_config(config, self.root)

        ok, reason = self.apify.available(self.root)
        self.assertTrue(ok)
        self.assertIn("slots 2", reason)

    def test_all_accounts_spent_means_unavailable_not_a_silent_overspend(self):
        os.environ["APIFY_TOKEN"] = "t1"
        config = state.load_config(self.root)
        config.setdefault("providers", {}).setdefault("apify", {})["actor"] = "some~actor"
        state.save_config(config, self.root)

        budget = state.load_budget(self.root)
        for slot in ("1", "2", "3"):
            state.exhaust_account(budget, "apify", slot, self.root)

        ok, reason = self.apify.available(self.root)
        self.assertFalse(ok)
        self.assertIn("out of budget", reason)

    def test_a_spent_account_is_skipped_and_the_next_one_does_the_work(self):
        os.environ["APIFY_TOKEN"] = "t1"
        os.environ["APIFY_TOKEN_2"] = "t2"
        budget = state.load_budget(self.root)
        state.exhaust_account(budget, "apify", "1", self.root)

        used_tokens = []

        def fake_run(actor, api_token, payload, **limits):
            used_tokens.append(api_token)
            return [{"row": 1}], 0, "", 0.0

        self.apify._run_once = fake_run
        result = self.apify.fetch("listing_bulk", "https://maps.test",
                                  state_root=self.root, actor="x~y")
        self.assertTrue(result.ok)
        self.assertEqual(used_tokens, ["t2"], "did not skip the spent account")
        self.assertEqual(result.data["account"], "2")

    def test_out_of_credit_mid_call_rotates_to_the_next_account(self):
        os.environ["APIFY_TOKEN"] = "t1"
        os.environ["APIFY_TOKEN_2"] = "t2"
        seen = []

        def fake_run(actor, api_token, payload, **limits):
            seen.append(api_token)
            if api_token == "t1":
                return None, 402, "Monthly usage limit exceeded", 0.0
            return [{"row": 1}], 0, "", 0.0

        self.apify._run_once = fake_run
        result = self.apify.fetch("listing_bulk", "https://maps.test",
                                  state_root=self.root, actor="x~y")
        self.assertTrue(result.ok)
        self.assertEqual(seen, ["t1", "t2"])
        self.assertEqual(result.data["account"], "2")

        # And slot 1 is remembered as spent, so the next run skips it outright.
        budget = state.load_budget(self.root)
        self.assertLessEqual(state.account_remaining(budget, "apify", "1"), 0)

    def test_a_real_failure_does_not_bill_three_accounts(self):
        """An actor crash repeats on every account. Rotating would just pay for
        the same error twice more."""
        os.environ["APIFY_TOKEN"] = "t1"
        os.environ["APIFY_TOKEN_2"] = "t2"
        seen = []

        def fake_run(actor, api_token, payload, **limits):
            seen.append(api_token)
            return None, 400, "actor input invalid", 0.0

        self.apify._run_once = fake_run
        result = self.apify.fetch("listing_bulk", "https://maps.test",
                                  state_root=self.root, actor="x~y")
        self.assertFalse(result.ok)
        self.assertEqual(seen, ["t1"], "rotated on an error that was not about credit")

    def test_each_account_keeps_its_own_counter(self):
        budget = state.load_budget(self.root)
        state.charge_account(budget, "apify", "2", 3, self.root)
        budget = state.load_budget(self.root)
        self.assertEqual(state.account_remaining(budget, "apify", "1"), 5)
        self.assertEqual(state.account_remaining(budget, "apify", "2"), 2)
        # The provider total is the sum, so `status` stays honest.
        self.assertEqual(state.remaining(budget, "apify"), 12)


if __name__ == "__main__":
    unittest.main()
