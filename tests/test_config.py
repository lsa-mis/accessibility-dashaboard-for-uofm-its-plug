"""Checks for the settings file: its checker (scripts/dashboard_config.py), and
that the page's reader (assets/config.js) arrives at the same settings."""

import copy
import io
import json
import shutil
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from support import ROOT, SETTINGS

import dashboard_config as config

# Every key, with values that differ from the defaults and need tidying.
FULL = {
    "_note": "keys that start with an underscore are notes",
    "unit": "  History Department ",
    "title": "History Web Accessibility",
    "slug": "history",
    "deadline": "2027-04-24",
    "trackingStart": "2026-11-05",
    "refreshLabel": " every night ",
    "timezone": "America/Chicago",
    "platforms": [
        {"name": "WordPress", "tags": ["WordPress", " WP ", "wp"], "tagPrefixes": ["WP-"]},
        {"name": " Drupal ", "tags": ["Drupal"], "_note": "notes are allowed here too"},
    ],
    "uncategorizedPlatform": "Other",
    "excludedTags": ["Test Sites", "test sites", "Development"],
    "nonAreaTags": ["History"],
    "readyLine": {"default": 98, "byPlatform": {"Drupal": 95, "Other": 90.5}},
    "scanStaleDays": 21,
    "ignoredHosts": ["Weblogin.Example.edu", "login.example.edu", "weblogin.example.edu"],
    "siteimproveAppUrl": "https://my2.EU.siteimprove.com/",
}
MINIMAL = {"unit": "Unit", "title": "Title", "slug": "unit", "platforms": [{"name": "WordPress", "tags": ["WP"]}]}


class ValidateTests(unittest.TestCase):
    def test_the_settings_file_in_this_repository_is_valid(self):
        settings = config.load()
        self.assertTrue(settings["title"])
        self.assertTrue(settings["platforms"])

    def test_values_are_tidied(self):
        settings = config.validate(FULL)
        self.assertEqual(settings["unit"], "History Department")
        self.assertEqual(settings["refreshLabel"], "every night")
        self.assertEqual(settings["platforms"], [
            {"name": "WordPress", "tags": ["wordpress", "wp"], "tagPrefixes": ["wp-"]},
            {"name": "Drupal", "tags": ["drupal"], "tagPrefixes": []},
        ])
        self.assertEqual(settings["excludedTags"], ["test sites", "development"], "lowercased, repeats dropped, order kept")
        self.assertEqual(settings["readyLine"], {"default": 98, "byPlatform": {"Drupal": 95, "Other": 90.5}})
        self.assertEqual(settings["ignoredHosts"], ["weblogin.example.edu", "login.example.edu"])
        self.assertEqual(settings["siteimproveAppUrl"], "https://my2.eu.siteimprove.com")
        self.assertNotIn("_note", settings)

    def test_optional_settings_have_defaults(self):
        settings = config.validate(MINIMAL)
        self.assertEqual({key: settings[key] for key in config.DEFAULTS}, config.DEFAULTS)
        self.assertEqual(settings["readyLine"], {"default": 98, "byPlatform": {}})
        self.assertIsNone(settings["deadline"])
        self.assertEqual(settings["siteimproveAppUrl"], "https://my2.us.siteimprove.com")
        self.assertIsNone(config.validate({**MINIMAL, "siteimproveAppUrl": None})["siteimproveAppUrl"],
                          "null turns the links into Siteimprove off")
        self.assertEqual(set(settings), set(config.KNOWN))

    def test_every_problem_is_reported_in_one_go(self):
        broken = {
            "unit": "", "slug": "Not A Slug", "platform": [],
            "deadline": "April 24", "timezone": "Detroit", "uncategorizedPlatform": "WordPress",
            "platforms": [
                {"name": "WordPress", "tags": ["WP"]},
                {"name": "WordPress", "tags": ["Other"]},
                {"name": "Drupal", "tags": ["WP"], "tag": []},
                {"name": "Empty"},
                {"tags": ["nameless"]},
                "not an object",
            ],
            "excludedTags": "Test Sites",
            "readyLine": {"default": 980, "byPlatform": {"Joomla": 95, "Drupal": "high"}, "extra": 1},
            "scanStaleDays": 0,
            "ignoredHosts": ["https://login.example.edu/sso"],
            "siteimproveAppUrl": "my2.us.siteimprove.com/Accessibility",
        }
        with self.assertRaises(config.ConfigError) as caught:
            config.validate(broken)
        message = str(caught.exception)
        for expected in (
            'Unknown setting "platform"', 'Missing required setting "title"', '"unit" must be a non-empty',
            '"slug" must be lowercase', '"deadline" must be a date', '"timezone" must be an IANA time zone',
            'Platform "WordPress" is listed twice', 'has the same name as "uncategorizedPlatform"',
            'The tag "wp" is listed under both "WordPress" and "Drupal"', "has unknown key(s) tag",
            'Platform "Empty" needs at least one entry', 'entry 5 needs a "name"', "entry 6 must be an object",
            '"excludedTags" must be a list', '"readyLine" has unknown key(s) extra',
            '"readyLine.default" must be a number from 0 to 100', 'names "Joomla", which is not a platform',
            '"readyLine.byPlatform.Drupal" must be a number', '"scanStaleDays" must be a whole number',
            "must be a bare host name", '"siteimproveAppUrl" must be the address',
        ):
            with self.subTest(expected=expected):
                self.assertIn(expected, message)
        with self.assertRaisesRegex(config.ConfigError, "one JSON object"):
            config.validate(["not", "an", "object"])

    def test_impossible_dates_and_booleans_are_refused(self):
        for key, value in (("deadline", "2027-02-30"), ("trackingStart", 20261105), ("scanStaleDays", True),
                           ("scanStaleDays", 14.5)):
            with self.subTest(key=key, value=value), self.assertRaises(config.ConfigError):
                config.validate({**MINIMAL, key: value})
        with self.assertRaises(config.ConfigError):
            config.validate({**MINIMAL, "readyLine": {"default": True}})


