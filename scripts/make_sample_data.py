#!/usr/bin/env python3
"""Rebuild the sample data in data/ by running the real pipeline on a made-up account.

    python3 scripts/make_sample_data.py                        # the story ends today
    python3 scripts/make_sample_data.py --end-date 2027-01-12  # ...or on a day you choose
    python3 scripts/make_sample_data.py --out .try/data        # write somewhere else
    python3 scripts/make_sample_data.py --sites 60 --weeks 12 --seed 7

Nothing here writes data by hand. For each week of the story the script:

  1. sets the stand-in API (scripts/stand_in_api.py) and the fetch's clock to
     the same moment, so the collection looks as if it ran that night;
  2. writes the site export as it stood then, and points the fetch at it;
  3. runs scripts/fetch_siteimprove.py exactly as the nightly workflow does;
  4. archives the result with scripts/progress_history.py.

The last week's collection becomes sites.json and rules.json, next to the
matching site-tags.csv and a refresh-status.json. Every file is flagged as
sample data, because it came from an API on this computer.

The same arguments always produce the same files, byte for byte. A folder
that holds real data is never touched: the script stops instead. Everything
is built in a temporary folder and replaces the old sample data only once it
is complete, so a build that stops on the way changes nothing.
docs/sample-data.md describes the made-up account and what to do with it.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

import dashboard_config
import fetch_siteimprove as fetch
import progress_history
import sample_data
import stand_in_api
from sample_portfolio import DEFAULT_SEED, DEFAULT_SITES, DEFAULT_WEEKS, Dice, Portfolio

ROOT = Path(__file__).resolve().parent.parent
# Environment the fetch reads. Set for one collection, then put back.
FETCH_ENVIRONMENT = ("SITEIMPROVE_EMAIL", "SITEIMPROVE_API_KEY", "SITEIMPROVE_OUTPUT_DIR",
                     "SITEIMPROVE_SITE_TAGS_CSV", "SITEIMPROVE_SCAN_STALE_DAYS", "GITHUB_RUN_ID")


class SampleDataError(Exception):
    """The sample data could not be built, or building it would damage real data."""


def collection_times(day: date, seed: int) -> tuple[datetime, datetime]:
    """When that night's collection started and finished: a little after 07:00 UTC,
    which is 2 or 3 a.m. in Detroit, and a few minutes long."""
    dice = Dice(seed, "collected", day)
    started = datetime.combine(day, time(7, dice.whole(2, 14), dice.whole(0, 59)), timezone.utc)
    return started, started + timedelta(minutes=dice.whole(3, 8), seconds=dice.whole(0, 59))


def check_destination(out: Path) -> None:
    """Stop before anything is written if `out` holds real data."""
    if (out / "sites.json").exists() and not sample_data.folder_is_sample(out):
        raise SampleDataError(f"{out} holds real data. Sample data would replace it; "
                              "use --out to write the sample data somewhere else.")
    history = out / "history"
    if history.is_dir() and sample_data.has_real_observations(history):
        raise SampleDataError(f"{history} holds real observations. Use --out to write the sample data somewhere else.")


@contextlib.contextmanager
def fetch_pointed_at(root: str, started: datetime, finished: datetime, output: Path, export: Path):
    """Run the fetch against `root` as if it were `started`, writing to `output`.

    The fetch is used as it is; only its surroundings change: where the API
    is, what time it is, and one worker so the sites are written in a
    repeatable order. Everything is put back afterwards.
    """
    saved_environment = {name: os.environ.get(name) for name in FETCH_ENVIRONMENT}
    saved_settings = fetch.API_ROOT, fetch.MAX_WORKERS, fetch.utc_now
    ticks = iter([started])
    os.environ.update({"SITEIMPROVE_EMAIL": "sample@example.edu", "SITEIMPROVE_API_KEY": stand_in_api.SAMPLE_KEY,
                       "SITEIMPROVE_OUTPUT_DIR": str(output), "SITEIMPROVE_SITE_TAGS_CSV": str(export)})
    for name in ("SITEIMPROVE_SCAN_STALE_DAYS", "GITHUB_RUN_ID"):
        os.environ.pop(name, None)
    fetch.API_ROOT, fetch.MAX_WORKERS = root, 1
    fetch.utc_now = lambda: next(ticks, finished)   # the first reading is the start time
    try:
        yield
    finally:
        fetch.API_ROOT, fetch.MAX_WORKERS, fetch.utc_now = saved_settings
        for name, value in saved_environment.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value


def collect(stand_in: stand_in_api.StandIn, day: date, seed: int, work: Path, verbose: bool) -> tuple[dict, dict]:
    """One night's collection of the made-up account. Returns (sites.json, rules.json)."""
    started, finished = collection_times(day, seed)
    stand_in.pin(started)
    export = work / "site-tags.csv"
    export.write_bytes(stand_in.portfolio.export_bytes(started))
    log = io.StringIO()
    try:
        with fetch_pointed_at(stand_in.root, started, finished, work, export), \
                contextlib.redirect_stderr(sys.stderr if verbose else log):
            fetch.main()
    except (SystemExit, Exception) as failure:  # noqa: BLE001 (report whatever stopped the fetch)
        detail = failure if str(failure) else type(failure).__name__
        raise SampleDataError(f"The fetch stopped while collecting {day}: {detail}\n{log.getvalue()}") from failure
    return (json.loads((work / "sites.json").read_text(encoding="utf-8")),
            json.loads((work / "rules.json").read_text(encoding="utf-8")))


