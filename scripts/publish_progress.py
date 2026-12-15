"""Publish a collection, or the fact that one failed, as one commit on main.

Run by the refresh workflow after the collection step:

    python scripts/publish_progress.py --collection DIR --success   # the collection worked
    python scripts/publish_progress.py --collection DIR             # the collection failed

It works in a temporary Git worktree cut from the newest origin/main, so the
workflow's own checkout is never touched. A successful run copies the new
sites.json and rules.json, merges the new observation into data/history/,
rebuilds the index and commits. A failed run records only the attempt, in
refresh-status.json: the last good data stays exactly as it was. When another
commit reaches main first, the push is rejected and the whole step is
replayed on top of the new main, up to five times.

The first real collection also removes the template's sample observations
(see scripts/sample_data.py).
"""

import argparse
import json
import os
import shutil
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import sample_data
from progress_history import ROOT, atomic_json, rebuild_index

# The branch the dashboard is published from. The workflows are guarded to
# the same name; docs/setup.md lists every place to change if yours differs.
BRANCH = "main"


def git(*args, cwd=None, check=True):
    return subprocess.run(["git", *args], cwd=cwd or ROOT, check=check, text=True, capture_output=True)


def publish(collection, success):
    status = {
        "attempted_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "success": success,
    }
    run = [os.environ.get(name) for name in ("GITHUB_SERVER_URL", "GITHUB_REPOSITORY", "GITHUB_RUN_ID")]
    if all(run):  # link to the workflow run, when there is one
        status["run_url"] = f"{run[0]}/{run[1]}/actions/runs/{run[2]}"
    sample = False
    if success:
        snapshot = json.loads((collection / "sites.json").read_text())
        if not snapshot.get("collection_complete") or not list((collection / "history").glob("*.json.gz")):
            raise ValueError("Cannot publish incomplete collection/history")
        sample = sample_data.is_sample(snapshot)
        if sample:
            status["sample"] = True
    for attempt in range(5):
        git("fetch", "--quiet", "origin", BRANCH)
        with tempfile.TemporaryDirectory(prefix="progress-publication-") as temporary:
            checkout = Path(temporary) / "checkout"
            git("worktree", "add", "--quiet", "--detach", str(checkout), "FETCH_HEAD")
            try:
                data = checkout / "data"
                atomic_json(data / "refresh-status.json", status)
                if success:
                    for name in ("sites.json", "rules.json"):
                        shutil.copyfile(collection / name, data / name)
                    history = data / "history"
                    history.mkdir(exist_ok=True)
                    # Real data replaces the sample data; sample data never joins real data.
                    if sample and sample_data.has_real_observations(history):
                        raise ValueError("Refusing to publish sample data over real observations")
                    if not sample:
                        removed = sample_data.remove_sample_observations(history)
                        if removed:
                            print(f"Removed {removed} sample observation(s): real data replaces the sample data.")
                    for path in (collection / "history").glob("*.json.gz"):
                        destination = history / path.name
                        if destination.exists() and destination.read_bytes() != path.read_bytes():
                            raise ValueError(f"History identity conflict: {path.name}")
                        shutil.copyfile(path, destination)
                    rebuild_index(history)
                git("add", "data", cwd=checkout)
                if git("diff", "--cached", "--quiet", cwd=checkout, check=False).returncode == 0:
                    return
                git("-c", "user.name=github-actions[bot]", "-c",
                    "user.email=41898282+github-actions[bot]@users.noreply.github.com",
                    "commit", "--quiet", "-m", "Refresh Siteimprove progress snapshot" if success else "Record failed Siteimprove refresh",
                    cwd=checkout)
                pushed = git("push", "origin", f"HEAD:{BRANCH}", cwd=checkout, check=False)
                if pushed.returncode == 0:
                    return
                print(f"Publication attempt {attempt + 1} rejected; replaying onto latest {BRANCH}.\n{pushed.stderr}")
            finally:
                git("worktree", "remove", "--force", str(checkout))
    raise RuntimeError("Publication failed after five attempts; no successful refresh may be claimed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Publish a collection, or a failed attempt, as one commit.")
    parser.add_argument("--collection", type=Path, required=True,
                        help="folder the collection step wrote: sites.json, rules.json and history/")
    parser.add_argument("--success", action="store_true",
                        help="the collection completed; without this only the failed attempt is recorded")
    arguments = parser.parse_args()
    publish(arguments.collection, arguments.success)
