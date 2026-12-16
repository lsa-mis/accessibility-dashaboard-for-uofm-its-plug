"""Checks for the site-tags import (update_site_tags.py) and the stale-file reminder."""

import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from support import ROOT, SETTINGS, SettingsCase

import check_site_tags_age as reminder
import dashboard_config
import fetch_siteimprove as fetch
import update_site_tags as tags

HEADER = ["Site ID", "Site name", "Site URL", "Has Content site", "Has Analytics site", "Number of tags", "Tags",
          "Number of users with access", "Users with access", "Pages crawled in last scan",
          "Pages stored in content site", "Page visits last month", "Site creation date"]
NAMES = "Ada Lovelace, Grace Hopper"


def quoted(value):
    return '"' + str(value).replace('"', '""') + '"'


def site(site_id, url, site_tags=("Core", "WP"), name=None, pages=5):
    return {"id": site_id, "url": url, "tags": list(site_tags), "name": name or f"Site {site_id}", "pages": pages}


def export(sites, users=NAMES, extra=()):
    """Bytes shaped like Siteimprove's export: UTF-16 LE with a BOM, tab
    separated, text cells quoted, LF line ends, no final newline."""
    lines = ["\t".join(quoted(label) for label in [*HEADER, *(label for label, _ in extra)])]
    for item in sites:
        cells = [str(item["id"]), quoted(item["name"]), quoted(item["url"]), '"Y"', '"N"',
                 quoted(len(item["tags"])), quoted(", ".join(item["tags"])), '"2"', quoted(users),
                 str(item["pages"]), str(item["pages"]), "", '"2026-01-01T00:00:00+00:00"']
        lines.append("\t".join(cells + [quoted(value) for _, value in extra]))
    return b"\xff\xfe" + "\n".join(lines).encode("utf-16-le")


def published(sites):
    """What the repository should hold for these sites: the export with the names withheld."""
    return export(sites, users=tags.USERS_PLACEHOLDER)


def rows(sites):
    return tags.load_rows(published(sites))


