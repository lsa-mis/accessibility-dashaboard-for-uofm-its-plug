#!/usr/bin/env python3
"""Read and check dashboard.config.json, the one settings file.

Every unit-specific value lives in that file: the dashboard's name, the
deadline, which Siteimprove tags mean which platform, the line a site must
reach to be ready for manual testing, and so on. The page reads it in the
browser (assets/config.js); the Python scripts read it through this module.

    python3 scripts/dashboard_config.py              # check the file and print a summary
    python3 scripts/dashboard_config.py other.json   # check another file

Each key is described in docs/configuration.md. Both readers apply the same
defaults; tests/test_config.py compares their output so they cannot drift.
"""

from __future__ import annotations

import json
import re
import sys
from datetime import date
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "dashboard.config.json"

# Keys a settings file may hold. Anything else is reported as a mistake, so a
# typo such as "platform" cannot silently fall back to a default. Keys that
# start with "_" or "$" are ignored: use them for notes, as JSON has no comments.
REQUIRED = ("unit", "title", "slug", "platforms")
DEFAULTS: dict[str, Any] = {
    "deadline": None,
    "refreshLabel": "",
    "timezone": "UTC",
    "uncategorizedPlatform": "Uncategorized",
    "excludedTags": [],
    "nonAreaTags": [],
    "readyLine": {"default": 98, "byPlatform": {}},
    "scanStaleDays": 14,
    "trackingStart": None,
    "ignoredHosts": [],
    "siteimproveAppUrl": "https://my2.us.siteimprove.com",
}
KNOWN = (*REQUIRED, *DEFAULTS)

SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
HOSTNAME = re.compile(r"^[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?$")
APP_URL = re.compile(r"^https://[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?$")


class ConfigError(ValueError):
    """The settings file is missing, unreadable or holds a value that cannot be used."""


def normalize_tag(tag: str) -> str:
    """Tags are compared without regard to case or surrounding spaces."""
    return tag.strip().lower()


def _text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _iso_date(value: Any) -> bool:
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


def _tag_list(raw: Any, label: str, problems: list[str]) -> list[str]:
    if not isinstance(raw, list) or not all(_text(item) for item in raw):
        problems.append(f'"{label}" must be a list of tag names, for example ["Test Sites"].')
        return []
    tags = [normalize_tag(item) for item in raw]
    return list(dict.fromkeys(tags))  # keep the order, drop repeats


