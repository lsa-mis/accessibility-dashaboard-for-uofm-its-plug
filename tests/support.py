"""Shared by the Python tests: fixed settings and the path to the scripts.

Tests must pass whatever dashboard.config.json holds in the repository they
run in, so every test that reads settings uses SETTINGS below instead.
"""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import dashboard_config  # noqa: E402  (needs the path set above)

SETTINGS = {
    "unit": "Test Unit",
    "title": "Test Unit Web Accessibility Data Dashboard",
    "slug": "test-unit",
    "timezone": "America/Detroit",
    "platforms": [
        {"name": "WordPress", "tags": ["WordPress", "WP"], "tagPrefixes": ["WP-"]},
        {"name": "Drupal", "tags": ["Drupal"]},
    ],
    "excludedTags": ["Development"],
    "nonAreaTags": ["Test Unit"],
    "ignoredHosts": ["login.example.edu"],
}


class SettingsCase(unittest.TestCase):
    """A test case that runs with SETTINGS, not the repository's settings file.

    A subclass with its own setUp must call super().setUp().
    """

    def setUp(self):
        super().setUp()
        dashboard_config.use(SETTINGS)
        self.addCleanup(dashboard_config.use, None)
