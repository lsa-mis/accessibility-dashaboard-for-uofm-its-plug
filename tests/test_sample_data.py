"""Checks for the sample data: the made-up account (sample_portfolio.py), the
stand-in for the Siteimprove API (stand_in_api.py), the generator
(make_sample_data.py) and the rules that keep sample data and real data apart
(sample_data.py). The last class looks at the data/ folder of this repository."""

import base64
import collections
import copy
import csv
import gzip
import hashlib
import io
import json
import math
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit

from support import ROOT, SettingsCase

import dashboard_config
import fetch_siteimprove as fetch
import make_sample_data
import progress_history as history
import requests
import sample_data
import sample_portfolio
import stand_in_api
import update_site_tags as site_tags
from sample_portfolio import Portfolio

END = date(2026, 12, 15)
NIGHT = datetime(2026, 12, 15, 7, 30, tzinfo=timezone.utc)   # a collection on the last day of the story
SMALL = {"weeks": 1, "sites": sample_portfolio.MINIMUM_SITES, "seed": 7}
DATA = ROOT / "data"
# One of each special kind; every other site is "ordinary". The site that is
# only in the export comes on top of the size the account was asked for.
SPECIAL_KINDS = {"junk": 1, "hidden": 5, "never": 2, "failed": 2, "stale": 2, "pending": 2, "no_pdfs": 2,
                 "no_spelling": 1, "untagged": 2, "new": 3, "retired": 1, "export_only": 1}
TARGET_CONFORMANCE = ("a", "aa", "aria")
SITE_REQUESTS = (
    "/a11y/overview/site_target/overview", "/a11y/issue_kinds/confirmed/issues", "/a11y/issue_kinds/passed/issues",
    "/a11y/validation/pdfs", "/quality_assurance/spelling/misspellings",
    "/quality_assurance/spelling/potential_misspellings", "/quality_assurance/spelling/pages", "/content/crawl",
)


def at(portfolio, share):
    """The night of a collection, `share` of the way through the account's story."""
    day = portfolio.start + timedelta(days=round(share * (portfolio.end - portfolio.start).days))
    return datetime.combine(day, time(7, 30), timezone.utc)


def scanned(portfolio, site, when):
    """True when Siteimprove would have results for the site at that moment."""
    return (site.scored and portfolio.in_api(site, when) and not portfolio.never_scanned(site, when)
            and not portfolio.scan_failed(site, when))


def with_points(portfolio, site, when):
    """One site's issue rows after the fetch has put points on them."""
    issues = copy.deepcopy(portfolio.issues(site, when))
    passed = {row["rule_id"]: row["occurrences"] for row in portfolio.passed(site, when)}
    fetch.add_points(issues, passed, portfolio.target(site, when))
    return issues


def snapshot(day, sample=False):
    """The least a sites.json needs for the history to accept it."""
    return {
        "generated_at": f"{day}T07:15:00+00:00", "in_progress": False, "collection_complete": True,
        **({"sample": True} if sample else {}),
        "sites": [{"id": 1, "url": "https://one.example.edu", "site_name": "One", "tags": [],
                   "target_percentage": 97.5, "pages": 10, "scan_status": "ok"}],
    }


def build(out, end=END, **changes):
    """Build a small account's sample data without the progress lines."""
    with redirect_stdout(io.StringIO()):
        return make_sample_data.build(out, end, **{**SMALL, **changes})


def files_in(folder):
    return {path.relative_to(folder).as_posix(): path.read_bytes() for path in sorted(folder.rglob("*")) if path.is_file()}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


class PortfolioTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.portfolio = Portfolio(end=END)   # the account the template's own data/ is built from
        cls.small = Portfolio(end=END, **SMALL)

    def kind(self, name):
        return [site for site in self.portfolio.sites if site.kind == name]

    def test_same_arguments_give_the_same_account(self):
        def everything(portfolio):
            return [portfolio.listing(NIGHT), portfolio.export_bytes(NIGHT)] + [
                [answer(site, NIGHT) for answer in (portfolio.target, portfolio.issues, portfolio.passed,
                                                    portfolio.pdfs, portfolio.spelling, portfolio.crawl)]
                for site in portfolio.sites if scanned(portfolio, site, NIGHT)]

        self.assertEqual(everything(Portfolio(end=END)), everything(self.portfolio))
        other = Portfolio(seed=sample_portfolio.DEFAULT_SEED + 1, end=END)
        self.assertNotEqual(other.listing(NIGHT), self.portfolio.listing(NIGHT), "another seed is another account")

    def test_nothing_in_the_account_is_real(self):
        for portfolio in (self.portfolio, self.small):
            for site in portfolio.sites:
                host = urlsplit(site.url).hostname
                self.assertTrue(host == "example.edu" or host.endswith(".example.edu"), site.url)
                self.assertGreater(site.id, 99_900_100_000, "far above any id Siteimprove has handed out")
            for unique in ("id", "url", "name"):
                values = [getattr(site, unique) for site in portfolio.sites]
                self.assertEqual(len(values), len(set(values)), f"every site has its own {unique}")
            text = portfolio.export_bytes(NIGHT).decode("utf-16")
            self.assertNotIn("@", text, "no e-mail addresses")
            people = {row["Users with access"] for row in csv.DictReader(io.StringIO(text), delimiter="\t")}
            self.assertEqual(people, {sample_portfolio.USERS_PLACEHOLDER}, "no names of people")

    def test_every_awkward_case_is_in_the_account(self):
        for portfolio in (self.portfolio, self.small):
            kinds = collections.Counter(site.kind for site in portfolio.sites)
            ordinary = kinds.pop("ordinary")
            self.assertEqual(dict(kinds), SPECIAL_KINDS)
            self.assertEqual(ordinary + sum(SPECIAL_KINDS.values()), portfolio.size + 1)
            self.assertGreaterEqual(ordinary, 3, "three ordinary sites are being scanned at any moment")

    def test_size_and_length_are_limited(self):
        for arguments in ({"sites": sample_portfolio.MINIMUM_SITES - 1}, {"sites": sample_portfolio.MAXIMUM_SITES + 1},
                          {"weeks": 0}):
            with self.subTest(**arguments), self.assertRaises(ValueError):
                Portfolio(end=END, **arguments)
        largest = Portfolio(sites=sample_portfolio.MAXIMUM_SITES, end=END)
        self.assertEqual(len(largest.sites), sample_portfolio.MAXIMUM_SITES + 1, "there are enough invented names")

    def test_scores_follow_the_points_arithmetic(self):
        portfolio, explained, unexplained = self.portfolio, 0, 0
        for share in (0, 0.5, 1):
            when = at(portfolio, share)
            for site in portfolio.sites:
                if not scanned(portfolio, site, when) or site.kind == "pending":
                    continue
                issues = with_points(portfolio, site, when)
                counted = [issue for issue in issues
                           if issue["conformance"] in TARGET_CONFORMANCE and issue["rule_id"] not in (113,)]
                for issue in issues:
                    if issue not in counted:
                        self.assertIsNone(issue["points_you_can_gain"], "outside the site target, or never scored")
                score, target_score = portfolio.scores(site, when)
                self.assertLessEqual(score, target_score)
                self.assertLess(target_score, 100, "every site fails some AAA or best-practice check")
                if site.mismatch:
                    unexplained += 1
                    continue
                with self.subTest(site=site.name, share=share):
                    points = [issue["points_you_can_gain"] for issue in counted]
                    self.assertNotIn(None, points)
                    # Each row is rounded to the hundredth, and so are the two scores.
                    self.assertAlmostEqual(sum(points), portfolio.gap(site, when), delta=0.02 + 0.005 * len(points))
                explained += 1
        self.assertGreater(explained, 250)
        self.assertTrue(0 < unexplained < explained / 5, "a few sites do not add up, as in a real account")

    def test_a_site_without_a_target_reports_zeros(self):
        for site in self.kind("pending"):
            target = self.portfolio.target(site, NIGHT)
            self.assertGreater(target["accessibility_dci_score"], 0)
            self.assertEqual((target["accessibility_dci_target_score"], target["site_target_percentage"]), (0, 0))
        site = self.kind("ordinary")[0]
        target = self.portfolio.target(site, NIGHT)
        self.assertAlmostEqual(target["site_target_percentage"], target["accessibility_dci_score"]
                               / target["accessibility_dci_target_score"] * 100, delta=0.02)

    def test_the_account_changes_during_its_story(self):
        portfolio, start, end = self.portfolio, at(self.portfolio, 0), at(self.portfolio, 1)

        def failing(site, when):
            return {row["rule_id"]: row["occurrences"] for row in portfolio.issues(site, when)
                    if row["conformance"] in TARGET_CONFORMANCE}

        seen = collections.Counter()
        for site in self.kind("ordinary"):
            before, after = failing(site, start), failing(site, end)
            seen[site.pace] += 1
            with self.subTest(site=site.name, pace=site.pace):
                if site.pace == "idle":
                    self.assertEqual(after, before)
                elif site.pace == "worse":
                    self.assertEqual(len(after), len(before) + 1, "one new problem arrived with new content")
                else:
                    self.assertLessEqual(after.keys(), before.keys(), "nothing new")
                    self.assertTrue(all(after[rule] <= before[rule] for rule in after), "and nothing got worse")
                if site.pace == "finish":
                    self.assertEqual(after, {}, "everything in the site target is fixed")
                    score, target_score = portfolio.scores(site, end)
                    self.assertEqual(score, target_score)
        self.assertEqual(set(seen), {"idle", "steady", "release", "finish", "worse"})

        def in_api(when):
            return {site.id for site in portfolio.sites if portfolio.in_api(site, when)}

        added, retired = {site.id for site in self.kind("new")}, {site.id for site in self.kind("retired")}
        self.assertFalse(added & in_api(start))
        self.assertLessEqual(added, in_api(end))
        self.assertLessEqual(retired, in_api(start))
        self.assertFalse(retired & in_api(end))

    def test_the_export_is_older_than_the_account(self):
        portfolio, end = self.portfolio, at(self.portfolio, 1)
        exported = {row["id"] for row in portfolio.export_rows(end)}
        newest = max(self.kind("new"), key=lambda site: site.created)
        self.assertTrue(portfolio.in_api(newest, end))
        self.assertNotIn(newest.id, exported, "created after the export was downloaded")
        self.assertTrue(portfolio.never_scanned(newest, end), "and not scanned yet")
        only = self.kind("export_only")[0]
        self.assertIn(only.id, exported)
        self.assertNotIn(only.id, {row["id"] for row in portfolio.listing(end)})

    def test_the_export_is_a_file_the_import_and_the_fetch_accept(self):
        raw = self.portfolio.export_bytes(NIGHT)
        cleaned, rows, withheld = site_tags.prepare(raw)
        self.assertEqual(cleaned, raw, "already as the import would commit it")
        self.assertEqual(withheld, ["Users with access"])
        site_tags.check_size(site_tags.summarize([], rows))
        expected = self.portfolio.export_rows(NIGHT)
        with tempfile.TemporaryDirectory() as temporary, redirect_stderr(io.StringIO()):
            path = Path(temporary) / "site-tags.csv"
            path.write_bytes(raw)
            by_id, _, _ = fetch.load_site_tag_csv(path)
            inventory = fetch.load_inventory_rows(path)
        self.assertEqual(by_id, {row["id"]: row["tags"] for row in expected}, "untagged sites too")
        self.assertEqual([(row["site_id"], row["name"], row["url"], row["pages"]) for row in inventory],
                         [(row["id"], row["name"], row["url"], row["pages"]) for row in expected])


class StandInTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.portfolio = Portfolio(end=END)
        cls.stand_in = stand_in_api.StandIn(cls.portfolio, NIGHT)

    def kind(self, name):
        return [site for site in self.portfolio.sites if site.kind == name]

    def get(self, path, **query):
        return self.stand_in.answer(path, {name: str(value) for name, value in query.items()})

    def test_ping_and_unknown_addresses(self):
        status, body = self.get("/ping/account")
        self.assertEqual(status, 200)
        self.assertIn("not Siteimprove", body["message"])
        self.assertEqual(self.get("/v2/ping/account/")[0], 200, "with the API root's /v2 and a trailing slash")
        for path in ("/", "/nothing", "/sites/abc", "/sites/1", f"/sites/{self.kind('ordinary')[0].id}/a11y/overview"):
            with self.subTest(path=path):
                self.assertEqual(self.get(path)[0], 404)

    def test_lists_come_in_pages(self):
        listing = self.portfolio.listing(NIGHT)
        status, first = self.get("/sites", page=1, page_size=10)
        self.assertEqual(status, 200)
        self.assertEqual(first, {"items": listing[:10], "total_items": len(listing),
                                 "total_pages": math.ceil(len(listing) / 10)})
        gathered = []
        for number in range(1, math.ceil(len(listing) / 25) + 1):
            gathered += self.get("/sites", page=number, page_size=25)[1]["items"]
        self.assertEqual(gathered, listing)
        self.assertEqual(self.get("/sites", page=999, page_size=25)[1]["items"], [])
        self.assertEqual(self.get("/sites")[1]["items"], listing[:10], "ten to a page unless asked otherwise")
        self.assertEqual(self.get("/sites", page="two", page_size="many")[1]["items"], listing[:10])

    def test_sites_that_are_not_in_the_api_answer_404(self):
        for site in self.kind("export_only") + self.kind("retired"):
            self.assertEqual(self.get(f"/sites/{site.id}")[0], 404, site.kind)
        earlier = stand_in_api.StandIn(self.portfolio, at(self.portfolio, 0))
        for site in self.kind("new"):
            self.assertEqual(earlier.answer(f"/sites/{site.id}", {})[0], 404, "not created yet")
            self.assertEqual(self.get(f"/sites/{site.id}")[0], 200)

    def test_a_site_that_was_never_scanned_answers_400(self):
        for site in self.kind("never") + self.kind("junk"):
            status, detail = self.get(f"/sites/{site.id}")
            self.assertEqual((status, detail["pages"]), (200, 1 if site.kind == "junk" else 0))
            for request in SITE_REQUESTS:
                with self.subTest(kind=site.kind, request=request):
                    self.assertEqual(self.get(f"/sites/{site.id}{request}")[0], 400)

    def test_an_ordinary_site_answers_every_request_the_fetch_makes(self):
        portfolio = self.portfolio
        site = next(site for site in self.kind("ordinary") if site.pdfs and portfolio.issues(site, NIGHT))
        base = f"/v2/sites/{site.id}"
        status, detail = self.get(base)
        self.assertEqual((status, detail["id"], detail["url"], detail["pages"]), (200, site.id, site.url, site.pages))
        self.assertEqual(set(self.get(base + "/a11y/overview/site_target/overview")[1]),
                         {"accessibility_dci_score", "accessibility_dci_target_score", "site_target_percentage"})
        issues = self.get(base + "/a11y/issue_kinds/confirmed/issues", page_size=100)[1]["items"]
        self.assertEqual(issues, portfolio.issues(site, NIGHT))
        self.assertEqual(set(issues[0]), {"rule_id", "conformance", "difficulty", "occurrences", "pages", "help"})
        passed = {row["rule_id"]: row["occurrences"]
                  for row in self.get(base + "/a11y/issue_kinds/passed/issues", page_size=100)[1]["items"]}
        for found in site.findings:
            failed = portfolio.failed(site, found, NIGHT)
            self.assertEqual(failed + passed.get(found.rule.id, 0), found.checked, "what no longer fails now passes")
        pdfs = self.get(base + "/a11y/validation/pdfs", page_size=1000)[1]
        self.assertEqual(pdfs["total_items"], len(site.pdfs))
        self.assertEqual(set(pdfs["items"][0]), {"id", "title", "url", "issues"})
        for path, count in portfolio.spelling(site, NIGHT).items():
            status, body = self.get(f"{base}/quality_assurance/spelling/{path}")
            self.assertEqual((status, body["items"], body["total_items"]), (200, [], count))
        crawl = self.get(base + "/content/crawl")[1]
        self.assertEqual(set(crawl), {"last_crawl", "next_crawl", "is_crawl_running", "is_crawl_enabled"})
        self.assertRegex(crawl["last_crawl"], r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}Z$")

    def test_the_awkward_sites_answer_as_siteimprove_does(self):
        for site in self.kind("no_pdfs"):
            self.assertEqual(self.get(f"/sites/{site.id}/a11y/validation/pdfs")[0], 404)
            self.assertEqual(self.get(f"/sites/{site.id}/a11y/issue_kinds/confirmed/issues")[0], 200)
        for site in self.kind("no_spelling"):
            self.assertNotIn("quality_assurance", self.get(f"/sites/{site.id}")[1]["product"])
            for path in stand_in_api.SPELLING:
                self.assertEqual(self.get(f"/sites/{site.id}{path}")[0], 403)
        for site in self.kind("failed"):
            self.assertEqual(self.get(f"/sites/{site.id}")[1]["pages"], 0, "the last scan found no pages")
            for request in ("/a11y/issue_kinds/confirmed/issues", "/a11y/issue_kinds/passed/issues",
                            "/a11y/validation/pdfs"):
                self.assertEqual(self.get(f"/sites/{site.id}{request}"), (200, stand_in_api.StandIn.page([], {})))
        for site in self.kind("pending"):
            target = self.get(f"/sites/{site.id}/a11y/overview/site_target/overview")[1]
            self.assertEqual((target["accessibility_dci_target_score"], target["site_target_percentage"]), (0, 0))
        running = [site for site in self.portfolio.sites if scanned(self.portfolio, site, NIGHT)
                   and self.get(f"/sites/{site.id}/content/crawl")[1]["is_crawl_running"]]
        self.assertEqual([site.kind for site in running], ["ordinary"] * 3)

    def test_the_moment_can_be_pinned(self):
        stand_in = stand_in_api.StandIn(self.portfolio)
        self.assertLess(abs(datetime.now(timezone.utc) - stand_in.now()), timedelta(minutes=1), "follows the clock")
        stand_in.pin(NIGHT)
        self.assertEqual(stand_in.now(), NIGHT)
        stand_in.pin(None)
        self.assertNotEqual(stand_in.now(), NIGHT)

    def test_only_the_sample_key_is_accepted(self):
        def basic(raw):
            return "Basic " + base64.b64encode(raw).decode()

        self.assertTrue(self.stand_in.authorized(basic(b"anyone@example.edu:sample-key")))
        self.assertTrue(self.stand_in.authorized(basic(b"someone else:sample-key").replace("Basic", "basic")))
        for header in (None, "", "Bearer sample-key", "Basic", basic(b"anyone@example.edu:another-key"),
                       basic(b"sample-key"), "Basic not base64", basic(b"\xff\xfe:sample-key")):
            with self.subTest(header=header):
                self.assertFalse(self.stand_in.authorized(header))

    def test_flaky_refuses_some_requests_once(self):
        calm = stand_in_api.StandIn(self.portfolio, NIGHT)
        flaky = stand_in_api.StandIn(self.portfolio, NIGHT, flaky=True)
        asked = [f"/v2/sites/{number}/content/crawl" for number in range(2000)]
        self.assertFalse(any(calm.refuses_once(request) for request in asked))
        refused = [request for request in asked if flaky.refuses_once(request)]
        self.assertTrue(20 < len(refused) < 100, "about one request in forty")
        self.assertFalse(any(flaky.refuses_once(request) for request in asked), "the second time they all answer")

    def test_served_over_http_on_this_computer_only(self):
        with stand_in_api.running(self.portfolio, NIGHT, flaky=True) as live, requests.Session() as session:
            self.assertRegex(live.root, r"^http://127\.0\.0\.1:\d+/v2$")
            self.assertTrue(sample_data.is_stand_in_api(live.root))
            unsigned = session.get(live.root + "/ping/account", timeout=10)
            self.assertEqual(unsigned.status_code, 401)
            self.assertIn("Basic", unsigned.headers["WWW-Authenticate"])
            session.auth = ("anyone@example.edu", stand_in_api.SAMPLE_KEY)
            self.assertEqual(session.get(live.root + "/ping/account", timeout=10).status_code, 200)
            page = session.get(live.root + "/sites", params={"page": 2, "page_size": 5}, timeout=10)
            self.assertEqual(page.headers["Content-Type"], "application/json")
            self.assertEqual(page.json()["items"], self.portfolio.listing(NIGHT)[5:10])
            self.assertEqual(session.get(live.root + "/nowhere", timeout=10).status_code, 404)
            # A request the flaky stand-in refuses the first time it is made.
            path = next(f"/v2/sites?page={number}" for number in range(1, 5000)
                        if hashlib.sha256(f"/v2/sites?page={number}".encode()).digest()[0] < 6)
            address = live.root.removesuffix("/v2") + path
            self.assertEqual([session.get(address, timeout=10).status_code for _ in range(2)], [429, 200])

    def test_the_fetch_reads_what_the_stand_in_serves(self):
        site = next(site for site in self.kind("ordinary") if self.portfolio.issues(site, NIGHT))
        never = self.kind("never")[0]
        with stand_in_api.running(self.portfolio, NIGHT) as live, requests.Session() as session, \
                patch.object(fetch, "API_ROOT", live.root), redirect_stderr(io.StringIO()):
            session.auth = ("anyone@example.edu", stand_in_api.SAMPLE_KEY)
            fetch.ping(session)
            self.assertEqual(fetch.paginate(session, "/sites"), self.portfolio.listing(NIGHT))
            self.assertEqual(fetch.fetch_site_issues(session, site.id), self.portfolio.issues(site, NIGHT))
            self.assertEqual(fetch.fetch_site_passed(session, site.id),
                             {row["rule_id"]: row["occurrences"] for row in self.portfolio.passed(site, NIGHT)})
            self.assertIsNone(fetch.fetch_site_issues(session, never.id), "unavailable, which is not zero")
            self.assertEqual(fetch.fetch_site_target(session, never.id), {"_error": "target 400"})

    def test_check_signs_in_counts_the_sites_and_writes_nothing(self):
        listed = len(self.portfolio.listing(NIGHT))
        with stand_in_api.running(self.portfolio, NIGHT) as live, tempfile.TemporaryDirectory() as folder, \
                patch.object(fetch, "API_ROOT", live.root), patch.dict(os.environ):
            os.environ.update({"SITEIMPROVE_EMAIL": "someone@example.edu", "SITEIMPROVE_OUTPUT_DIR": folder,
                               "SITEIMPROVE_API_KEY": stand_in_api.SAMPLE_KEY})
            out = io.StringIO()
            with redirect_stdout(out):
                fetch.main(["--check"])
            self.assertEqual(out.getvalue(), f"Signed in to {live.root} as someone@example.edu.\n"
                                             f"The API lists {listed} sites for this user. Nothing was written.\n")
            # A wrong key stops with the message the nightly run gives.
            os.environ["SITEIMPROVE_API_KEY"] = "wrong"
            with self.assertRaisesRegex(SystemExit, "Auth check failed: 401"):
                fetch.main(["--check"])
            # What is not in the environment is asked for at a terminal, and only there.
            del os.environ["SITEIMPROVE_EMAIL"], os.environ["SITEIMPROVE_API_KEY"]
            out = io.StringIO()
            with patch.object(fetch.sys, "stdin") as stdin, patch("builtins.input", return_value=" asked@example.edu "), \
                    patch.object(fetch.getpass, "getpass", return_value=stand_in_api.SAMPLE_KEY) as hidden, \
                    redirect_stdout(out):
                stdin.isatty.return_value = True
                fetch.main(["--check"])
                hidden.assert_called_once()
                stdin.isatty.return_value = False
                with self.assertRaisesRegex(SystemExit, "Missing required env var: SITEIMPROVE_EMAIL"):
                    fetch.main(["--check"])
            self.assertIn("as asked@example.edu.", out.getvalue())
            self.assertEqual(os.listdir(folder), [], "nothing is written")