class PrepareTests(SettingsCase):
    def test_names_are_withheld_and_nothing_else_changes(self):
        sites = [site(1, "https://example.edu/a/"),
                 site(2, "https://example.edu/b/", ["Core", "Drupal", "Humanities"])]
        cleaned, parsed, withheld = tags.prepare(export(sites))
        self.assertEqual(cleaned, published(sites))  # byte for byte: only the user cells differ
        self.assertEqual(withheld, ["Users with access"])
        self.assertNotIn("Lovelace".encode("utf-16-le"), cleaned)
        self.assertEqual([row["site_id"] for row in parsed], ["1", "2"])
        self.assertEqual(parsed[1]["tags"], "Core, Drupal, Humanities")

    def test_awkward_cells_survive_byte_for_byte(self):
        awkward = 'Lab "Alpha"\tBeta\nGamma, Delta'
        text = export([site(1, "https://example.edu/a/", name=awkward),
                       site(2, "https://example.edu/b/")])[2:].decode("utf-16-le")
        for variant in (text, text + "\n", text.replace("\n", "\r\n") + "\r\n"):
            with self.subTest(variant=variant[-12:]):
                raw = b"\xff\xfe" + variant.encode("utf-16-le")
                self.assertEqual(tags.parse(raw).encode(), raw)
                cleaned, parsed, _ = tags.prepare(raw)
                expected = variant.replace(quoted(NAMES), quoted(tags.USERS_PLACEHOLDER))
                self.assertEqual(cleaned, b"\xff\xfe" + expected.encode("utf-16-le"))
                self.assertEqual(len(parsed), 2)
                self.assertEqual(parsed[0]["site_name"].replace("\r\n", "\n"), awkward)

    def test_unknown_columns_are_blanked(self):
        raw = export([site(1, "https://example.edu/a/")], extra=[("Site owner email", "ada@example.invalid")])
        cleaned, parsed, withheld = tags.prepare(raw)
        self.assertEqual(withheld, ["Users with access", "Site owner email"])
        self.assertEqual(parsed[0]["site_owner_email"], "")
        self.assertNotIn("ada@example.invalid".encode("utf-16-le"), cleaned)
        self.assertIn('"Site owner email"', tags.summarize([], parsed).markdown("Dec 1", withheld))

    def test_utf8_comma_exports_are_handled(self):
        sites = [site(1, "https://example.edu/a/", ["Core", "Drupal"])]
        raw = export(sites)[2:].decode("utf-16-le").replace("\t", ",").encode("utf-8")
        cleaned, parsed, _ = tags.prepare(raw)
        self.assertEqual(cleaned, published(sites)[2:].decode("utf-16-le").replace("\t", ",").encode("utf-8"))
        self.assertEqual(parsed[0]["tags"], "Core, Drupal")

    def test_wrong_or_damaged_exports_are_refused(self):
        tag_summary = b"\xff\xfe" + '"Tag name"\t"Sites"\t"Users"\t"Pages"\n"Core"\t"10"\t"5"\t"99"'.encode("utf-16-le")
        one = [site(1, "https://example.edu/a/")]
        cases = (
            (tag_summary, "not the per-site export"),
            (export(one + [site(1, "https://example.edu/b/")]), "Site ID 1 is on rows 2 and 3"),
            (export(one) + '\n2\t"Short row"'.encode("utf-16-le"), "Row 3 has 2 columns"),
            (export([site("abc", "https://example.edu/a/")]), "is not a number"),
            (export(one) + '\n3\t"Never closed'.encode("utf-16-le"), "never closed"),
            (export([]), "lists no sites"),
            (b"\xff\xfe\x00", "not readable text"),
        )
        for raw, message in cases:
            with self.subTest(message=message), self.assertRaisesRegex(tags.ExportError, message):
                tags.prepare(raw)

    def test_fetch_loaders_read_the_result(self):
        sites = [site(11, "https://example.edu/a/", ["Core", "Drupal"], pages=7),
                 site(12, "https://example.edu/b/", [], pages=0)]
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "site-tags.csv"
            path.write_bytes(tags.prepare(export(sites))[0])
            with redirect_stderr(io.StringIO()):
                by_id, by_url, _ = fetch.load_site_tag_csv(path)
            inventory = fetch.load_inventory_rows(path)
        self.assertEqual(by_id, {11: ["Core", "Drupal"], 12: []}, "a site without tags is still a site the file knows")
        self.assertEqual(by_url, {"https://example.edu/a": ["Core", "Drupal"], "https://example.edu/b": []})
        self.assertEqual([(row["site_id"], row["pages"], row["tags"]) for row in inventory],
                         [(11, 7, ["Core", "Drupal"]), (12, 0, [])])

    def lookups(self, sites):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "site-tags.csv"
            path.write_bytes(published(sites))
            log = io.StringIO()
            with redirect_stderr(log):
                return fetch.load_site_tag_csv(path), log.getvalue()

    def test_an_untagged_site_does_not_borrow_a_namesakes_tags(self):
        # Two sites with one name; only the first has tags, and one of them
        # ("Archive" here) could be a tag the settings hide sites by.
        lookups, _ = self.lookups([site(21, "https://example.edu/one/", ["Core", "Archive"], name="Field Station"),
                                   site(22, "https://example.edu/two/", [], name="Field Station"),
                                   site(23, "https://example.edu/three/", ["Core", "WP"], name="Seed Library")])

        def found(site_id, url, name):
            return fetch.lookup_csv_tags({"id": site_id, "url": url, "site_name": name}, *lookups)
        self.assertEqual(found(22, "https://example.edu/two/", "Field Station"), [], "its own row says: no tags")
        self.assertEqual(found(21, "https://example.edu/one/", "Field Station"), ["Core", "Archive"])
        # Not in the file by ID: the address still finds the right row, tagged or not.
        self.assertEqual(found(92, "https://example.edu/two/", "Field Station"), [])
        self.assertEqual(found(91, "https://example.edu/one", "Field Station"), ["Core", "Archive"])
        # Not in the file by ID or address: a name two rows share does not say which site is meant.
        self.assertEqual(found(93, "https://example.edu/new/", "Field Station"), [])
        self.assertEqual(found(94, "https://example.edu/new/", "seed library"), ["Core", "WP"], "a name one row has still matches")
        self.assertEqual(found(95, "https://example.edu/new/", "Arboretum"), [])

    def test_rows_that_disagree_about_an_address_or_a_name_are_not_used(self):
        same_tags = [site(31, "https://example.edu/a/", ["Core", "WP"], name="Twin"),
                     site(32, "https://example.edu/b/", ["WP", "Core"], name="Twin")]
        (_, by_url, by_name), log = self.lookups(same_tags)
        self.assertEqual(by_name, {"twin": ["Core", "WP"]}, "rows that agree are no problem")
        self.assertNotIn("not used", log)
        different = [site(41, "https://example.edu/a/", ["Core", "WP"], name="One"),
                     site(42, "https://example.edu/a/", ["Core", "Drupal"], name="Two"),
                     site(43, "https://example.edu/c/", [], name="Two")]
        (by_id, by_url, by_name), log = self.lookups(different)
        self.assertEqual(by_id, {41: ["Core", "WP"], 42: ["Core", "Drupal"], 43: []}, "an ID is never shared")
        self.assertEqual(by_url, {"https://example.edu/c": []})
        self.assertEqual(by_name, {"one": ["Core", "WP"]})
        self.assertIn("3 rows, 2 with tags; matched 3 by id, 1 by url, 1 by name "
                      "(2 URL(s) or name(s) shared by rows with different tags are not used)", log)