def validate(raw: Any) -> dict[str, Any]:
    """Return the settings with defaults applied and tags lowercased.

    Raises ConfigError naming every problem found, not only the first, so one
    run of the checker is enough to fix the file.
    """
    if not isinstance(raw, dict):
        raise ConfigError("The settings file must hold one JSON object: { ... }.")
    problems: list[str] = []
    given = {key: value for key, value in raw.items() if not key.startswith(("_", "$"))}

    for key in given:
        if key not in KNOWN:
            problems.append(f'Unknown setting "{key}". Known settings: {", ".join(KNOWN)}.')
    for key in REQUIRED:
        if key not in given:
            problems.append(f'Missing required setting "{key}".')

    settings: dict[str, Any] = {}

    for key in ("unit", "title"):
        if key in given and not _text(given[key]):
            problems.append(f'"{key}" must be a non-empty piece of text.')
        settings[key] = given.get(key).strip() if _text(given.get(key)) else ""

    slug = given.get("slug")
    if "slug" in given and not (isinstance(slug, str) and SLUG.fullmatch(slug)):
        problems.append('"slug" must be lowercase letters, digits and single hyphens, for example "example-unit". '
                        "It names downloaded files and the browser's saved-password entry.")
    settings["slug"] = slug if isinstance(slug, str) else ""

    for key in ("deadline", "trackingStart"):
        value = given.get(key, DEFAULTS[key])
        if value is not None and not _iso_date(value):
            problems.append(f'"{key}" must be a date written as "YYYY-MM-DD", or null.')
            value = None
        settings[key] = value

    label = given.get("refreshLabel", DEFAULTS["refreshLabel"])
    if not isinstance(label, str):
        problems.append('"refreshLabel" must be text, for example "every night at 2 a.m. Detroit time".')
        label = ""
    settings["refreshLabel"] = label.strip()

    zone = given.get("timezone", DEFAULTS["timezone"])
    try:
        if not _text(zone):
            raise ZoneInfoNotFoundError(zone)
        ZoneInfo(zone)
    except (ZoneInfoNotFoundError, ValueError, OSError):
        problems.append(f'"timezone" must be an IANA time zone name such as "America/Detroit" (found {zone!r}).')
        zone = DEFAULTS["timezone"]
    settings["timezone"] = zone

    other = given.get("uncategorizedPlatform", DEFAULTS["uncategorizedPlatform"])
    if not _text(other):
        problems.append('"uncategorizedPlatform" must be a non-empty name, for example "Uncategorized".')
        other = DEFAULTS["uncategorizedPlatform"]
    settings["uncategorizedPlatform"] = other.strip()

    # Platforms: an ordered list; the first platform with a matching tag wins.
    platforms: list[dict[str, Any]] = []
    claimed: dict[str, str] = {}
    raw_platforms = given.get("platforms", [])
    if not isinstance(raw_platforms, list):
        problems.append('"platforms" must be a list: [ { "name": "WordPress", "tags": ["WP"] }, ... ].')
        raw_platforms = []
    for position, entry in enumerate(raw_platforms, start=1):
        where = f'"platforms" entry {position}'
        if not isinstance(entry, dict):
            problems.append(f"{where} must be an object with a name and tags.")
            continue
        unknown = [key for key in entry if key not in ("name", "tags", "tagPrefixes") and not key.startswith(("_", "$"))]
        if unknown:
            problems.append(f'{where} has unknown key(s) {", ".join(unknown)}. Use "name", "tags" and "tagPrefixes".')
        name = entry.get("name")
        if not _text(name):
            problems.append(f'{where} needs a "name".')
            continue
        name = name.strip()
        where = f'Platform "{name}"'
        if name in (platform["name"] for platform in platforms):
            problems.append(f"{where} is listed twice.")
            continue
        if name == settings["uncategorizedPlatform"]:
            problems.append(f'{where} has the same name as "uncategorizedPlatform". '
                            "That name is kept for sites no platform claims.")
        tags = _tag_list(entry.get("tags", []), f"{name}: tags", problems)
        prefixes = _tag_list(entry.get("tagPrefixes", []), f"{name}: tagPrefixes", problems)
        if not tags and not prefixes:
            problems.append(f'{where} needs at least one entry in "tags" or "tagPrefixes", or no site can match it.')
        for tag in tags:
            if tag in claimed:
                problems.append(f'The tag "{tag}" is listed under both "{claimed[tag]}" and "{name}". '
                                "The first platform in the list would always win; remove one.")
            claimed.setdefault(tag, name)
        platforms.append({"name": name, "tags": tags, "tagPrefixes": prefixes})
    settings["platforms"] = platforms

    settings["excludedTags"] = _tag_list(given.get("excludedTags", []), "excludedTags", problems)
    settings["nonAreaTags"] = _tag_list(given.get("nonAreaTags", []), "nonAreaTags", problems)

    # Ready-for-manual-testing line: one default, optional per-platform values.
    ready = given.get("readyLine", DEFAULTS["readyLine"])
    line = {"default": DEFAULTS["readyLine"]["default"], "byPlatform": {}}
    if not isinstance(ready, dict):
        problems.append('"readyLine" must be an object: { "default": 98, "byPlatform": { } }.')
    else:
        unknown = [key for key in ready if key not in ("default", "byPlatform") and not key.startswith(("_", "$"))]
        if unknown:
            problems.append(f'"readyLine" has unknown key(s) {", ".join(unknown)}. Use "default" and "byPlatform".')
        default = ready.get("default", line["default"])
        if not _number(default) or not 0 <= default <= 100:
            problems.append('"readyLine.default" must be a number from 0 to 100, for example 98.')
        else:
            line["default"] = default
        by_platform = ready.get("byPlatform", {})
        if not isinstance(by_platform, dict):
            problems.append('"readyLine.byPlatform" must be an object such as { "Drupal": 95 }.')
            by_platform = {}
        names = {platform["name"] for platform in platforms} | {settings["uncategorizedPlatform"]}
        for name, value in by_platform.items():
            if name not in names:
                problems.append(f'"readyLine.byPlatform" names "{name}", which is not a platform in "platforms". '
                                f'Platform names here: {", ".join(sorted(names)) or "none"}.')
            elif not _number(value) or not 0 <= value <= 100:
                problems.append(f'"readyLine.byPlatform.{name}" must be a number from 0 to 100.')
            else:
                line["byPlatform"][name] = value
    settings["readyLine"] = line

    days = given.get("scanStaleDays", DEFAULTS["scanStaleDays"])
    if not isinstance(days, int) or isinstance(days, bool) or days < 1:
        problems.append('"scanStaleDays" must be a whole number of days, 1 or more.')
        days = DEFAULTS["scanStaleDays"]
    settings["scanStaleDays"] = days

    hosts = given.get("ignoredHosts", [])
    if not isinstance(hosts, list) or not all(_text(host) for host in hosts):
        problems.append('"ignoredHosts" must be a list of host names, for example ["weblogin.umich.edu"].')
        hosts = []
    cleaned_hosts = []
    for host in hosts:
        host = host.strip().lower()
        if not HOSTNAME.fullmatch(host):
            problems.append(f'"ignoredHosts" entry {host!r} must be a bare host name: no "https://", path or port.')
        elif host not in cleaned_hosts:
            cleaned_hosts.append(host)
    settings["ignoredHosts"] = cleaned_hosts

    # Where "Open in Siteimprove" links go; null turns those links off.
    app = given.get("siteimproveAppUrl", DEFAULTS["siteimproveAppUrl"])
    if app is not None:
        cleaned = app.strip().rstrip("/").lower() if isinstance(app, str) else ""
        if not APP_URL.fullmatch(cleaned):
            problems.append('"siteimproveAppUrl" must be the address of the Siteimprove app with no path, for example '
                            '"https://my2.us.siteimprove.com", or null for no links into Siteimprove.')
            cleaned = DEFAULTS["siteimproveAppUrl"]
        app = cleaned
    settings["siteimproveAppUrl"] = app

    if problems:
        raise ConfigError("\n".join(f"- {problem}" for problem in problems))
    return settings