class GeneratorTests(SettingsCase):
    def setUp(self):
        super().setUp()
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)

    def run_main(self, *arguments):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = make_sample_data.main([str(argument) for argument in arguments])
        return code, out.getvalue(), err.getvalue()

    def test_builds_every_file_the_dashboard_reads(self):
        out = self.folder / "data"
        facts = build(out, weeks=4)
        self.assertEqual(sorted(files_in(out)), sorted(
            ["refresh-status.json", "rules.json", "site-tags.csv", "sites.json", "history/index.json"]
            + [f"history/{path.name}" for path in (out / "history").glob("*.json.gz")]))
        sites, rules, status = (read(out / name) for name in ("sites.json", "rules.json", "refresh-status.json"))
        for name, payload in (("sites.json", sites), ("rules.json", rules), ("refresh-status.json", status)):
            self.assertTrue(sample_data.is_sample(payload), f"{name} is flagged as sample data")
        self.assertEqual(sites["generated_at"], rules["generated_at"], "one collection wrote both")
        self.assertEqual((sites["collection_complete"], sites["in_progress"], sites["source_run"]), (True, False, "local"))
        self.assertTrue(status["success"])
        self.assertGreater(status["attempted_at"], sites["generated_at"])
        entries = read(out / "history" / "index.json")["entries"]
        self.assertEqual([entry["date"] for entry in entries],
                         ["2026-11-17", "2026-11-24", "2026-12-01", "2026-12-08", "2026-12-15"])
        self.assertTrue(all(entry["sample"] and entry["rule_counts"] for entry in entries))
        self.assertEqual(sorted(entry["path"] for entry in entries),
                         sorted(name for name in files_in(out) if name.endswith(".json.gz")))
        self.assertEqual(entries[-1]["generated_at"], sites["generated_at"])
        self.assertEqual(facts, {"sites": sites["site_count"], "first": date(2026, 11, 17), "last": END,
                                 "observations": 5, "rules": len(rules["rules"])})
        started = make_sample_data.collection_times(END, SMALL["seed"])[0]
        portfolio = Portfolio(SMALL["seed"], SMALL["sites"], END, 4)
        self.assertEqual((out / "site-tags.csv").read_bytes(), portfolio.export_bytes(started),
                         "the export the last collection was merged with")
        # Points reach the files: [site id, occurrences, pages, points] per site.
        per_site = [entry for rule in rules["rules"] for entry in rule["sites"]]
        self.assertTrue(all(len(entry) == 4 for entry in per_site))
        self.assertTrue(any(entry[3] is not None for entry in per_site))
        self.assertTrue(any(rule.get("points_note") for rule in rules["rules"]))

    def test_every_awkward_case_reaches_the_files_as_the_dashboard_expects(self):
        out = self.folder / "data"
        build(out, weeks=4)
        portfolio = Portfolio(SMALL["seed"], SMALL["sites"], END, 4)
        started = make_sample_data.collection_times(END, SMALL["seed"])[0]
        exported = {row["id"] for row in portfolio.export_rows(started)}
        sites = read(out / "sites.json")
        rows = {row["id"]: row for row in sites["sites"]}
        self.assertEqual(len(rows), sites["site_count"])
        collected = 0
        for site in portfolio.sites:
            row = rows.get(site.id)
            with self.subTest(site=site.name, kind=site.kind):
                if site.kind == "junk":
                    self.assertIsNone(row, "a sign-in page is not a site")
                elif portfolio.in_api(site, started):
                    collected += 1
                    self.assertNotIn("source", row)
                    self.assertEqual(row["tags"], [f"tag:{tag}" for tag in site.tags] if site.id in exported else [])
                elif site.id in exported:
                    self.assertEqual((row["source"], row["score"], row["target_percentage"]), ("inventory", None, None))
                    # Nothing was collected for it: its counts are unknown, not zero.
                    self.assertEqual((row["issues"], row["issue_types"], row["pages_with_issues"], row["pdf_count"]),
                                     (None, None, None, None))
                    self.assertEqual((row["issues_available"], row["pdfs_available"]), (False, False))
                else:
                    self.assertIsNone(row, "gone from the account and from the export")
        self.assertEqual(sites["progress"], {"completed": collected, "total": collected})

        def of(kind):
            return [rows[site.id] for site in portfolio.sites if site.kind == kind and portfolio.in_api(site, started)]

        for row in of("never"):
            self.assertEqual((row["scan_status"], row["score"], row["issues"], row["issues_available"]),
                             ("no status", None, None, False), "no numbers, and not zero")
        for row in of("failed"):
            self.assertEqual((row["scan_status"], row["pages"]), ("failed", 0))
        for row in of("stale"):
            self.assertEqual(row["scan_status"], "stale")
        for row in of("pending"):
            # Too few sites in this small account to estimate a target from.
            self.assertEqual((row["target_percentage"], row["target_pending"], row["target_score"]), (None, True, 0))
            self.assertGreater(row["score"], 0)
        for row in of("no_pdfs"):
            self.assertEqual((row["pdfs_available"], row["pdf_count"], row["issues_available"]), (False, None, True))
        for row in of("no_spelling"):
            self.assertEqual((row["misspellings"], row["potential_misspellings"], row["issues_available"]),
                             (None, None, True))
        for row in of("untagged"):
            self.assertEqual(row["tags"], [])
        for row in of("hidden"):
            self.assertTrue({"tag:Test Sites", "tag:Development"} & set(row["tags"]))
        ordinary = of("ordinary")
        self.assertEqual(sorted({row["scan_status"] for row in ordinary}), ["ok", "running"])
        self.assertEqual(sum(row["scan_status"] == "running" for row in ordinary), 3)
        self.assertTrue(all(isinstance(row["score"], float) and row["target_percentage"] for row in ordinary))
        # The history leaves out the sites the settings hide ("Development" here).
        newest = sorted((out / "history").glob("*.json.gz"))[-1]
        archived = {site["id"] for site in json.loads(gzip.decompress(newest.read_bytes()))["sites"]}
        hidden = {row["id"] for row in of("hidden") if "tag:Development" in row["tags"]}
        self.assertEqual(archived, set(rows) - hidden)

    def test_same_arguments_give_the_same_files_byte_for_byte(self):
        first, second, other = (self.folder / name for name in ("first", "second", "other"))
        build(first)
        build(second)
        self.assertEqual(files_in(first), files_in(second))
        build(other, seed=SMALL["seed"] + 1)
        self.assertNotEqual(files_in(other)["sites.json"], files_in(first)["sites.json"])

    def test_building_again_replaces_the_earlier_sample_data(self):
        out = self.folder / "data"
        build(out)
        build(out, end=END + timedelta(days=3))
        entries = read(out / "history" / "index.json")["entries"]
        self.assertEqual([entry["date"] for entry in entries], ["2026-12-11", "2026-12-18"])
        self.assertEqual(len(list((out / "history").glob("*.json.gz"))), 2, "the earlier observations are gone")
        self.assertEqual(read(out / "sites.json")["generated_at"], entries[-1]["generated_at"])

    def test_a_folder_with_real_data_is_left_alone(self):
        real = self.folder / "real"
        real.mkdir()
        (real / "sites.json").write_text(json.dumps(snapshot("2026-12-01")), encoding="utf-8")
        before = files_in(real)
        with self.assertRaisesRegex(make_sample_data.SampleDataError, "holds real data"):
            build(real)
        code, out, err = self.run_main("--out", real, "--end-date", END)
        self.assertEqual(code, 1)
        self.assertIn("Stopped:", err)
        self.assertIn("--out", err, "says what to do instead")
        self.assertEqual(files_in(real), before)

        archive = self.folder / "archive"
        history.append_snapshot(snapshot("2026-12-01"), archive / "history", "test")
        before = files_in(archive)
        with self.assertRaisesRegex(make_sample_data.SampleDataError, "holds real observations"):
            build(archive)
        self.assertEqual(files_in(archive), before)

    def test_command_reports_what_it_built_or_why_it_stopped(self):
        out = self.folder / "data"
        code, said, _ = self.run_main("--out", out, "--end-date", END, "--weeks", 1, "--sites", 30, "--seed", 7)
        self.assertEqual(code, 0)
        self.assertIn(f"{read(out / 'sites.json')['site_count']} sites,", said)
        self.assertIn("2 weekly observations from 2026-12-08 to 2026-12-15.", said)
        self.assertIn("flagged as sample data", said)
        for arguments, reason in ((("--sites", 5), "needs 30 to 300 sites; 5 was asked for"),
                                  (("--weeks", 0), "at least one week")):
            unused = self.folder / "unused"
            code, _, err = self.run_main("--out", unused, *arguments)
            self.assertEqual(code, 1)
            self.assertIn(f"Stopped: The sample account", err)
            self.assertIn(reason, err)
            self.assertFalse(unused.exists(), "nothing is written")

    def test_the_fetch_is_put_back_as_it_was(self):
        def surroundings():
            return (fetch.API_ROOT, fetch.MAX_WORKERS, fetch.utc_now,
                    {name: os.environ.get(name) for name in make_sample_data.FETCH_ENVIRONMENT})

        with patch.dict(os.environ, {"SITEIMPROVE_API_KEY": "kept", "GITHUB_RUN_ID": "77"}):
            os.environ.pop("SITEIMPROVE_EMAIL", None)
            before = surroundings()
            build(self.folder / "data")
            self.assertEqual(surroundings(), before)
            self.assertEqual(read(self.folder / "data" / "sites.json")["source_run"], "local",
                             "a workflow run's number does not leak into sample data")
            with self.assertRaises(RuntimeError):
                with make_sample_data.fetch_pointed_at("http://127.0.0.1:9/v2", NIGHT, NIGHT + timedelta(minutes=5),
                                                       self.folder, self.folder / "site-tags.csv"):
                    self.assertEqual((fetch.API_ROOT, fetch.MAX_WORKERS), ("http://127.0.0.1:9/v2", 1))
                    self.assertEqual([fetch.utc_now() for _ in range(3)],
                                     [NIGHT] + [NIGHT + timedelta(minutes=5)] * 2, "started, then finished")
                    self.assertEqual(os.environ["SITEIMPROVE_API_KEY"], stand_in_api.SAMPLE_KEY)
                    self.assertNotIn("GITHUB_RUN_ID", os.environ)
                    raise RuntimeError("the fetch failed")
            self.assertEqual(surroundings(), before, "also after a failure")

    def test_a_fetch_that_stops_is_reported(self):
        out = self.folder / "data"
        with patch.object(fetch, "main", side_effect=SystemExit("no answer from the API")):
            with self.assertRaisesRegex(make_sample_data.SampleDataError,
                                        "The fetch stopped while collecting 2026-12-08: no answer from the API"):
                build(out)
        self.assertFalse(out.exists(), "nothing half-built is left behind")

    def test_a_build_that_stops_leaves_the_earlier_sample_data_as_it_was(self):
        out = self.folder / "data"
        build(out)
        before = files_in(out)
        real_fetch = fetch.main
        for stopping in (1, 2):   # on the first collection of the new build, or after one has worked
            calls = []

            def fetch_until_it_stops():
                calls.append(None)
                if len(calls) == stopping:
                    raise SystemExit("no answer from the API")
                return real_fetch()

            with self.subTest(stopping=stopping), patch.object(fetch, "main", side_effect=fetch_until_it_stops):
                with self.assertRaises(make_sample_data.SampleDataError):
                    build(out, end=END + timedelta(days=3))
                self.assertEqual(files_in(out), before)
        # The Progress page can still read every observation its index lists.
        for entry in read(out / "history" / "index.json")["entries"]:
            self.assertTrue((out / entry["path"]).is_file(), entry["path"])