class SummaryTests(SettingsCase):
    OLD = [site(1, "https://example.edu/kept/", ["Core", "WP", "WP-Sites"]),
           site(2, "https://example.edu/botany/", ["Core", "Drupal"]),
           site(3, "https://example.edu/gone/"),
           site(4, "https://example.edu/rebuilt/")]
    NEW = [site(1, "https://example.edu/kept/", ["Core", "Research"], pages=9),
           site(2, "https://example.edu/plant-science/", ["Core", "Drupal"]),
           site(5, "https://EXAMPLE.edu/rebuilt", ["Core", "WP"]),
           site(6, "https://example.edu/new/", [])]

    def test_changes_are_classified(self):
        summary = tags.summarize(rows(self.OLD), rows(self.NEW))
        self.assertEqual((summary.before, summary.after), (4, 4))
        self.assertEqual([row["site_id"] for row in summary.added], ["5", "6"])
        self.assertEqual([row["site_id"] for row in summary.removed], ["3", "4"])
        self.assertEqual([old["site_id"] for old, _ in summary.retagged], ["1"])
        self.assertEqual([(old["site_url"], new["site_url"]) for old, new in summary.moved],
                         [("https://example.edu/botany/", "https://example.edu/plant-science/")])
        self.assertEqual([(old["site_id"], new["site_id"]) for old, new in summary.recreated], [("4", "5")])
        self.assertEqual([row["site_id"] for row in summary.untagged], ["6"])
        self.assertEqual((summary.untagged_total, summary.pages_changed), (1, 1))
        self.assertEqual(summary.tag_counts, [("WP", 3, 1), ("Core", 4, 3), ("Research", 0, 1), ("WP-Sites", 1, 0)])
        self.assertEqual(summary.counts_line(), "4 sites (previously 4): 2 added, 2 removed, 1 retagged.")

    def test_description_tells_reviewers_what_changed(self):
        body = tags.summarize(rows(self.OLD), rows(self.NEW)).markdown("Dec 1", ["Users with access"],
                                                                      pull_request=True)
        for expected in ("the Dec 1 per-site export",
                         "**Sites:** 4 (previously 4). 2 added, 2 removed.",
                         "1 existing site (1 × +Research −WP −WP-Sites)",
                         "WP 3 → 1, Core 4 → 3",
                         "`https://example.edu/botany/` → `https://example.edu/plant-science/`",
                         "placeholder text instead of user names",
                         "**1 new or changed site has no tags in Siteimprove.**",
                         "`https://EXAMPLE.edu/rebuilt` (4 → 5)",
                         "<details><summary>2 added sites</summary>",
                         "https://example.edu/gone/ — Core, WP",
                         "## After merging"):
            self.assertIn(expected, body)
        preview = tags.summarize(rows(self.OLD), rows(self.NEW)).markdown("Dec 1", ["Users with access"])
        self.assertNotIn("<details>", preview)
        self.assertNotIn("After merging", preview)

    def test_filtered_or_untagged_exports_are_refused(self):
        ten = [site(number, f"https://example.edu/{number}/") for number in range(1, 11)]
        tags.check_size(tags.summarize(rows(ten), rows(ten[:8])))  # losing a fifth is allowed
        with self.assertRaisesRegex(tags.ExportError, "3 of the 10 sites"):
            tags.check_size(tags.summarize(rows(ten), rows(ten[:7])))
        bare = [site(number, f"https://example.edu/{number}/", []) for number in range(1, 4)]
        with self.assertRaisesRegex(tags.ExportError, "3 of the 3 sites have no tags"):
            tags.check_size(tags.summarize([], rows(bare)))


