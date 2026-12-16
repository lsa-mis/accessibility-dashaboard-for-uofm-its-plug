#!/usr/bin/env python3
"""
Fetch site-level accessibility data from the Siteimprove API and write the
two JSON snapshots the dashboard (index.html) reads:

  data/sites.json — per-site overview with scores, target % (estimated when
                    Siteimprove has no target yet), pages scanned, scan
                    status, A/AA/AAA breakdowns
  data/rules.json — cross-site rollup of failing accessibility rules; each
                    global rule row also lists the sites that have it as
                    "sites": [[site_id, occurrences, pages, points], ...],
                    sorted by occurrences descending, where points is
                    Siteimprove's "points you can gain" (null when unknown);
                    by_tag rows stay count-only

Site labels (tags) are merged in from data/site-tags.csv, an export from the
Siteimprove interface, because the public API does not return them.

Auth: HTTP Basic. Username = SITEIMPROVE_EMAIL, password = SITEIMPROVE_API_KEY.

Environment variables (all but the two credentials are optional):

  SITEIMPROVE_EMAIL            the key's API username (usually an email address)
  SITEIMPROVE_API_KEY          API key
  SITEIMPROVE_API_ROOT         default https://api.siteimprove.com/v2; point it
                               at scripts/stand_in_api.py to run without an account
  SITEIMPROVE_OUTPUT_DIR       where to write the two files (default: data/)
  SITEIMPROVE_SITE_TAGS_CSV    the site export to merge (default: data/site-tags.csv)
  SITEIMPROVE_MAX_WORKERS      sites fetched at once (default 8)
  SITEIMPROVE_TIMEOUT          seconds to wait for one response (default 300)
  SITEIMPROVE_SCAN_STALE_DAYS  overrides "scanStaleDays" in dashboard.config.json

Nothing is written unless every site was collected: a failed run leaves the
last good files exactly as they were. See docs/architecture.md.

    python3 scripts/fetch_siteimprove.py           # collect and write the two files
    python3 scripts/fetch_siteimprove.py --check   # only sign in and count the sites

--check is for trying a new API key. It asks for the API username and the key
when they are not in the environment, and writes nothing.
"""

from __future__ import annotations

import argparse
import csv
import getpass
import json
import math
import os
import re
import sys
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence
from urllib.parse import urlencode, urlparse

import requests

import dashboard_config
import sample_data
from site_urls import is_junk_url

API_ROOT = os.environ.get("SITEIMPROVE_API_ROOT", "https://api.siteimprove.com/v2").rstrip("/")
PAGE_SIZE = 100
LIST_READS = 2  # a paged list that does not add up is read once more before the run gives up
# Seconds to wait for each API response. Siteimprove can take over two
# minutes to answer for very large sites, and 120s failed whole refreshes.
REQUEST_TIMEOUT = int(os.environ.get("SITEIMPROVE_TIMEOUT", "300"))
MAX_RETRIES = 5
RETRY_BACKOFF_SECONDS = 5
MAX_WORKERS = int(os.environ.get("SITEIMPROVE_MAX_WORKERS", "8"))
# Per-site responses meaning "no data for this site": 403/404 when a module
# isn't licensed or the resource doesn't exist, and 400 for sites Siteimprove
# has never scanned (0 pages, no status), which have no target, issues, PDFs
# or crawl record yet. These are recorded as unavailable, never as zero.
# Rate limits (429), server errors (5xx) and auth failures still fail the run.
UNAVAILABLE_STATUSES = (400, 403, 404)

LEVEL_KEYS = ("A", "AA", "AAA", "ARIA", "BP")

# Siteimprove's "points you can gain" for one check on one site, as its Issues
# table shows it. The API doesn't return it, but it is worked out from counts
# the API does return: each check is worth an equal share of the accessibility
# score (90 points across the 57 WCAG 2.1 checks, 10 across the 19 best-practice
# checks, ARIA and Siteimprove's own), times ln(1 + failed) / ln(1 + checked),
# where checked = failed + passed. Compared with every row of the Issues table
# exports of three real sites (December 2026, site names removed, in
# tests/fixtures/siteimprove-points.csv): all 69 non-contrast values match to
# the hundredth. No count-based formula reproduces colour contrast; Siteimprove
# likely weighs how far each text misses the required ratio, which the API
# doesn't expose, so contrast gets no points from the formula.
# docs/points.md explains the calculation and how to check it again.
POINTS_PER_WCAG_CHECK = 90 / 57
POINTS_PER_BEST_PRACTICE_CHECK = 10 / 19
# Checks given no points, with the reason the dashboard shows.
NO_POINTS_RULES = {
    66: "Siteimprove scores colour contrast its own way, so points aren't calculated for it.",
    69: ("Siteimprove scores colour contrast its own way, so a site's points for it are what's left of "
         "its target score gap after its other Level A, AA and ARIA problems. Blank where that doesn't add up."),
    113: "A WCAG 2.2 check: Siteimprove's WCAG 2.1 scoring doesn't count it.",
}
# AA colour contrast (rule 69) is in the site target, but no formula on the
# API's counts gives its points. Its points are instead what's left of the
# target gap (target score - score) after the site's other target checks,
# taken only when that's one check's worth. In the large account this was
# worked out on, sites without contrast failures had a leftover of about 0 in
# 89% of cases, and sites with them had 0 to 1.58 in 91%.
CONTRAST_AA_RULE = 69
LEFTOVER_TOLERANCE = 0.05
# Only the site target's checks get points: Level A, AA and ARIA. The site's
# target score is its score plus the points of those checks (it tallied for
# two of the three exported sites), so these points are what fixing an issue
# adds toward the target. Fixing an AAA or best-practice check raises the score
# and the target score by the same amount, so the gap stays the same and those
# checks get none.
TARGET_LEVELS = ("A", "AA", "ARIA")
NOT_IN_TARGET_NOTE = ("Not part of the site target (Level A, AA and ARIA). Fixing it raises a site's score and "
                      "its target score by the same amount, so the gap between them stays the same.")

SITE_TAG_CSV_PATH = Path(__file__).resolve().parent.parent / "data" / "site-tags.csv"
TAG_SPLIT_RE = re.compile(r"[,|;]")


def utc_now() -> datetime:
    """The current time. A function of its own so scripts/make_sample_data.py
    can pin it while it builds dated sample snapshots."""
    return datetime.now(timezone.utc)


def site_tags_path() -> Path:
    """The Siteimprove site export to merge: data/site-tags.csv, unless
    SITEIMPROVE_SITE_TAGS_CSV names another file."""
    return Path(os.environ.get("SITEIMPROVE_SITE_TAGS_CSV") or SITE_TAG_CSV_PATH)