class SeparationTests(SettingsCase):
    """Sample data is replaced by real data and never mixed with it."""

    def setUp(self):
        super().setUp()
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)

    def test_only_an_api_on_this_computer_is_a_stand_in(self):
        for root in ("http://127.0.0.1:8765/v2", "http://localhost:8765/v2", "http://LOCALHOST/v2", "http://[::1]:8765/v2"):
            self.assertTrue(sample_data.is_stand_in_api(root), root)
        for root in ("https://api.siteimprove.com/v2", "https://localhost.example.edu/v2",
                     "https://127.0.0.1.example.edu/v2", "http://10.0.0.5:8765/v2", "", "not an address"):
            self.assertFalse(sample_data.is_stand_in_api(root), root)

    def test_only_the_flag_itself_marks_sample_data(self):
        self.assertTrue(sample_data.is_sample({"sample": True}))
        for payload in ({}, {"sample": False}, {"sample": "true"}, {"sample": 1}, [], None, "sample"):
            self.assertFalse(sample_data.is_sample(payload), payload)

    def test_a_folder_is_sample_only_when_its_snapshot_says_so(self):
        self.assertFalse(sample_data.folder_is_sample(self.folder / "missing"))
        path = self.folder / "sites.json"
        for content, expected in (("{ not json", False), (json.dumps({"sample": True, "sites": []}), True),
                                  (json.dumps({"sites": []}), False), ("[]", False)):
            path.write_text(content, encoding="utf-8")
            self.assertEqual(sample_data.folder_is_sample(self.folder), expected, content)

    def test_real_data_replaces_sample_data_and_never_the_other_way(self):
        directory = self.folder / "history"

        def index():
            return read(directory / "index.json")["entries"]

        for day in ("2026-12-01", "2026-12-08"):
            history.append_snapshot(snapshot(day, sample=True), directory, "test")
        self.assertEqual([(entry["date"], entry.get("sample")) for entry in index()],
                         [("2026-12-01", True), ("2026-12-08", True)])
        self.assertFalse(sample_data.has_real_observations(directory))
        said = io.StringIO()
        with redirect_stdout(said):
            history.append_snapshot(snapshot("2026-12-09"), directory, "test")
        self.assertIn("Removed 2 sample observation(s)", said.getvalue())
        self.assertEqual([(entry["date"], entry.get("sample")) for entry in index()], [("2026-12-09", None)])
        self.assertTrue(sample_data.has_real_observations(directory))
        with self.assertRaisesRegex(ValueError, "Refusing to add sample data"):
            history.append_snapshot(snapshot("2026-12-10", sample=True), directory, "test")
        self.assertEqual(len(index()), 1, "nothing was added")
        self.assertEqual(sample_data.remove_sample_observations(directory), 0)