class TagReportTests(SettingsCase):
    """--tags says what the settings file makes of each tag, so it must apply
    the rules the page applies (assets/progress-core.js)."""

    # A tag listed twice shows which rule wins: hidden beats platform, platform beats nonAreaTags.
    TWICE = {**SETTINGS, "excludedTags": ["Development", "WP"], "nonAreaTags": ["Test Unit", "Drupal"]}
    NAMES = ["WordPress", " wp ", "WP-Courses", "wpx", "Drupal", "development", "Test Unit", "Humanities",
             "Research Labs"]

    def test_each_tag_gets_one_role(self):
        settings = dashboard_config.current()
        self.assertEqual(tags.tag_role("WordPress", settings), ("platform", "WordPress"))
        self.assertEqual(tags.tag_role(" wp ", settings), ("platform", "WordPress"), "case and spaces do not matter")
        self.assertEqual(tags.tag_role("WP-Courses", settings), ("platform", "WordPress"), "claimed by its prefix")
        self.assertEqual(tags.tag_role("wpx", settings), ("area", ""), "a prefix is not a loose match")
        self.assertEqual(tags.tag_role("Drupal", settings), ("platform", "Drupal"))
        self.assertEqual(tags.tag_role("development", settings), ("hidden", ""))
        self.assertEqual(tags.tag_role("Test Unit", settings), ("other", ""))
        self.assertEqual(tags.tag_role("Humanities", settings), ("area", ""))
        twice = dashboard_config.validate(self.TWICE)
        self.assertEqual(tags.tag_role("WP", twice), ("hidden", ""))
        self.assertEqual(tags.tag_role("Drupal", twice), ("platform", "Drupal"))

    @unittest.skipUnless(shutil.which("node"), "Node.js is needed to compare with the page's rules")
    def test_the_page_gives_each_tag_the_same_role(self):
        script = ("const Config = require(process.argv[1] + '/config.js');"
                  "const Core = require(process.argv[1] + '/progress-core.js');"
                  "const given = JSON.parse(require('fs').readFileSync(0, 'utf8'));"
                  "Config.set(given.settings);"
                  "console.log(JSON.stringify(given.tags.map(tag => { const site = { tags: ['tag:' + tag] };"
                  " return [Core.visible(site), Core.platform(site), Core.areaTags(site).length]; })));")
        for label, raw in (("the tests' settings", SETTINGS), ("tags listed twice", self.TWICE)):
            done = subprocess.run(["node", "-e", script, str(ROOT / "assets")], capture_output=True, text=True,
                                  check=True, input=json.dumps({"settings": raw, "tags": self.NAMES}))
            settings = dashboard_config.validate(raw)
            for name, (visible, platform, areas) in zip(self.NAMES, json.loads(done.stdout)):
                kind, platform_name = tags.tag_role(name, settings)
                with self.subTest(settings=label, tag=name):
                    self.assertEqual(kind == "hidden", not visible)
                    if visible:
                        self.assertEqual(platform_name or settings["uncategorizedPlatform"], platform)
                        self.assertEqual(kind == "area", areas == 1)

    def test_report_counts_sites_per_tag_and_what_the_settings_leave_out(self):
        sites = [site(1, "https://example.edu/a/", ["Test Unit", "WP-Labs", "Humanities"]),
                 site(2, "https://example.edu/b/", ["Test Unit", "Drupal", "Humanities"]),
                 site(3, "https://example.edu/c/", ["Test Unit", "Research"]),
                 site(4, "https://example.edu/d/", ["WordPress", "Development"]),
                 site(5, "https://example.edu/e/", [])]
        report = tags.tag_report(rows(sites), dashboard_config.current())
        self.assertIn("5 sites with 7 different tags.", report)
        listed = [line.split(None, 1)[1] for line in report.splitlines() if line[:9].strip().isdigit()]
        self.assertEqual([" ".join(line.split()) for line in listed], [
            "Test Unit neither a platform nor an area (nonAreaTags)",
            "Humanities area: a part of your unit",
            "Development hidden: sites with this tag are never shown",
            "Drupal platform: Drupal",
            "Research area: a part of your unit",
            "WordPress platform: WordPress",
            "WP-Labs platform: WordPress",
        ], "most sites first, then by name")
        self.assertIn("1 site has no tags at all.", report)
        self.assertIn('With these settings, 1 site would be hidden and 2 sites would have no platform '
                      '(shown as "Uncategorized").', report)
        # Without settings the tags are still listed, only without their roles.
        bare = tags.tag_report(rows(sites), None)
        self.assertRegex(bare, r"(?m)^\s+3  Test Unit$")
        self.assertIn("dashboard.config.json could not be read", bare)
        self.assertNotIn("platform:", bare)