def put(source: Path, target: Path) -> None:
    """Copy a file into place in one step: a reader finds the old file or the new one, never part of one."""
    temporary = target.with_name(target.name + ".tmp")
    shutil.copyfile(source, temporary)
    temporary.replace(target)


def replace_sample_data(staged: Path, out: Path) -> None:
    """Put a complete, staged data folder in place of the sample data in `out`.

    The order keeps `out` readable at every step: the new observations first,
    then the index that lists them, then the newest collection's files. The
    earlier observations go last, once no index lists them. check_destination()
    has made sure that everything being replaced is sample data.
    """
    history = out / "history"
    history.mkdir(parents=True, exist_ok=True)
    earlier = {path.name for path in history.glob("*.json.gz")}
    built = sorted((staged / "history").glob("*.json.gz"))
    for path in built:
        shutil.copyfile(path, history / path.name)
    put(staged / "history" / "index.json", history / "index.json")
    for name in ("sites.json", "rules.json", "site-tags.csv", "refresh-status.json"):
        put(staged / name, out / name)
    for name in sorted(earlier - {path.name for path in built}):
        (history / name).unlink()


def build(out: Path, end: date, weeks: int = DEFAULT_WEEKS, sites: int = DEFAULT_SITES,
          seed: int = DEFAULT_SEED, verbose: bool = False) -> dict:
    """Write the sample data into `out` and return a few facts about it.

    Everything is built in a temporary folder first, and `out` is changed only
    once every week has been collected and archived. A build that stops on the
    way leaves the sample data that was there before as it was.
    """
    try:
        dashboard_config.current()
        portfolio = Portfolio(seed, sites, end, weeks)
    except (dashboard_config.ConfigError, ValueError) as error:
        raise SampleDataError(str(error)) from None
    check_destination(out)
    days = [end - timedelta(weeks=back) for back in range(weeks, -1, -1)]
    with tempfile.TemporaryDirectory(prefix="sample-data-") as temporary, stand_in_api.running(portfolio) as stand_in:
        work = Path(temporary)
        staged = work / "data"   # the new data folder, complete before it replaces anything
        for day in days:
            snapshot, rules = collect(stand_in, day, seed, work, verbose)
            progress_history.append_snapshot(snapshot, staged / "history", "sample", rules=rules)
            if not verbose:
                print(f"  {day}  {snapshot['site_count']} sites collected and archived")
        for name in ("sites.json", "rules.json", "site-tags.csv"):
            shutil.copyfile(work / name, staged / name)
        finished = collection_times(end, seed)[1]
        progress_history.atomic_json(staged / "refresh-status.json", {
            "attempted_at": (finished + timedelta(seconds=41)).isoformat(timespec="seconds"),
            "success": True, "sample": True,
        })
        replace_sample_data(staged, out)
    return {"sites": snapshot["site_count"], "first": days[0], "last": days[-1], "observations": len(days),
            "rules": len(rules["rules"])}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Rebuild the sample data by running the real pipeline on a made-up Siteimprove account.")
    parser.add_argument("--out", type=Path, default=ROOT / "data", help="folder to write (default: data/)")
    parser.add_argument("--end-date", type=date.fromisoformat, metavar="YYYY-MM-DD",
                        help="the day of the newest snapshot (default: today)")
    parser.add_argument("--weeks", type=int, default=DEFAULT_WEEKS,
                        help=f"weeks of history before it, one snapshot a week (default {DEFAULT_WEEKS})")
    parser.add_argument("--sites", type=int, default=DEFAULT_SITES,
                        help=f"sites in the made-up account (default {DEFAULT_SITES})")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED,
                        help=f"which made-up account; another number gives other sites (default {DEFAULT_SEED})")
    parser.add_argument("--verbose", action="store_true", help="show the fetch's own progress messages")
    arguments = parser.parse_args(argv)
    end = arguments.end_date or datetime.now(timezone.utc).date()
    print(f"Building sample data in {arguments.out} ...")
    try:
        facts = build(arguments.out, end, arguments.weeks, arguments.sites, arguments.seed, arguments.verbose)
    except SampleDataError as error:
        print(f"Stopped: {error}", file=sys.stderr)
        return 1
    print(f"\nDone: {facts['sites']} sites, {facts['rules']} accessibility checks, "
          f"{facts['observations']} weekly observations from {facts['first']} to {facts['last']}.\n"
          "Every file is flagged as sample data. Open the dashboard to see it: docs/development.md.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