@unittest.skipUnless((DATA / "sites.json").exists(), "there is no data/sites.json yet")
class ShippedDataTests(unittest.TestCase):
    """The data/ folder of this repository, whether it still holds the
    template's sample data or has been replaced by your own."""

    def sample_only(self):
        if not sample_data.folder_is_sample(DATA):
            self.skipTest("data/ holds real data")

    def test_the_history_index_lists_exactly_the_saved_observations(self):
        if not (DATA / "history" / "index.json").exists():
            self.skipTest("there is no saved history yet")
        listed = sorted(entry["path"] for entry in read(DATA / "history" / "index.json")["entries"])
        self.assertEqual(listed, sorted(f"history/{path.name}" for path in (DATA / "history").glob("*.json.gz")))

    def test_sample_data_and_real_data_are_not_mixed(self):
        sample = sample_data.folder_is_sample(DATA)
        self.assertEqual(sample_data.is_sample(read(DATA / "rules.json")), sample, "rules.json")
        for path in sorted((DATA / "history").glob("*.json.gz")):
            self.assertEqual(sample_data.is_sample(json.loads(gzip.decompress(path.read_bytes()))), sample, path.name)

    def test_sample_data_shows_every_case_the_dashboard_handles(self):
        self.sample_only()
        rows = read(DATA / "sites.json")["sites"]
        self.assertLessEqual({"ok", "running", "stale", "failed", "no status"}, {row.get("scan_status") for row in rows})
        for label, shown in (
            ("listed from the export alone", lambda row: row.get("source") == "inventory"),
            ("target estimated from similar sites", lambda row: row.get("target_estimated")),
            ("PDF counts unavailable", lambda row: row.get("pdfs_available") is False and row.get("issues_available")),
            ("spelling counts unavailable", lambda row: row.get("misspellings") is None and row.get("issues_available")),
            ("no tags", lambda row: not row["tags"]),
            ("hidden by a tag", lambda row: "tag:Test Sites" in row["tags"]),
        ):
            self.assertTrue(any(shown(row) for row in rows), label)
        self.assertFalse(any("login.example.edu" in (row["url"] or "") for row in rows), "the sign-in page is dropped")
        rules = read(DATA / "rules.json")["rules"]
        self.assertTrue(any(entry[3] for rule in rules for entry in rule["sites"]), "points you can gain")
        self.assertGreaterEqual(len(read(DATA / "history" / "index.json")["entries"]), 2, "something to compare")
        self.assertEqual((DATA / "site-tags.csv").read_bytes()[:2], b"\xff\xfe", "encoded as Siteimprove exports are")

    def test_the_settings_file_recognises_the_sample_tags(self):
        self.sample_only()
        settings = dashboard_config.load()
        if settings["unit"] != sample_portfolio.UNIT_TAG:
            self.skipTest("the settings file is no longer the template's")

        def platforms_claiming(tag):
            tag = dashboard_config.normalize_tag(tag)
            return [platform["name"] for platform in settings["platforms"]
                    if tag in platform["tags"] or any(tag.startswith(prefix) for prefix in platform["tagPrefixes"])]

        for platform, (_, tags) in sample_portfolio.PLATFORM_TAGS.items():
            for tag, _ in tags:
                self.assertEqual(platforms_claiming(tag), [platform], tag)
        for tag in (sample_portfolio.UNIT_TAG, *sample_portfolio.HOSTING_TAGS):
            self.assertIn(dashboard_config.normalize_tag(tag), settings["nonAreaTags"], "not an area")
        for tag in set(sample_portfolio.HIDDEN_TAGS):
            self.assertIn(dashboard_config.normalize_tag(tag), settings["excludedTags"], "hidden")
        for area in sample_portfolio.AREAS:
            self.assertEqual(platforms_claiming(area), [], "an area, not a platform")
            self.assertNotIn(dashboard_config.normalize_tag(area), settings["nonAreaTags"] + settings["excludedTags"])


if __name__ == "__main__":
    unittest.main()