class LoadTests(unittest.TestCase):
    def run_main(self, *arguments):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = config.main(list(arguments))
        return code, out.getvalue(), err.getvalue()

    def test_missing_and_damaged_files_are_explained(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "settings.json"
            with self.assertRaisesRegex(config.ConfigError, "does not exist"):
                config.load(path)
            # A missing comma: every Python version reports it at the same place.
            path.write_text('{\n  "unit": "Unit"\n  "title": "Title"\n}', encoding="utf-8")
            with self.assertRaisesRegex(config.ConfigError, r"not valid JSON \(line 3, column 3\)"):
                config.load(path)
            path.write_text(json.dumps({**MINIMAL, "slug": "Bad Slug"}), encoding="utf-8")
            with self.assertRaisesRegex(config.ConfigError, "has settings that cannot be used"):
                config.load(path)

    def test_checker_prints_a_summary_or_the_problems(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "settings.json"
            path.write_text(json.dumps(FULL), encoding="utf-8")
            code, out, _ = self.run_main(str(path))
            self.assertEqual(code, 0)
            for expected in ("settings.json is valid.", "History Web Accessibility", 'slug "history"', "2027-04-24",
                             "WordPress, Drupal; everything else is Other", "98% (Drupal 95%, Other 90.5%)",
                             "after 21 days", "https://my2.eu.siteimprove.com"):
                self.assertIn(expected, out)
            path.write_text(json.dumps({**FULL, "siteimproveAppUrl": None, "color": "blue"}), encoding="utf-8")
            code, out, err = self.run_main(str(path))
            self.assertEqual((code, out), (1, ""))
            self.assertIn('Settings problem:', err)
            self.assertIn('Unknown setting "color"', err)

    def test_use_replaces_the_settings_for_one_run(self):
        self.addCleanup(config.use, None)
        config.use(SETTINGS)
        self.assertEqual(config.current()["unit"], "Test Unit")
        self.assertEqual(config.current()["excludedTags"], ["development"], "validated like a file")
        config.use(None)
        self.assertEqual(config.current(), config.load(), "back to the file")


@unittest.skipUnless(shutil.which("node"), "Node.js is needed to compare the page's reader with the checker")
class PageReaderTests(unittest.TestCase):
    """assets/config.js never complains, so it must fill gaps exactly as the checker does."""

    def page_settings(self, *raw):
        script = ("const config = require(process.argv[1]);"
                  "const inputs = JSON.parse(require('fs').readFileSync(0, 'utf8'));"
                  "console.log(JSON.stringify(inputs.map(config.normalize)));")
        done = subprocess.run(["node", "-e", script, str(ROOT / "assets" / "config.js")],
                              input=json.dumps(raw), capture_output=True, text=True, check=True)
        return json.loads(done.stdout)

    def test_page_and_checker_agree_on_valid_files(self):
        shipped = json.loads(config.CONFIG_PATH.read_text(encoding="utf-8"))
        without_links = {**MINIMAL, "siteimproveAppUrl": None}
        cases = {"this repository's file": shipped, "every key": FULL, "required keys only": MINIMAL,
                 "the tests' settings": SETTINGS, "links off": without_links}
        for (label, raw), page in zip(cases.items(), self.page_settings(*cases.values())):
            with self.subTest(case=label):
                self.assertEqual(page, config.validate(copy.deepcopy(raw)))

    def test_page_falls_back_to_defaults_where_the_checker_would_stop(self):
        page = self.page_settings({"unit": 5, "platforms": [{"name": "WordPress", "tags": "WP"}, {"tags": ["x"]}],
                                   "readyLine": {"default": 980, "byPlatform": {"Joomla": 95}},
                                   "deadline": "2027-02-30", "scanStaleDays": 0, "siteimproveAppUrl": "nonsense"},
                                  None)[0]
        self.assertEqual(page["unit"], "")
        self.assertEqual(page["platforms"], [{"name": "WordPress", "tags": [], "tagPrefixes": []}])
        self.assertEqual(page["readyLine"], {"default": 98, "byPlatform": {}})
        self.assertIsNone(page["deadline"])
        self.assertEqual(page["scanStaleDays"], 14)
        self.assertEqual(page["siteimproveAppUrl"], "https://my2.us.siteimprove.com")


if __name__ == "__main__":
    unittest.main()
