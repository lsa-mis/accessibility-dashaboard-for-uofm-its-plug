"""Telling sample data from real data, and keeping the two apart.

The template ships with made-up data so the dashboard opens right away, and
it comes with a stand-in for the Siteimprove API (scripts/stand_in_api.py) so
the whole pipeline can be run without credentials. Anything collected from a
stand-in API on this computer is flagged `"sample": true` in sites.json,
rules.json, refresh-status.json and every history observation built from it.

Two rules follow from that flag:

  * Real data replaces sample data. The first real observation that is
    archived or published removes the sample observations around it.
  * Sample data never joins real data. Archiving a sample snapshot into a
    history that already holds real observations is refused.

docs/sample-data.md describes the sample data and how to replace it.
"""

from __future__ import annotations

import gzip
import json
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

# An API root on this computer can only be the stand-in, never Siteimprove.
LOOPBACK_HOSTS = {"localhost", "127.0.0.1", "::1"}


def is_stand_in_api(api_root: str) -> bool:
    return (urlparse(api_root).hostname or "").lower() in LOOPBACK_HOSTS


def is_sample(payload: Any) -> bool:
    """True for a snapshot, status or observation flagged as sample data."""
    return isinstance(payload, dict) and payload.get("sample") is True


def folder_is_sample(data_dir: Path) -> bool:
    """True when the latest snapshot in a data folder is sample data."""
    try:
        return is_sample(json.loads((data_dir / "sites.json").read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return False


def _observations(history_dir: Path) -> list[tuple[Path, bool]]:
    found = []
    for path in sorted(history_dir.glob("*.json.gz")):
        found.append((path, is_sample(json.loads(gzip.decompress(path.read_bytes())))))
    return found


def has_real_observations(history_dir: Path) -> bool:
    return any(not sample for _, sample in _observations(history_dir))


def remove_sample_observations(history_dir: Path) -> int:
    """Delete every sample observation in a history folder; return how many."""
    removed = 0
    for path, sample in _observations(history_dir):
        if sample:
            path.unlink()
            removed += 1
    return removed