class CommandTests(SettingsCase):
    OLD = [site(1, "https://example.edu/a/"), site(2, "https://example.edu/b/")]
    NEW = [site(1, "https://example.edu/a/"), site(2, "https://example.edu/b/", ["Core", "Research"]),
           site(3, "https://example.edu/c/")]
    BRANCH = "update-site-tags-2026-12-01"

    def setUp(self):
        super().setUp()
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        self.origin, self.repo, self.download = root / "origin.git", root / "repo", root / "sites.csv"
        self.git("init", "--quiet", "--bare", "--initial-branch=main", str(self.origin), cwd=root)
        self.git("init", "--quiet", "--initial-branch=main", str(self.repo), cwd=root)
        for setting in (("user.name", "Fixture"), ("user.email", "fixture@example.invalid"),
                        ("commit.gpgsign", "false")):
            self.git("config", *setting)
        self.git("remote", "add", "origin", str(self.origin))
        self.csv = self.repo / tags.CSV_RELATIVE
        self.csv.parent.mkdir()
        self.csv.write_bytes(published(self.OLD))
        self.git("add", ".")
        self.git("commit", "--quiet", "-m", "fixture")
        self.git("push", "--quiet", "origin", "main")
        self.main_commit = self.git("rev-parse", "HEAD")
        self.download.write_bytes(export(self.NEW))
        downloaded = datetime(2026, 12, 1, 12).timestamp()
        os.utime(self.download, (downloaded, downloaded))
        self.open_requests, self.created = [], []

    def git(self, *args, cwd=None):
        return subprocess.run(["git", *args], cwd=cwd or self.repo, check=True, capture_output=True,
                              text=True).stdout.strip()

    def fake_gh(self, *args):
        if args[:2] == ("pr", "list"):
            return json.dumps(self.open_requests)
        if args[:2] == ("pr", "create"):
            options = dict(zip(args[2::2], args[3::2]))
            options["body"] = Path(options["--body-file"]).read_text(encoding="utf-8")
            self.created.append(options)
            return "https://example.invalid/pull/7"
        raise AssertionError(f"unexpected gh call: {args}")

    def run_command(self, *arguments):
        out, err = io.StringIO(), io.StringIO()
        with patch.object(tags, "ROOT", self.repo), patch.object(tags, "gh", self.fake_gh), \
                redirect_stdout(out), redirect_stderr(err):
            code = tags.main([str(self.download), *arguments])
        return code, out.getvalue(), err.getvalue()

    def remote_branches(self):
        return sorted(line.split("refs/heads/")[1] for line in self.git("ls-remote", "--heads", "origin").splitlines())

    def test_preview_changes_nothing(self):
        code, out, _ = self.run_command()
        self.assertEqual(code, 0)
        self.assertIn("**Sites:** 3 (previously 2). 1 added, 0 removed.", out)
        self.assertIn("Preview only", out)
        self.assertIn("still lists user names", out)
        self.assertNotIn("Lovelace", out)
        self.assertEqual(self.csv.read_bytes(), published(self.OLD))
        self.assertEqual(self.git("status", "--porcelain"), "")
        self.assertEqual(self.remote_branches(), ["main"])

    def test_tags_lists_the_export_and_changes_nothing(self):
        code, out, err = self.run_command("--tags")
        self.assertEqual(code, 0, err)
        self.assertIn("3 sites with 3 different tags.", out)
        self.assertRegex(out, r"(?m)^\s+2  WP\s+platform: WordPress$")
        self.assertIn("Nothing was written.", out)
        self.assertIn("still lists user names", out)
        self.assertNotIn("Lovelace", out)
        self.assertEqual(self.csv.read_bytes(), published(self.OLD))
        self.assertEqual(self.git("status", "--porcelain"), "")
        self.assertEqual(self.remote_branches(), ["main"])
        # A settings file that cannot be read does not stop the listing.
        with patch.object(dashboard_config, "current", side_effect=dashboard_config.ConfigError("broken")):
            code, out, err = self.run_command("--tags")
        self.assertEqual(code, 0, err)
        self.assertRegex(out, r"(?m)^\s+3  Core$")
        self.assertIn("could not be read", out)
        # --tags cannot be combined with a mode that writes.
        with self.assertRaises(SystemExit), redirect_stderr(io.StringIO()):
            tags.main([str(self.download), "--tags", "--pr"])

    def test_only_a_file_that_names_people_is_reported_as_one(self):
        self.assertTrue(tags.lists_user_names(export(self.NEW)))
        self.assertFalse(tags.lists_user_names(published(self.NEW)))
        self.assertFalse(tags.lists_user_names(export(self.NEW, users="")))
        # --tags is often pointed at the committed file, which holds the
        # placeholder. Nobody should be told to delete that one.
        self.download.write_bytes(published(self.NEW))
        for arguments in (("--tags",), ()):
            with self.subTest(arguments=arguments):
                code, out, err = self.run_command(*arguments)
                self.assertEqual(code, 0, err)
                self.assertNotIn("still lists user names", out)

    def test_write_replaces_only_the_local_files(self):
        code, out, _ = self.run_command("--write")
        self.assertEqual(code, 0)
        self.assertIn("Nothing is committed", out)
        self.assertEqual(self.csv.read_bytes(), published(self.NEW))
        self.assertEqual(sorted(path.name for path in self.csv.parent.iterdir()), ["site-tags-checked.json", "site-tags.csv"])
        self.assertEqual(json.loads((self.repo / tags.CHECKED_RELATIVE).read_text()), {"export_date": "2026-12-01"})
        self.assertEqual(self.git("status", "--porcelain"), "M data/site-tags.csv\n?? data/site-tags-checked.json")
        self.assertEqual(self.git("rev-parse", "HEAD"), self.main_commit)
        code, out, _ = self.run_command("--write")
        self.assertEqual(code, 0)
        self.assertIn("Nothing to do", out)

    def test_pull_request_is_one_commit_changing_only_the_tag_files(self):
        code, out, err = self.run_command("--pr")
        self.assertEqual(code, 0, err)
        self.assertIn("Pull request opened: https://example.invalid/pull/7", out)
        request = self.created[0]
        self.assertEqual((request["--base"], request["--head"]), ("main", self.BRANCH))
        self.assertEqual(request["--title"], "Update site tags data from Dec 1 Siteimprove export")
        self.assertIn("**Sites:** 3 (previously 2). 1 added, 0 removed.", request["body"])
        self.assertIn("## After merging", request["body"])

        def origin(*args):
            return self.git(*args, cwd=self.origin)
        self.assertEqual(self.remote_branches(), ["main", self.BRANCH])
        self.assertEqual(origin("rev-parse", "main"), self.main_commit)
        self.assertEqual(origin("rev-parse", f"{self.BRANCH}^"), self.main_commit)
        self.assertEqual(origin("diff", "--name-only", "main", self.BRANCH).splitlines(),
                         [tags.CHECKED_RELATIVE, tags.CSV_RELATIVE])
        committed = subprocess.check_output(["git", "show", f"{self.BRANCH}:{tags.CSV_RELATIVE}"], cwd=self.origin)
        self.assertEqual(committed, published(self.NEW))
        record = subprocess.check_output(["git", "show", f"{self.BRANCH}:{tags.CHECKED_RELATIVE}"], cwd=self.origin)
        self.assertEqual(json.loads(record), {"export_date": "2026-12-01"}, "the day the export was downloaded")
        message = origin("log", "-1", "--format=%B", self.BRANCH)
        self.assertIn("3 sites (previously 2): 1 added, 0 removed, 1 retagged.", message)
        self.assertIn("placeholder text instead of user names", message)
        self.assertNotIn("Lovelace", message + request["body"] + out)

        # The checkout the command ran from is exactly as it was.
        self.assertEqual(self.csv.read_bytes(), published(self.OLD))
        self.assertEqual(self.git("status", "--porcelain"), "")
        self.assertEqual(self.git("rev-parse", "--abbrev-ref", "HEAD"), "main")
        self.assertEqual(self.git("branch", "--format=%(refname:short)"), "main")
        self.assertEqual(len(self.git("worktree", "list").splitlines()), 1)

    def test_an_export_that_changed_nothing_still_records_the_check(self):
        self.download.write_bytes(export(self.OLD))
        downloaded = datetime(2026, 12, 1, 12).timestamp()
        os.utime(self.download, (downloaded, downloaded))
        # A preview says so and writes nothing.
        code, out, _ = self.run_command()
        self.assertEqual(code, 0)
        self.assertIn("already holds this export, so the tags are current. Nothing was written.", out)
        self.assertEqual(self.git("status", "--porcelain"), "")
        # --pr opens a pull request that changes only the record, which the reminder counts from.
        code, out, err = self.run_command("--pr")
        self.assertEqual(code, 0, err)
        self.assertIn("Pull request opened: https://example.invalid/pull/7", out)
        request = self.created[0]
        self.assertEqual(request["--title"], "Confirm site tags data from Dec 1 Siteimprove export")
        self.assertIn("matches `data/site-tags.csv` exactly", request["body"])
        self.assertEqual(self.git("diff", "--name-only", "main", self.BRANCH, cwd=self.origin), tags.CHECKED_RELATIVE)
        self.assertEqual(self.git("status", "--porcelain"), "", "the local checkout is left alone")
        # Once that is merged, the same export has nothing left to do.
        self.git("update-ref", "refs/heads/main", f"refs/heads/{self.BRANCH}", cwd=self.origin)
        code, out, _ = self.run_command("--pr")
        self.assertEqual(code, 0)
        self.assertIn("Nothing to do", out)
        self.assertEqual(len(self.created), 1)
        # An older download than the one recorded is no news either.
        older = datetime(2026, 11, 20, 12).timestamp()
        os.utime(self.download, (older, older))
        code, out, _ = self.run_command("--pr")
        self.assertIn("Nothing to do", out)
        self.assertEqual(len(self.created), 1)

    def test_pull_request_is_built_from_main_not_local_edits(self):
        self.csv.write_bytes(published(self.NEW))  # say, left over from --write
        code, out, err = self.run_command("--pr")
        self.assertEqual(code, 0, err)
        self.assertEqual(len(self.created), 1)
        self.assertIn("uncommitted changes", out)
        self.assertEqual(self.git("status", "--porcelain"), "M data/site-tags.csv")

    def test_second_request_is_refused_while_one_is_open(self):
        self.open_requests = [{"url": "https://example.invalid/pull/7", "headRefName": "update-site-tags-2026-11-01"},
                              {"url": "https://example.invalid/pull/8", "headRefName": "some-feature"}]
        code, _, err = self.run_command("--pr")
        self.assertEqual(code, 1)
        self.assertIn("already open: https://example.invalid/pull/7", err)
        self.assertEqual(self.created, [])
        self.assertEqual(self.remote_branches(), ["main"])

    def test_branch_name_left_from_an_earlier_run_is_not_reused(self):
        self.git("push", "--quiet", "origin", f"main:refs/heads/{self.BRANCH}")
        code, _, err = self.run_command("--pr")
        self.assertEqual(code, 0, err)
        self.assertEqual(self.created[0]["--head"], f"{self.BRANCH}-2")
        self.assertEqual(self.git("rev-parse", f"{self.BRANCH}", cwd=self.origin), self.main_commit)

    def test_filtered_export_is_refused_unless_forced(self):
        self.download.write_bytes(export(self.OLD[:1]))
        code, _, err = self.run_command("--pr")
        self.assertEqual(code, 1)
        self.assertIn("1 of the 2 sites in the current file are missing", err)
        self.assertEqual(self.created, [])
        self.assertEqual(self.remote_branches(), ["main"])
        code, _, err = self.run_command("--pr", "--force")
        self.assertEqual(code, 0, err)
        self.assertEqual(len(self.created), 1)

    def test_first_real_export_replaces_the_sample_export_without_a_comparison(self):
        # A new export that shares no site with the current file is normally refused...
        first = [site(50, "https://example.edu/x/"), site(51, "https://example.edu/y/")]
        self.download.write_bytes(export(first))
        code, _, err = self.run_command("--pr")
        self.assertEqual(code, 1)
        self.assertIn("2 of the 2 sites in the current file are missing", err)
        # ...but not while the repository still holds the template's sample data.
        (self.repo / "data" / "sites.json").write_text(json.dumps({"sample": True, "sites": []}))
        self.git("add", ".")
        self.git("commit", "--quiet", "-m", "sample data")
        self.git("push", "--quiet", "origin", "main")
        code, out, err = self.run_command()
        self.assertEqual(code, 0, err)
        self.assertIn("template's sample export, so there is nothing to compare with", out)
        self.assertIn("**Sites:** 2. There was no earlier file to compare with.", out)
        code, out, err = self.run_command("--pr")
        self.assertEqual(code, 0, err)
        self.assertEqual(len(self.created), 1)
        branch = self.created[0]["--head"]
        committed = subprocess.check_output(["git", "show", f"{branch}:{tags.CSV_RELATIVE}"], cwd=self.origin)
        self.assertEqual(committed, published(first))

    def test_damaged_export_stops_with_a_plain_message(self):
        self.download.write_bytes(b"\xff\xfe" + '"Tag name"\t"Sites"\n"Core"\t"10"'.encode("utf-16-le"))
        code, out, err = self.run_command("--write")
        self.assertEqual(code, 1)
        self.assertIn("Stopped: This is not the per-site export", err)
        self.assertEqual(self.csv.read_bytes(), published(self.OLD))