def _detect_csv_encoding(path: Path) -> str:
    """Sniff a BOM to pick UTF-16 vs UTF-8 (Siteimprove exports as UTF-16)."""
    with path.open("rb") as handle:
        head = handle.read(4)
    if head[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return "utf-16"
    return "utf-8-sig"


def _detect_csv_delimiter(path: Path, encoding: str) -> str:
    """Tab if the header line contains tabs, otherwise comma."""
    with path.open(encoding=encoding, newline="") as handle:
        first_line = handle.readline()
    return "\t" if "\t" in first_line else ","


def _norm_header(key: str | None) -> str:
    """Normalize a header so 'Site ID' / 'site_id' / 'site id' all match."""
    return (key or "").strip().lower().replace(" ", "_")


def load_site_tag_csv(path: Path | None = None) -> tuple[
    dict[int, list[str]], dict[str, list[str]], dict[str, list[str]]
]:
    """Load admin-configured site labels from a Siteimprove CSV export.

    The site-tags endpoint at my2.us.siteimprove.com requires session
    cookies, so a cron-driven workflow can't pull it directly. Instead we
    accept the CSV/TSV exported from the Siteimprove UI ("Settings >
    Sites > Export") and merge it onto each row when the script runs.

    Auto-detects:
      - encoding: UTF-16 (Siteimprove default) or UTF-8 with BOM
      - delimiter: tab (Siteimprove default) or comma
      - column names: case-insensitive, spaces or underscores fine
        ("Site ID" / "site_id", "Site URL" / "url", "Site name" /
         "site_name", "Tags" / "labels")

    Tag values are split on comma / pipe / semicolon, so the
    Siteimprove export's "WordPress, Humanities, Research" cells parse cleanly.

    Returns (by_id, by_url, by_name), with an entry for every site in the
    file. A site with no tags keeps an empty list: the file says it has none,
    so a match on its ID or URL has to end the search there. Left out, that
    site would fall through to the name lookup and take the tags of any other
    site with the same name. A URL or a name that is on several rows with
    different tags is left out of its lookup, because it does not say which
    site is meant. Empty dicts if the file is missing.
    """
    path = path or site_tags_path()
    if not path.exists():
        return {}, {}, {}
    encoding = _detect_csv_encoding(path)
    delimiter = _detect_csv_delimiter(path, encoding)
    by_id: dict[int, list[str]] = {}
    by_url: dict[str, list[str]] = {}
    by_name: dict[str, list[str]] = {}
    unclear_urls: set[str] = set()
    unclear_names: set[str] = set()
    row_count = tagged = 0

    def remember(lookup: dict[str, list[str]], unclear: set[str], key: str, tags: list[str]) -> None:
        """One answer per URL or name. Rows that disagree leave none."""
        if set(lookup.setdefault(key, tags)) != set(tags):
            unclear.add(key)
    with path.open(newline="", encoding=encoding) as handle:
        reader = csv.DictReader(handle, delimiter=delimiter)
        # Guard against the WRONG Siteimprove export. The UI also offers a
        # tag-summary report (columns: Tag name / Sites / Users / Pages —
        # one row per TAG); feeding that in here would silently produce
        # zero lookups and wipe every tag on the next fetch. Fail loudly
        # instead so the mistake is caught at run time.
        headers = { _norm_header(h) for h in (reader.fieldnames or []) }
        if not headers & {"site_id", "id", "site_url", "url", "site_name", "name"}:
            sys.exit(
                f"{path} does not look like the per-site inventory export "
                f"(headers found: {sorted(headers)}). Expected columns like "
                f"'Site ID' / 'Site URL' / 'Site name' / 'Tags'. In "
                f"Siteimprove use Settings → Sites → (site list) → Export — "
                f"not the tag-summary report."
            )
        for raw in reader:
            row_count += 1
            row = {_norm_header(k): (v or "") for k, v in raw.items()}
            tags_field = row.get("tags") or row.get("labels") or ""
            tags = [t.strip() for t in TAG_SPLIT_RE.split(tags_field) if t.strip()]
            tagged += bool(tags)
            site_id_raw = row.get("site_id") or row.get("id")
            if site_id_raw:
                try:
                    by_id[int(str(site_id_raw).strip())] = tags
                except ValueError:
                    pass
            url = (row.get("site_url") or row.get("url") or "").strip().rstrip("/")
            if url:
                remember(by_url, unclear_urls, url, tags)
            name = (row.get("site_name") or row.get("name") or "").strip().lower()
            if name:
                remember(by_name, unclear_names, name, tags)
    for lookup, unclear in ((by_url, unclear_urls), (by_name, unclear_names)):
        for key in unclear:
            del lookup[key]
    shared = len(unclear_urls) + len(unclear_names)
    print(
        f"  read the site export ({encoding}, "
        f"{'tab' if delimiter == chr(9) else 'comma'}-separated): "
        f"{row_count} rows, {tagged} with tags; "
        f"matched {len(by_id)} by id, {len(by_url)} by url, {len(by_name)} by name"
        + (f" ({shared} URL(s) or name(s) shared by rows with different tags are not used)" if shared else ""),
        file=sys.stderr,
    )
    return by_id, by_url, by_name


def _norm_site_url(url: str | None) -> str:
    """Canonical URL for matching: lowercased, scheme/www stripped, no
    trailing slash — so 'https://www.Example.edu/geology/' matches
    'example.edu/geology'."""
    u = (url or "").strip().lower()
    for prefix in ("https://", "http://"):
        if u.startswith(prefix):
            u = u[len(prefix):]
            break
    if u.startswith("www."):
        u = u[4:]
    return u.rstrip("/")


def load_inventory_rows(path: Path | None = None) -> list[dict[str, Any]]:
    """Parse the Siteimprove CSV export into full rows (id, name, url, tags).
    load_site_tag_csv gives the tag lookups; this gives the rows themselves,
    tagged or not — the inventory is the authoritative list of which sites
    exist, including any that the public API doesn't return."""
    path = path or site_tags_path()
    if not path.exists():
        return []
    encoding = _detect_csv_encoding(path)
    delimiter = _detect_csv_delimiter(path, encoding)
    rows: list[dict[str, Any]] = []
    with path.open(newline="", encoding=encoding) as handle:
        reader = csv.DictReader(handle, delimiter=delimiter)
        for raw in reader:
            row = {_norm_header(k): (v or "") for k, v in raw.items()}
            url = (row.get("site_url") or row.get("url") or "").strip()
            name = (row.get("site_name") or row.get("name") or "").strip()
            if not url and not name:
                continue
            site_id = None
            site_id_raw = row.get("site_id") or row.get("id")
            if site_id_raw:
                try:
                    site_id = int(str(site_id_raw).strip())
                except ValueError:
                    pass
            tags_field = row.get("tags") or row.get("labels") or ""
            tags = [t.strip() for t in TAG_SPLIT_RE.split(tags_field) if t.strip()]
            rows.append({"site_id": site_id, "name": name or url,
                         "url": url, "tags": tags,
                         "pages": count_or_none((row.get("pages_crawled_in_last_scan") or "").replace(",", ""))})
    return rows


def append_inventory_only_sites(
    site_rows: list[dict[str, Any]],
    inventory_rows: list[dict[str, Any]],
) -> int:
    """Append stub rows for inventory sites the API didn't return, so the
    dashboard shows the FULL portfolio. Stubs carry identity + tags but no
    metrics: nothing was collected for them, so every count is unavailable
    (None, with issues_available and pdfs_available False), never zero.
    Returns how many were added."""
    known_ids = {r.get("id") for r in site_rows if r.get("id") is not None}
    known_urls = {_norm_site_url(r.get("url")) for r in site_rows if r.get("url")}
    added = 0
    for inv in inventory_rows:
        if is_junk_url(inv["url"]):
            continue  # login gateways / auth redirects, not sites
        norm = _norm_site_url(inv["url"])
        if (inv["site_id"] in known_ids) or (norm and norm in known_urls):
            continue
        if norm:
            known_urls.add(norm)  # dedupe repeated inventory rows
        if inv["site_id"] is not None:
            known_ids.add(inv["site_id"])
        labels = inv["tags"]  # authoritative only — no inferred fallback
        site_rows.append({
            "id": inv["site_id"],
            "site_name": inv["name"],
            "url": inv["url"],
            "score": None, "target_score": None, "target_percentage": None,
            # Pages scanned per the export (the API didn't return the site).
            "pages": inv.get("pages"),
            "pages_source": "csv" if inv.get("pages") is not None else None,
            "pages_with_issues": None,
            "visits": None, "policies": None,
            "issues": None, "issue_types": None, "issues_available": False,
            "by_level": {}, "other_conformance": {},
            "tags": [f"tag:{t}" for t in labels],
            "pdf_count": None, "pdfs_with_issues": None, "pdf_total_issues": None,
            "pdfs_available": False,
            "misspellings": None, "potential_misspellings": None,
            "misspelling_pages": None,
            "errors": None,
            "source": "inventory",  # not returned by the Siteimprove API
        })
        added += 1
    return added


def check_inventory_matches_account(
    sites: list[dict[str, Any]],
    inventory_rows: list[dict[str, Any]],
) -> None:
    """Stop when the site export plainly belongs to another account.

    The export and the API describe the same Siteimprove account, so they
    share most of their sites. When not one site in the file was returned by
    the API, the file is the template's sample export or one from another
    account. Carrying on would publish every site untagged and add the
    file's sites to the dashboard as if they were this account's."""
    if not sites or not inventory_rows:
        return
    api_ids = {site.get("id") for site in sites if site.get("id") is not None}
    api_urls = {_norm_site_url(site.get("url")) for site in sites if site.get("url")}
    for row in inventory_rows:
        if row["site_id"] in api_ids or (row["url"] and _norm_site_url(row["url"]) in api_urls):
            return
    sys.exit(
        f"{site_tags_path()} does not match this Siteimprove account: none of its "
        f"{len(inventory_rows)} sites were returned by the API.\n"
        "  If it is still the template's sample file, replace it with your own export "
        "(see docs/site-tags.md),\n  or delete it to run without tags."
    )


def lookup_csv_tags(
    site: dict[str, Any],
    by_id: dict[int, list[str]],
    by_url: dict[str, list[str]],
    by_name: dict[str, list[str]],
) -> list[str]:
    """Return admin-configured tag names for one site, matched by id then url then name.

    The first lookup that knows the site answers, even when its answer is
    "no tags": an untagged site must not go on to borrow a namesake's."""
    site_id = site.get("id")
    if site_id is not None and site_id in by_id:
        return by_id[site_id]
    url = (site.get("url") or "").strip().rstrip("/")
    if url and url in by_url:
        return by_url[url]
    name = ((site.get("site_name") or site.get("name") or "")).strip().lower()
    if name and name in by_name:
        return by_name[name]
    return []


def env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        sys.exit(f"Missing required env var: {name}")
    return value


def get(session: requests.Session, url: str) -> dict[str, Any]:
    for attempt in range(1, MAX_RETRIES + 1):
        # Network-level failures (read/connect timeouts, dropped connections)
        # raise before we get a response. Retry them with backoff just like
        # 429/5xx — a single transient timeout must not kill the whole run.
        try:
            response = session.get(url, timeout=REQUEST_TIMEOUT)
        except (requests.exceptions.Timeout,
                requests.exceptions.ConnectionError,
                requests.exceptions.ChunkedEncodingError) as exc:
            if attempt == MAX_RETRIES:
                raise
            sleep_for = RETRY_BACKOFF_SECONDS * attempt
            print(f"  retry {attempt} after {sleep_for}s "
                  f"(network: {type(exc).__name__} on {urlparse(url).path})",
                  file=sys.stderr)
            time.sleep(sleep_for)
            continue
        if response.status_code == 429 or response.status_code >= 500:
            if attempt == MAX_RETRIES:
                response.raise_for_status()
            sleep_for = RETRY_BACKOFF_SECONDS * attempt
            print(f"  retry {attempt} after {sleep_for}s ({response.status_code})", file=sys.stderr)
            time.sleep(sleep_for)
            continue
        response.raise_for_status()
        return response.json()
    raise RuntimeError("unreachable")


class ListDidNotAddUp(ValueError):
    """A paged list whose pages and totals disagree. The list may only have
    changed while it was being read, so it is worth one more read."""


def _page_total(payload: dict[str, Any], key: str, path: str) -> int | None:
    """total_pages or total_items as one page states it. None when it doesn't."""
    if payload.get(key) is None:
        return None
    total = count_or_none(payload[key])
    if total is None:
        raise ValueError(f"Malformed Siteimprove page for {path}: {key} is {payload[key]!r}")
    return total


def _read_list(session: requests.Session, path: str, params: dict[str, Any]) -> list[dict[str, Any]]:
    """One read of a paged list from its first page, checked as it goes."""
    items: list[dict[str, Any]] = []
    stated: tuple[int | None, int | None] | None = None
    page = 1
    while True:
        payload = get(session, f"{API_ROOT}{path}?{urlencode({**params, 'page': page})}")
        if not isinstance(payload, dict) or not isinstance(payload.get("items"), list):
            raise ValueError(f"Malformed Siteimprove page for {path}: expected items array")
        batch = payload["items"]
        totals = (_page_total(payload, "total_pages", path), _page_total(payload, "total_items", path))
        if stated is None:
            stated = totals
        elif totals != stated:
            raise ListDidNotAddUp(
                f"Siteimprove list {path} did not add up: page 1 gave total_pages {stated[0]} and "
                f"total_items {stated[1]}, page {page} gave {totals[0]} and {totals[1]}")
        items.extend(batch)
        total_pages, total_items = stated
        if total_pages is not None:
            last = page >= total_pages
        elif total_items is not None:
            last = len(items) >= total_items
        elif len(batch) < int(params["page_size"]):
            last = True  # no totals at all: only a page that is not full can be the whole list
        else:
            raise ValueError(f"Malformed Siteimprove page for {path}: a full page without total_pages or total_items")
        if last:
            break
        if not batch:
            raise ListDidNotAddUp(
                f"Siteimprove list {path} did not add up: page {page} "
                f"{f'of {total_pages} ' if total_pages is not None else ''}came back empty")
        page += 1
    if total_items is not None and len(items) != total_items:
        raise ListDidNotAddUp(
            f"Siteimprove list {path} did not add up: {len(items)} items received, total_items is {total_items}")
    return items


def paginate(session: requests.Session, path: str, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """Every item of a paged Siteimprove list, or an error. Never part of one.

    Siteimprove sends a list a page at a time, and each page states how many
    pages and items the whole list has. A list cut short would be published
    as if it were whole: a portfolio missing sites, a site missing issues. So
    the pages are checked against what they state. A page with no items
    before the last one, totals that change from page to page, and a final
    count that differs from total_items all raise ListDidNotAddUp, after
    the list has been read LIST_READS times, since a crawl that finishes
    part-way through a read changes a list too. A page that states no totals
    is taken as the whole list only when it is not full."""
    params = dict(params or {})
    params.setdefault("page_size", PAGE_SIZE)
    for read in range(1, LIST_READS + 1):
        try:
            return _read_list(session, path, params)
        except ListDidNotAddUp as problem:
            if read == LIST_READS:
                raise
            print(f"  reading a list again: {problem}", file=sys.stderr)
    raise RuntimeError("unreachable")


def ping(session: requests.Session) -> None:
    try:
        get(session, f"{API_ROOT}/ping/account")
    except requests.HTTPError as exc:
        sys.exit(
            f"Auth check failed: {exc.response.status_code} {exc.response.reason}\n"
            f"  URL: {API_ROOT}/ping/account\n"
            f"  Verify SITEIMPROVE_EMAIL / SITEIMPROVE_API_KEY are correct."
        )


def fetch_site_target(session: requests.Session, site_id: int) -> dict[str, Any]:
    try:
        return get(session, f"{API_ROOT}/sites/{site_id}/a11y/overview/site_target/overview")
    except requests.HTTPError as exc:
        if exc.response.status_code not in UNAVAILABLE_STATUSES:
            raise
        return {"_error": f"target {exc.response.status_code}"}


def fetch_site_issues(session: requests.Session, site_id: int) -> list[dict[str, Any]] | None:
    try:
        return paginate(session, f"/sites/{site_id}/a11y/issue_kinds/confirmed/issues")
    except requests.HTTPError as exc:
        if exc.response.status_code not in UNAVAILABLE_STATUSES:
            raise
        print(f"  issues fetch failed: {exc.response.status_code}", file=sys.stderr)
        return None


def fetch_site_passed(session: requests.Session, site_id: int) -> dict[int, int] | None:
    """Passed occurrences per check (rule_id -> count), used only for "points
    you can gain". Best effort: any failure returns None, so that site's points
    are left out (never guessed) and the collection carries on.

    A row without a check or without a usable count is a failure too. Dropping
    the row would leave its check out of the result, add_points would read
    that as "never passed", and the check would be given its full weight."""
    try:
        items = paginate(session, f"/sites/{site_id}/a11y/issue_kinds/passed/issues")
    except (requests.RequestException, ValueError) as exc:
        print(f"  passed checks unavailable ({type(exc).__name__}); no points for site {site_id}", file=sys.stderr)
        return None
    passed: dict[int, int] = {}
    for item in items:
        rule_id = item.get("rule_id") if isinstance(item, dict) else None
        occurrences = count_or_none(item.get("occurrences")) if isinstance(item, dict) else None
        if rule_id is None or occurrences is None:
            print(f"  passed checks unreadable (a row without a check or a count); no points for site {site_id}",
                  file=sys.stderr)
            return None
        passed[rule_id] = passed.get(rule_id, 0) + occurrences
    return passed


def fetch_site_detail(session: requests.Session, site_id: int) -> dict[str, Any]:
    """Fetch /sites/{id} for any extra fields not present in /sites listing."""
    try:
        return get(session, f"{API_ROOT}/sites/{site_id}")
    except requests.HTTPError:
        return {}


def fetch_crawl_status(session: requests.Session, site_id: int) -> dict[str, Any]:
    """Fetch /sites/{id}/content/crawl — when the site was last / will next be
    scanned and whether a scan is running. Empty dict if unavailable."""
    try:
        return get(session, f"{API_ROOT}/sites/{site_id}/content/crawl")
    except requests.HTTPError as exc:
        if exc.response.status_code not in UNAVAILABLE_STATUSES:
            raise
        print(f"  crawl status unavailable: HTTP {exc.response.status_code}", file=sys.stderr)
        return {}


def scan_stale_days() -> int:
    """Days after which a finished scan is reported as 'stale': "scanStaleDays"
    in dashboard.config.json, unless SITEIMPROVE_SCAN_STALE_DAYS overrides it."""
    override = os.environ.get("SITEIMPROVE_SCAN_STALE_DAYS", "").strip()
    return int(override) if override else dashboard_config.current()["scanStaleDays"]


def shape_crawl_fields(crawl: dict[str, Any], pages: int | None) -> dict[str, Any]:
    """Crawl fields for a site row, plus a one-word scan_status:
      running   — a scan is in progress now
      failed    — the API reports a crawl error, or the last scan found 0 pages
      stale     — last scan finished more than scan_stale_days() ago
      ok        — scanned recently and found pages
      no status — Siteimprove has no scan timestamp for the site
    """
    last = crawl.get("last_crawl")
    running = crawl.get("is_crawl_running")
    enabled = crawl.get("is_crawl_enabled")
    # Whatever error/status field the API provides, kept verbatim for audit.
    error = (crawl.get("crawl_error") or crawl.get("error")
             or crawl.get("last_crawl_error") or crawl.get("status_message"))
    if running:
        status = "running"
    elif error or (last and pages == 0):
        status = "failed"
    elif not last:
        status = "no status"
    else:
        try:
            when = datetime.fromisoformat(str(last).replace("Z", "+00:00"))
            if when.tzinfo is None:
                when = when.replace(tzinfo=timezone.utc)
            age_days = (utc_now() - when).days
            status = "stale" if age_days > scan_stale_days() else "ok"
        except ValueError:
            status = "ok"
    return {
        "last_crawl": last,
        "next_crawl": crawl.get("next_crawl"),
        "crawl_running": running,
        "crawl_enabled": enabled,
        "crawl_error": error,
        "scan_status": status,
    }


def fetch_site_pdfs(session: requests.Session, site_id: int) -> list[dict[str, Any]] | None:
    """Fetch list of PDFs flagged by the accessibility module for this site."""
    try:
        return paginate(session, f"/sites/{site_id}/a11y/validation/pdfs")
    except requests.HTTPError as exc:
        if exc.response.status_code not in UNAVAILABLE_STATUSES:
            raise
        print(f"  PDF data unavailable: HTTP {exc.response.status_code}", file=sys.stderr)
        return None


def fetch_misspelling_counts(session: requests.Session, site_id: int) -> dict[str, int | None]:
    """Pull misspelling totals from the QA spelling module. Returns total
    confirmed misspellings, potential misspellings, and pages with
    misspellings. Each value is None if that module isn't licensed for
    the site or the call fails."""
    counts: dict[str, int | None] = {
        "misspellings": None,
        "potential_misspellings": None,
        "misspelling_pages": None,
    }
    endpoints = (
        ("misspellings",            "/quality_assurance/spelling/misspellings"),
        ("potential_misspellings",  "/quality_assurance/spelling/potential_misspellings"),
        ("misspelling_pages",       "/quality_assurance/spelling/pages"),
    )
    for key, path in endpoints:
        try:
            payload = get(session, f"{API_ROOT}/sites/{site_id}{path}?page_size=1")
            # A total that is not a whole number of 0 or more is unknown, like a missing one.
            counts[key] = count_or_none(payload.get("total_items")) if isinstance(payload, dict) else None
        except requests.HTTPError:
            pass
    return counts


def summarize_pdfs(pdfs: list[dict[str, Any]]) -> dict[str, Any]:
    """Pull useful counts out of the PDF list — defensive about field names."""
    pdf_count = len(pdfs)
    issue_keys = ("issues", "errors", "issue_count", "error_count", "occurrences")
    total_issues = 0
    pdfs_with_issues = 0
    unknown_issues = False
    for pdf in pdfs:
        n = None
        for k in issue_keys:
            v = pdf.get(k)
            if isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 0 and v == int(v):
                n = int(v)
                break
        if n is None:
            unknown_issues = True
            continue
        if n > 0:
            pdfs_with_issues += 1
            total_issues += n
    return {
        "pdf_count": pdf_count,
        "pdfs_with_issues": None if unknown_issues else pdfs_with_issues,
        "pdf_total_issues": None if unknown_issues else total_issues,
    }


def coerce_int(value: Any) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError, OverflowError):
        return None


def count_or_none(value: Any) -> int | None:
    """A count as the API should send one: a whole number, 0 or more. None for
    anything else (missing, negative, true or false, a fraction, text that is
    not a number), so that a bad value is never read as a count."""
    number = coerce_int(value)
    if number is None or number < 0 or isinstance(value, bool) or (isinstance(value, float) and value != number):
        return None
    return number


def coerce_float(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def normalize_level(value: Any) -> str | None:
    """Return 'A', 'AA', 'AAA', 'ARIA', or 'BP' (Best Practices) for a
    Siteimprove conformance value. Strict matching so 'aria' isn't
    bucketed as AA, and 'si' (Siteimprove's own Best Practices guidance)
    is preserved as its own bucket."""
    if not value:
        return None
    text = str(value).strip().upper()
    if text in LEVEL_KEYS:
        return text
    if text in ("SI", "BEST", "BEST_PRACTICE", "BEST-PRACTICE", "BEST PRACTICE", "BEST_PRACTICES", "BP"):
        return "BP"
    return None


def _raw_points(rule_id: Any, conformance: Any, failed: Any, passed: Any) -> float | None:
    """points_you_can_gain before rounding to the hundredth."""
    if rule_id in NO_POINTS_RULES or passed is None:
        return None
    level, failed, passed = normalize_level(conformance), coerce_int(failed), coerce_int(passed)
    if level is None or failed is None or failed <= 0 or passed is None or passed < 0:
        return None
    weight = POINTS_PER_WCAG_CHECK if level in ("A", "AA", "AAA") else POINTS_PER_BEST_PRACTICE_CHECK
    return weight * math.log1p(failed) / math.log1p(failed + passed)


def points_you_can_gain(rule_id: Any, conformance: Any, failed: Any, passed: Any) -> float | None:
    """Siteimprove's "points you can gain" for one check on one site (see
    POINTS_PER_WCAG_CHECK). passed is the check's passed occurrences, 0 when it
    never passed, or None when the site's passed counts are unavailable."""
    raw = _raw_points(rule_id, conformance, failed, passed)
    return None if raw is None else round(raw, 2)


def contrast_points_from_target(target: dict[str, Any] | None, other_points: float) -> float | None:
    """AA colour contrast's points on one site: what's left of its target gap
    (target score - score) after its other A, AA and ARIA checks' points, when
    that is one check's worth (0 to POINTS_PER_WCAG_CHECK, give or take
    LEFTOVER_TOLERANCE for rounding). None when the site has no target score
    or the leftover isn't one check's worth."""
    score = coerce_float((target or {}).get("accessibility_dci_score"))
    target_score = coerce_float((target or {}).get("accessibility_dci_target_score"))
    if score is None or not target_score:
        return None
    leftover = target_score - score - other_points
    if -LEFTOVER_TOLERANCE <= leftover <= POINTS_PER_WCAG_CHECK + LEFTOVER_TOLERANCE:
        return round(min(max(leftover, 0.0), POINTS_PER_WCAG_CHECK), 2)
    return None


def add_points(issues: list[dict[str, Any]] | None, passed: dict[int, int] | None,
               target: dict[str, Any] | None = None) -> None:
    """Record points_you_can_gain on each confirmed issue: its points toward the
    site target score for Level A, AA and ARIA checks (AA colour contrast from
    the target gap), None for every other check and whenever the counts are
    unknown."""
    other = 0.0
    for issue in issues or []:
        rule_id = issue.get("rule_id")
        in_target = normalize_level(issue.get("conformance")) in TARGET_LEVELS
        raw = _raw_points(rule_id, issue.get("conformance"), issue.get("occurrences"),
                          None if passed is None else passed.get(rule_id, 0)) if in_target else None
        issue["points_you_can_gain"] = None if raw is None else round(raw, 2)
        other += raw or 0.0
    contrast = [issue for issue in issues or [] if issue.get("rule_id") == CONTRAST_AA_RULE]
    if contrast and passed is not None:
        points = contrast_points_from_target(target, other)
        for issue in contrast:
            issue["points_you_can_gain"] = points


def aggregate_site_issues(issues: list[dict[str, Any]]) -> dict[str, Any]:
    """One site's failing checks, added up. Every row must carry a usable count
    of occurrences and of pages: a row without one raises ValueError, and the
    site is reported as failed, rather than counted with a made-up zero."""
    by_level = {k: {"issues": 0, "occurrences": 0, "pages": 0} for k in LEVEL_KEYS}
    total_issues = 0
    total_occurrences = 0
    max_pages_affected = 0
    other_conformance: dict[str, dict[str, int]] = defaultdict(lambda: {"issues": 0, "occurrences": 0})

    for issue in issues:
        raw_level = issue.get("conformance")
        level = normalize_level(raw_level)
        occ = count_or_none(issue.get("occurrences"))
        if occ is None:
            raise ValueError("Malformed Siteimprove issue: missing or invalid occurrence count")
        pages_affected = count_or_none(issue.get("pages"))
        if pages_affected is None:
            raise ValueError("Malformed Siteimprove issue: missing or invalid page count")
        if pages_affected > max_pages_affected:
            max_pages_affected = pages_affected

        total_issues += 1
        total_occurrences += occ

        if level:
            by_level[level]["issues"] += 1
            by_level[level]["occurrences"] += occ
            by_level[level]["pages"] = max(by_level[level]["pages"], pages_affected)
        elif raw_level:
            bucket = other_conformance[str(raw_level).lower()]
            bucket["issues"] += 1
            bucket["occurrences"] += occ

    return {
        "total_issues": total_issues,
        "total_occurrences": total_occurrences,
        "max_pages_affected": max_pages_affected,
        "by_level": by_level,
        "other_conformance": dict(other_conformance),
    }


def shape_site_row(
    site: dict[str, Any],
    target: dict[str, Any],
    rollup: dict[str, Any],
) -> dict[str, Any]:
    score = coerce_float(target.get("accessibility_dci_score"))
    target_score = coerce_float(target.get("accessibility_dci_target_score"))
    target_percentage = coerce_float(target.get("site_target_percentage"))
    site_name = site.get("site_name") or site.get("sitename") or site.get("name")
    url = site.get("url") or site.get("site")

    # Authoritative page count from /sites. 0 is a legitimate value (not
    # crawled); a value that is not a count is unknown, and the export's count
    # is used instead (see main()).
    pages = count_or_none(site.get("pages"))
    pages_with_issues = rollup.get("max_pages_affected") or 0

    # Tags are merged from the site export at the call site (see main()).
    # Nothing is guessed from the address or the name: the labels an admin
    # set in Siteimprove are the single source of truth.
    tags: list[str] = []

    return {
        "id": site.get("id"),
        "site_name": site_name,
        "url": url,
        "score": score,
        "target_score": target_score,
        "target_percentage": target_percentage,
        "pages": pages,
        "pages_with_issues": pages_with_issues,
        "visits": coerce_int(site.get("visits")),
        "policies": coerce_int(site.get("policies")),
        "issues": rollup["total_occurrences"],
        "issue_types": rollup["total_issues"],
        "by_level": rollup["by_level"],
        "other_conformance": rollup["other_conformance"],
        "tags": tags,
        "errors": [target["_error"]] if target.get("_error") else None,
    }


# Neighbours used to estimate a missing site target (see below).
TARGET_ESTIMATE_NEIGHBOURS = 50


def estimate_missing_targets(site_rows: list[dict[str, Any]]) -> int:
    """Fill in target_percentage for sites Siteimprove hasn't set a target for.

    Siteimprove reports target score AND target % as 0 for sites it hasn't
    calculated a site target for yet, even though their accessibility (DCI)
    score is real. A site's target % tracks its DCI score closely, so the
    estimate is the median target % of the TARGET_ESTIMATE_NEIGHBOURS sites
    with the closest DCI score. In the deployment this was first written
    for, back-testing on about 1,500 sites with a real target put it about
    1 point off on average (86% within 2 points). Check it against your own
    data before leaning on it.

    Estimated rows get target_estimated=True; target_score stays 0 so the
    raw API value is still visible. Returns how many rows were estimated.
    With fewer than TARGET_ESTIMATE_NEIGHBOURS sites to compare with, nothing
    is estimated; mark_pending_targets() then deals with those rows."""
    reference = sorted(
        (r for r in site_rows
         if r.get("score") is not None and (r.get("target_score") or 0) > 0
         and r.get("target_percentage") is not None),
        key=lambda r: r["score"],
    )
    if len(reference) < TARGET_ESTIMATE_NEIGHBOURS:
        return 0
    estimated = 0
    for row in site_rows:
        if (row.get("score") is None or row.get("target_score") != 0
                or row.get("target_percentage") != 0):
            continue
        nearest = sorted(reference, key=lambda r: abs(r["score"] - row["score"]))
        values = sorted(r["target_percentage"] for r in nearest[:TARGET_ESTIMATE_NEIGHBOURS])
        mid = len(values) // 2
        median = values[mid] if len(values) % 2 else (values[mid - 1] + values[mid]) / 2
        row["target_percentage"] = round(median, 2)
        row["target_estimated"] = True
        estimated += 1
    return estimated


def mark_pending_targets(site_rows: list[dict[str, Any]]) -> int:
    """Blank the target % of sites that still carry Siteimprove's "not
    calculated yet" zeros after estimate_missing_targets().

    That happens in a small portfolio, where there are too few comparable
    sites to estimate from. A 0 would read as a real score of 0%, so the
    target % becomes None (shown as "No score yet") and the row is flagged
    target_pending=True. target_score stays 0, as the API reported it.
    Returns how many rows were changed."""
    pending = 0
    for row in site_rows:
        if (row.get("score") is not None and row.get("target_score") == 0
                and row.get("target_percentage") == 0 and not row.get("target_estimated")):
            row["target_percentage"] = None
            row["target_pending"] = True
            pending += 1
    return pending


def _new_rule_bucket() -> dict[str, Any]:
    return {
        "rule_id": None,
        "title": None,
        "description": None,
        "conformance": None,
        "level": None,
        "difficulty": None,
        "sites_affected": set(),
        "total_occurrences": 0,
        "max_pages": 0,
        # site_id -> [occurrences, pages, points]; private, removed in _finalize_rule_rows.
        "_per_site": {},
    }


def _accumulate_rule(bucket: dict[str, Any], issue: dict[str, Any], site_id: Any) -> None:
    rule_id = issue.get("rule_id")
    help_block = issue.get("help") or {}
    bucket["rule_id"] = rule_id
    bucket["title"] = bucket["title"] or help_block.get("title")
    bucket["description"] = bucket["description"] or help_block.get("description")
    bucket["conformance"] = bucket["conformance"] or issue.get("conformance")
    bucket["level"] = bucket["level"] or normalize_level(issue.get("conformance"))
    bucket["difficulty"] = bucket["difficulty"] or coerce_int(issue.get("difficulty"))
    if site_id is not None:
        bucket["sites_affected"].add(site_id)
    # Rows that reach the rollup were checked by aggregate_site_issues().
    occurrences = count_or_none(issue.get("occurrences")) or 0
    bucket["total_occurrences"] += occurrences
    pages = count_or_none(issue.get("pages")) or 0
    if pages > bucket["max_pages"]:
        bucket["max_pages"] = pages
    if site_id is not None:
        entry = bucket["_per_site"].setdefault(site_id, [0, 0, None])
        entry[0] += occurrences
        entry[1] = max(entry[1], pages)
        points = issue.get("points_you_can_gain")
        if isinstance(points, (int, float)) and not isinstance(points, bool):
            entry[2] = round((entry[2] or 0) + points, 2)


def _finalize_rule_rows(
    by_rule: dict[int, dict[str, Any]], include_sites: bool = False,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for bucket in by_rule.values():
        per_site = bucket.pop("_per_site")
        bucket["sites_affected"] = len(bucket["sites_affected"])
        if include_sites:
            bucket["sites"] = [
                [site_id, occurrences, pages, points]
                for site_id, (occurrences, pages, points) in sorted(
                    per_site.items(), key=lambda item: (-item[1][0], -item[1][1], str(item[0])),
                )
            ]
            # Why this check has no points, for the dashboard to show.
            bucket["points_note"] = NO_POINTS_RULES.get(bucket["rule_id"]) or (
                None if bucket["level"] in TARGET_LEVELS else NOT_IN_TARGET_NOTE)
        rows.append(bucket)
    rows.sort(key=lambda r: -r["total_occurrences"])
    return rows


def build_rule_rollup(
    per_site_issues: list[tuple[dict[str, Any], list[dict[str, Any]]]],
    site_tags: dict[Any, list[str]] | None = None,
) -> dict[str, Any]:
    """Aggregate confirmed issues across all sites by rule_id (global), and
    additionally per admin tag when site_tags is provided.

    Returns:
      {
        "rules":   [ ...global rule rollup, sorted by total_occurrences DESC;
                     each row carries "sites": [[site_id, occurrences, pages, points], ...] ],
        "by_tag":  { "<tag label>": [ ...count-only rollup (no "sites") for sites carrying that tag ] },
      }

    site_tags maps site_id -> list of raw tag strings (e.g. ['tag:WordPress', 'tag:Research']).
    """
    site_tags = site_tags or {}
    global_by_rule: dict[int, dict[str, Any]] = defaultdict(_new_rule_bucket)
    tag_by_rule: dict[str, dict[int, dict[str, Any]]] = defaultdict(lambda: defaultdict(_new_rule_bucket))

    for site, issues in per_site_issues:
        site_id = site.get("id")
        tags = site_tags.get(site_id) or []
        for issue in issues:
            rule_id = issue.get("rule_id")
            if rule_id is None:
                continue
            _accumulate_rule(global_by_rule[rule_id], issue, site_id)
            for tag in tags:
                _accumulate_rule(tag_by_rule[tag][rule_id], issue, site_id)

    return {
        "rules":  _finalize_rule_rows(global_by_rule, include_sites=True),
        "by_tag": {tag: _finalize_rule_rows(rules) for tag, rules in tag_by_rule.items()},
    }


def check_access() -> None:
    """--check: sign in and count the sites the API user can see. Writes nothing.

    A user name or key missing from the environment is asked for at the
    terminal, so a new key can be tried without putting it in a file or in
    the shell's history. The key is not shown while it is typed."""
    values = {}
    for name, ask, prompt in (("SITEIMPROVE_EMAIL", input, "Siteimprove API username (usually an email address): "),
                              ("SITEIMPROVE_API_KEY", getpass.getpass, "Siteimprove API key (not shown as you type): ")):
        values[name] = os.environ.get(name, "").strip()
        if not values[name] and sys.stdin.isatty():
            values[name] = ask(prompt).strip()
        if not values[name]:
            sys.exit(f"Missing required env var: {name}")
    session = requests.Session()
    session.auth = (values["SITEIMPROVE_EMAIL"], values["SITEIMPROVE_API_KEY"])
    session.headers.update({"Accept": "application/json"})
    ping(session)
    try:
        count = len(paginate(session, "/sites"))
    except ValueError as problem:
        sys.exit(f"Signed in to {API_ROOT}, but the site list could not be read in full.\n  {problem}")
    print(f"Signed in to {API_ROOT} as {values['SITEIMPROVE_EMAIL']}.\n"
          f"The API lists {count:,} site{'' if count == 1 else 's'} for this user. Nothing was written.")


def main(argv: Sequence[str] = ()) -> None:
    """Collect every site and write sites.json and rules.json.

    `argv` holds command-line arguments. Callers inside Python (the sample-data
    generator, the tests) pass none and get a normal collection."""
    parser = argparse.ArgumentParser(description="Collect every site's accessibility data from the Siteimprove API.")
    parser.add_argument("--check", action="store_true",
                        help="only sign in and count the sites the API user can see; write nothing")
    if parser.parse_args(list(argv)).check:
        check_access()
        return
    collection_started = utc_now().isoformat(timespec="seconds")
    try:
        dashboard_config.current()  # stop on a bad settings file before any request
    except dashboard_config.ConfigError as error:
        sys.exit(f"Settings problem: {error}")
    email = env("SITEIMPROVE_EMAIL")
    api_key = env("SITEIMPROVE_API_KEY")
    out_dir = Path(os.environ.get("SITEIMPROVE_OUTPUT_DIR") or Path(__file__).resolve().parent.parent / "data")
    # Data from a stand-in API on this computer is sample data, and is marked so.
    sample = sample_data.is_stand_in_api(API_ROOT)
    if sample:
        print(f"Stand-in API at {API_ROOT}: this collection will be marked as sample data.", file=sys.stderr)
        if (out_dir / "sites.json").exists() and not sample_data.folder_is_sample(out_dir):
            sys.exit(f"{out_dir} holds real data, and a collection from the stand-in API would replace it.\n"
                     "  Set SITEIMPROVE_OUTPUT_DIR to another folder to try the stand-in API.")

    session = requests.Session()
    session.auth = (email, api_key)
    session.headers.update({"Accept": "application/json"})

    print(f"Auth check against {API_ROOT}...", file=sys.stderr)
    ping(session)
    print("  ok", file=sys.stderr)

    print("Fetching site list...", file=sys.stderr)
    sites = paginate(session, "/sites")
    print(f"  found {len(sites)} sites", file=sys.stderr)

    print("Loading admin tags from CSV (if present)...", file=sys.stderr)
    csv_by_id, csv_by_url, csv_by_name = load_site_tag_csv()
    inventory_rows = load_inventory_rows()
    check_inventory_matches_account(sites, inventory_rows)
    inventory_pages = {r["site_id"]: r["pages"] for r in inventory_rows
                       if r["site_id"] is not None and r.get("pages") is not None}

    junk_api_rows = sum(1 for s in sites if is_junk_url(s.get("url")))
    if junk_api_rows:
        print(f"  - {junk_api_rows} junk row(s) from API skipped (login/auth URLs)",
              file=sys.stderr)
    runnable_sites = [s for s in sites
                      if s.get("id") is not None and not is_junk_url(s.get("url"))]

    def fetch_one(site: dict[str, Any]) -> tuple[
        dict[str, Any], dict[str, Any], list[dict[str, Any]] | None, dict[str, Any],
        dict[str, Any], dict[str, Any], dict[str, int | None], dict[str, Any]
    ]:
        site_id = site["id"]
        target = fetch_site_target(session, site_id)
        issues = fetch_site_issues(session, site_id)
        # Added up here, in the site's own worker: a malformed row fails this
        # site, which the log then names (! skipping site ...).
        rollup = aggregate_site_issues(issues or [])
        # Passed counts only matter for sites with issues to put points on.
        add_points(issues, fetch_site_passed(session, site_id) if issues else {}, target)
        detail = fetch_site_detail(session, site_id)
        pdf_rows = fetch_site_pdfs(session, site_id)
        pdfs = summarize_pdfs(pdf_rows or [])
        pdfs["pdfs_available"] = pdf_rows is not None
        if pdf_rows is None:
            for key in ("pdf_count", "pdfs_with_issues", "pdf_total_issues"):
                pdfs[key] = None
        spelling = fetch_misspelling_counts(session, site_id)
        crawl = fetch_crawl_status(session, site_id)
        return site, target, issues, rollup, detail, pdfs, spelling, crawl

    site_rows: list[dict[str, Any]] = []
    per_site_issues: list[tuple[dict[str, Any], list[dict[str, Any]]]] = []
    total = len(runnable_sites)
    started = time.monotonic()

    out_dir.mkdir(parents=True, exist_ok=True)

    def write_snapshot(generated_at: str) -> None:
        snapshot = {
            "generated_at": generated_at,
            "started_at": collection_started,
            "collection_complete": True,
            "source_run": os.environ.get("GITHUB_RUN_ID", "local"),
            **({"sample": True} if sample else {}),
            "site_count": len(site_rows),
            "in_progress": False,
            # Written only once every site has been collected. Sites listed from
            # the export alone are in site_count but were never requested.
            "progress": {"completed": total, "total": total},
            "sites": site_rows,
        }
        tmp = out_dir / "sites.json.tmp"
        tmp.write_text(json.dumps(snapshot, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        tmp.replace(out_dir / "sites.json")

    print(f"Fetching per-site data with {MAX_WORKERS} workers...", file=sys.stderr)
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        futures = {executor.submit(fetch_one, s): s for s in runnable_sites}
        failed_sites = 0
        for index, future in enumerate(as_completed(futures), start=1):
            # Collect failure diagnostics before rejecting the observation;
            # never publish a silently incomplete portfolio.
            try:
                site, target, issues, rollup, detail, pdfs, spelling, crawl = future.result()
            except Exception as exc:  # noqa: BLE001 — resilience over precision
                bad = futures[future]
                failed_sites += 1
                detail = type(exc).__name__
                response = getattr(exc, "response", None)
                request = getattr(exc, "request", None)
                if response is not None:
                    detail += f" {response.status_code} on {urlparse(response.url or '').path or '?'}"
                elif request is not None:
                    # Timeouts and dropped connections carry the request, not a response.
                    detail += f" on {urlparse(request.url or '').path or '?'}"
                elif isinstance(exc, ValueError):
                    # A list or a count that could not be trusted: say which.
                    detail += f": {exc}"
                print(f"  ! skipping site {bad.get('id')} "
                      f"({bad.get('site_name') or bad.get('url')}): {detail}", file=sys.stderr)
                continue
            per_site_issues.append((site, issues or []))
            row = shape_site_row(site, target, rollup)
            row["issues_available"] = issues is not None
            if issues is None:
                row["issues"] = row["issue_types"] = None
                row["pages_with_issues"] = None
                row["by_level"] = {level: {"issues": None, "occurrences": None, "pages": None} for level in LEVEL_KEYS}
                row["errors"] = (row["errors"] or []) + ["Confirmed issues unavailable"]
            row.update(pdfs)
            row.update(spelling)
            # Pages scanned: the API's count, else the CSV export's
            # "Pages crawled in last scan".
            row["pages_source"] = "api" if row.get("pages") is not None else None
            if row.get("pages") is None:
                csv_pages = inventory_pages.get(site.get("id"))
                if csv_pages is not None:
                    row["pages"], row["pages_source"] = csv_pages, "csv"
            row.update(shape_crawl_fields(crawl, row.get("pages")))
            # Tags: EXACTLY the admin-assigned labels from Siteimprove
            # (via the site export) — never guessed. A site with no tags
            # in Siteimprove stays untagged here and is shown under the
            # "uncategorizedPlatform" name until someone tags it there and
            # the export is refreshed.
            csv_tags = lookup_csv_tags(site, csv_by_id, csv_by_url, csv_by_name)
            row["tags"] = [f"tag:{label}" for label in csv_tags]
            # Surface any extra metadata from /sites/{id} (only fields not
            # already present on the listing row), so we can audit later.
            extras = {
                k: v for k, v in (detail or {}).items()
                if k not in row and k not in ("_links",) and not k.startswith("_")
            }
            if extras:
                row["site_detail"] = extras
            site_rows.append(row)

            now = time.monotonic()
            if index % 25 == 0 or index == total:
                elapsed = now - started
                rate = index / elapsed if elapsed else 0
                eta = (total - index) / rate if rate else 0
                print(f"  {index}/{total} done ({rate:.1f}/s, ~{eta:.0f}s remaining)", file=sys.stderr)

    if failed_sites:
        raise RuntimeError(f"Collection incomplete: {failed_sites} site(s) failed; last-good snapshot preserved")
    if not site_rows:
        raise RuntimeError("Collection returned no sites; last-good snapshot preserved")

    # Add inventory-only sites (in the CSV but not returned by the API) so
    # the dashboard reflects the full portfolio, with tags kept current.
    inventory_added = append_inventory_only_sites(site_rows, inventory_rows)
    if inventory_added:
        print(f"  + {inventory_added} inventory-only site(s) appended "
              f"(in Siteimprove CSV, not returned by API)", file=sys.stderr)

    estimated = estimate_missing_targets(site_rows)
    if estimated:
        print(f"  ~ {estimated} site target(s) estimated (Siteimprove reported "
              f"no target yet)", file=sys.stderr)
    pending = mark_pending_targets(site_rows)
    if pending:
        print(f"  ~ {pending} site(s) have no Siteimprove target yet and too few "
              f"comparable sites to estimate one; shown as 'No score yet'", file=sys.stderr)

    # Build a site_id -> tags lookup so the rule rollup can also produce
    # per-tag breakdowns (e.g. top issues across WordPress-tagged sites only).
    site_tags_map: dict[Any, list[str]] = {
        row["id"]: list(row.get("tags") or [])
        for row in site_rows
        if row.get("id") is not None
    }

    # One timestamp for both files: the history archive only takes per-rule
    # counts from a rules.json stamped with the same generated_at as sites.json.
    generated_at = utc_now().isoformat(timespec="seconds")
    rule_rollup = build_rule_rollup(per_site_issues, site_tags_map)
    rules_snapshot = {
        "generated_at": generated_at,
        **({"sample": True} if sample else {}),
        "rules":  rule_rollup["rules"],
        "by_tag": rule_rollup["by_tag"],
    }
    rules_temp = out_dir / "rules.json.tmp"
    rules_temp.write_text(json.dumps(rules_snapshot, indent=2) + "\n", encoding="utf-8")
    rules_temp.replace(out_dir / "rules.json")
    write_snapshot(generated_at)
    print(
        f"Wrote {out_dir / 'sites.json'} and {out_dir / 'rules.json'} "
        f"(global rules: {len(rule_rollup['rules'])}, "
        f"per-tag rollups: {len(rule_rollup['by_tag'])} tags)",
        file=sys.stderr,
    )


if __name__ == "__main__":
    main(sys.argv[1:])