def load(path: Path | None = None) -> dict[str, Any]:
    """Read, check and return the settings from `path` (default: dashboard.config.json)."""
    path = path or CONFIG_PATH
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ConfigError(f"{path} does not exist. Copy it from the template; docs/configuration.md lists every key.") from None
    except json.JSONDecodeError as error:
        raise ConfigError(f"{path} is not valid JSON (line {error.lineno}, column {error.colno}): {error.msg}. "
                          "Look for a missing comma, a trailing comma or an unclosed quote.") from None
    try:
        return validate(raw)
    except ConfigError as error:
        raise ConfigError(f"{path} has settings that cannot be used:\n{error}") from None


_current: dict[str, Any] | None = None


def current() -> dict[str, Any]:
    """The settings from dashboard.config.json, read once per run."""
    global _current
    if _current is None:
        _current = load()
    return _current


def use(settings: dict[str, Any] | None) -> None:
    """Replace the settings for this run (tests), or pass None to read the file again."""
    global _current
    _current = validate(settings) if settings is not None else None


def summary(settings: dict[str, Any]) -> str:
    platforms = ", ".join(platform["name"] for platform in settings["platforms"]) or "none"
    line = settings["readyLine"]
    overrides = ", ".join(f"{name} {value}%" for name, value in line["byPlatform"].items())
    return "\n".join([
        f'  Name:            {settings["title"]}',
        f'  Unit:            {settings["unit"]} (slug "{settings["slug"]}")',
        f'  Deadline:        {settings["deadline"] or "none"}',
        f'  Time zone:       {settings["timezone"]}',
        f"  Platforms:       {platforms}; everything else is {settings['uncategorizedPlatform']}",
        f'  Hidden tags:     {", ".join(settings["excludedTags"]) or "none"}',
        f'  Ready line:      {line["default"]}%' + (f" ({overrides})" if overrides else ""),
        f'  Scan is stale:   after {settings["scanStaleDays"]} days',
        f'  Tracking start:  {settings["trackingStart"] or "first saved snapshot"}',
        f'  Ignored hosts:   {", ".join(settings["ignoredHosts"]) or "none"}',
        f'  Siteimprove app: {settings["siteimproveAppUrl"] or "none, so no links into Siteimprove"}',
    ])


def main(argv: list[str] | None = None) -> int:
    arguments = sys.argv[1:] if argv is None else argv
    path = Path(arguments[0]) if arguments else CONFIG_PATH
    try:
        settings = load(path)
    except ConfigError as error:
        print(f"Settings problem: {error}", file=sys.stderr)
        return 1
    print(f"{path.name} is valid.\n{summary(settings)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