class ReminderTests(SettingsCase):
    NOW = datetime(2026, 12, 1, 17, tzinfo=timezone.utc)
    STALE, FRESH = "2026-10-23T16:29:26Z", "2026-12-01T14:32:29Z"
    REMINDER = {"number": 7, "title": "Refresh site-tags.csv (last updated 2026-10-23)"}

    def check(self, updated, issues, dry_run=False, assignees=(), sample=False, checked="null"):
        """`updated`: the last commit to the CSV; `checked`: to the record of the last check."""
        calls = []

        def fake_gh(*args):
            calls.append(args)
            if args[0] == "api":
                return checked if f"path={reminder.CHECKED_RELATIVE}&" in args[1] else updated
            return json.dumps(issues) if args[:2] == ("issue", "list") else ""

        with patch.object(reminder, "gh", fake_gh), \
                patch.object(reminder.sample_data, "folder_is_sample", return_value=sample):
            message = reminder.check(30, list(assignees), dry_run, now=self.NOW)
        self.asked = calls
        return message, [call for call in calls if call[:2] != ("issue", "list") and call[0] != "api"]

    def test_sample_data_needs_no_reminder(self):
        # The template's own export lists made-up sites; there is nothing to refresh yet.
        message, changes = self.check(self.STALE, [], sample=True)
        self.assertEqual(changes, [])
        self.assertEqual(self.asked, [], "GitHub is not even asked")
        self.assertIn("sample data", message)

    def test_stale_file_opens_one_assigned_issue(self):
        message, changes = self.check(self.STALE, [{"number": 3, "title": "Unrelated"}], assignees=["octocat"])
        self.assertEqual(len(changes), 1)
        self.assertEqual(changes[0][:4],
                         ("issue", "create", "--title", "Refresh site-tags.csv (last updated 2026-10-23)"))
        body = changes[0][changes[0].index("--body") + 1]
        self.assertIn("**2026-10-23**, 39 days ago", body)
        self.assertIn("python3 scripts/update_site_tags.py ~/Downloads/sites.csv --pr", body)
        self.assertEqual(changes[0][-2:], ("--assignee", "octocat"))
        self.assertIn("Opened a reminder issue", message)

    def test_open_reminder_is_not_repeated(self):
        message, changes = self.check(self.STALE, [self.REMINDER])
        self.assertEqual(changes, [])
        self.assertIn("Reminder #7 is already open", message)

    def test_refreshed_file_closes_the_reminder(self):
        message, changes = self.check(self.FRESH, [self.REMINDER])
        self.assertEqual(len(changes), 1)
        self.assertEqual(changes[0][:3], ("issue", "close", "7"))
        self.assertIn("imported on 2026-12-01", changes[0][-1])
        self.assertIn("Closed reminder #7", message)

    def test_an_export_that_changed_nothing_counts_as_an_import(self):
        # The CSV is old, but a recent import found it current and recorded the check.
        message, changes = self.check(self.STALE, [self.REMINDER], checked=self.FRESH)
        self.assertEqual(changes[0][:3], ("issue", "close", "7"))
        self.assertIn("last imported 0 days ago (2026-12-01)", message)
        self.assertEqual(self.check(self.STALE, [], checked=self.FRESH)[1], [], "no new reminder either")
        # The newer of the two counts, whichever it is.
        self.assertEqual(self.check(self.FRESH, [], checked=self.STALE)[1], [])
        self.assertIn("Opened", self.check(self.STALE, [], checked="2026-10-01T09:00:00Z")[0])
        with self.assertRaisesRegex(SystemExit, "no commits"):
            self.check("null", [])

    def test_fresh_file_boundary_and_dry_run_touch_nothing(self):
        self.assertEqual(self.check(self.FRESH, []), (
            "The site export was last imported 0 days ago (2026-12-01); the limit is 30. Nothing to do.", []))
        self.assertEqual(self.check("2026-11-01T17:00:00Z", [])[1], [])  # exactly 30 days is not stale yet
        message, changes = self.check(self.STALE, [], dry_run=True)
        self.assertEqual(changes, [])
        self.assertIn("Dry run: would open a reminder issue", message)
        message, changes = self.check(self.FRESH, [self.REMINDER], dry_run=True)
        self.assertEqual(changes, [])
        self.assertIn("Dry run: would close reminder #7", message)


if __name__ == "__main__":
    unittest.main()
