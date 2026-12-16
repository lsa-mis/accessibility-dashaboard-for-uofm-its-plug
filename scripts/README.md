# scripts/

The pipeline that fills the dashboard, and the tools around it. All Python, all run from the repository's folder as `python3 scripts/<name>.py`. Each file starts with a comment that says what it is for and how to run it, and each command answers `--help`.

Back to the [README](../README.md) · [All documentation](../docs/README.md)

## What is here

**The pipeline**, run by the workflows in this order:

| Script | What it does | Run by |
| --- | --- | --- |
| [`dashboard_config.py`](dashboard_config.py) | Reads and checks `dashboard.config.json`. Every other script gets its settings from here. | Refresh, deploy, tests; and you, after every edit of the settings |
| [`fetch_siteimprove.py`](fetch_siteimprove.py) | Asks the Siteimprove API about every site and writes `sites.json` and `rules.json`. | Refresh |
| [`progress_history.py`](progress_history.py) | Saves that snapshot as one dated observation in `history/` and rebuilds the index. | Refresh |
| [`publish_progress.py`](publish_progress.py) | Commits the collection, or the fact that it failed, to `main`. | Refresh only. Do not run it by hand. |
| [`encrypt_data.py`](encrypt_data.py) | Writes password-protected copies of the data files for GitHub Pages. | Deploy |

**Tools you run yourself:**

| Script | What it does |
| --- | --- |
| [`update_site_tags.py`](update_site_tags.py) | Imports a Siteimprove site export into `data/site-tags.csv`, without the user names. |
| [`siteimprove_diagnostic.py`](siteimprove_diagnostic.py) | Prints the raw API answers for a few sites. Also a workflow. |
| [`check_site_tags_age.py`](check_site_tags_age.py) | Opens or closes the "refresh the site export" reminder issue. Normally a workflow. |

**The sample data machinery:**

| Script | What it does |
| --- | --- |
| [`sample_portfolio.py`](sample_portfolio.py) | The made-up Siteimprove account: its sites, tags, scores and how they change over weeks. No input, no output; a model the next two use. |
| [`stand_in_api.py`](stand_in_api.py) | Serves that account on your own computer, answering as the Siteimprove API does. |
| [`make_sample_data.py`](make_sample_data.py) | Rebuilds the sample data in `data/` by running the real pipeline against the stand-in. |

**Shared modules**, imported by the others and not run on their own:

| Module | What it holds |
| --- | --- |
| [`site_urls.py`](site_urls.py) | Recognising sign-in pages that Siteimprove lists as sites. |
| [`sample_data.py`](sample_data.py) | Telling sample data from real data, and the rules that keep them apart. |

`requirements.txt` lists the one package the pipeline needs, `requests`. `encrypt_data.py` also needs `cryptography`, which the deploy installs for itself.

## dashboard_config.py

```bash
python3 scripts/dashboard_config.py
```

Checks `dashboard.config.json` and prints a summary, or every problem it found. Exit status 0 when the file is valid, 1 when it is not. Give a path to check another file.

As a module: `current()` returns the settings with defaults applied, `validate()` checks a dictionary, `use()` replaces the settings for the length of one run, which is how the tests stay independent of your settings file. [docs/configuration.md](../docs/configuration.md) describes every key.

## fetch_siteimprove.py

```bash
python3 scripts/fetch_siteimprove.py --check
```

Signs in, counts the sites the API user can see, and writes nothing. It asks for the API username and the key if they are not in the environment. Use it to try a new key. It reads the list of sites exactly as a collection does, so it also says when that list cannot be read in full.

```bash
python3 scripts/fetch_siteimprove.py
```

Collects everything and writes `sites.json` and `rules.json`. Nothing is written unless every site was collected.

Three things it never does, each of which would put a wrong number on the dashboard:

- **It never publishes part of a list.** Siteimprove sends lists in pages and states their totals. A list whose pages do not add up to its total is read once more, and refused if it still does not (`paginate()`).
- **It never reads a count it cannot use as zero.** A missing, negative or fractional count fails the site, or for passed checks leaves the site without points (`count_or_none()`).
- **It never gives a site another site's tags.** A site takes the tags of its own row in the export, found by ID, then address, then name. A row without tags ends the search, and an address or a name that rows with different tags share is not used (`load_site_tag_csv()`, `lookup_csv_tags()`).

| Environment variable | Default | Meaning |
| --- | --- | --- |
| `SITEIMPROVE_EMAIL` | required | The API username that belongs to the key. Usually an email address. |
| `SITEIMPROVE_API_KEY` | required | The API key. |
| `SITEIMPROVE_API_ROOT` | `https://api.siteimprove.com/v2` | Where the API is. An address on this computer is taken to be the stand-in, and the data is flagged as sample data. |
| `SITEIMPROVE_OUTPUT_DIR` | `data/` | Where the two files go. **Set this whenever you run the fetch by hand.** |
| `SITEIMPROVE_SITE_TAGS_CSV` | `data/site-tags.csv` | The site export to merge. |
| `SITEIMPROVE_MAX_WORKERS` | `8` | Sites asked about at once. |
| `SITEIMPROVE_TIMEOUT` | `300` | Seconds to wait for one answer. |
| `SITEIMPROVE_SCAN_STALE_DAYS` | the `scanStaleDays` setting | Overrides that setting for one run. |

It only ever sends `GET` requests. [docs/architecture.md](../docs/architecture.md#the-nightly-refresh-step-by-step) walks through what it asks for and what each answer becomes; [docs/points.md](../docs/points.md) explains the "points you can gain" arithmetic in it.

## progress_history.py

```bash
python3 scripts/progress_history.py --data-dir .try/data
```

Reads `sites.json` and `rules.json` from the folder and writes `history/<time>-<digest>.json.gz` and `history/index.json` inside it. Without `--data-dir` it works on `data/`.

It refuses a snapshot that is not marked complete, and it refuses to add sample data to a history that holds real observations. [docs/data-format.md](../docs/data-format.md#history-observations) describes an observation.

## publish_progress.py

```bash
python scripts/publish_progress.py --collection DIR --success
```

Run by the refresh workflow only. It commits and pushes to `main`: the new snapshot and observation after a successful collection, or only `refresh-status.json` without `--success`. It works in a temporary checkout of the newest `main`, and starts again on top of the new `main`, up to five times, when someone else pushed in between. `BRANCH` at the top of the file is the branch it publishes to.

## encrypt_data.py

```bash
DASHBOARD_PASSWORD='a test password' python3 scripts/encrypt_data.py .try/pages/data
```

Reads the data files from `data/` and writes an encrypted copy of each into the folder you name. Always name one: without it the copies land in `data/`. Every run makes a new salt, shared by all the files of that run. [docs/development.md](../docs/development.md#trying-the-password-screen) shows how to look at the result, and [docs/architecture.md](../docs/architecture.md#how-the-encryption-works) describes the format.

## update_site_tags.py

```bash
python3 scripts/update_site_tags.py ~/Downloads/sites.csv
```

Checks the export and says what would change. Writes nothing.

| Option | What it does |
| --- | --- |
| `--tags` | Lists every tag in the export and what the settings file makes of it: platform, area, hidden. Writes nothing. |
| `--pr` | Opens a pull request that updates `data/site-tags.csv` and `data/site-tags-checked.json`, from the newest `main`. Needs the GitHub CLI. Your working files are not touched. |
| `--write` | Replaces the local `data/site-tags.csv` and `data/site-tags-checked.json`. You commit them yourself. |
| `--force` | Accepts an export that drops many sites or leaves many untagged. |

`data/site-tags-checked.json` records the date of the export, and the reminder (`check_site_tags_age.py`) counts from it. An export that matches the committed CSV exactly therefore still leads somewhere: `--pr` opens a pull request that changes only that record.

The raw export names every Siteimprove user with access to each site. The script replaces those names with a fixed placeholder before anything is written, and blanks columns it does not know. [docs/site-tags.md](../docs/site-tags.md) has the routine and every message the script can stop with.

## siteimprove_diagnostic.py

```bash
SITEIMPROVE_EMAIL='you@example.edu' SITEIMPROVE_API_KEY='…' python3 scripts/siteimprove_diagnostic.py 1234567890,1234567891
```

Prints what the API returns for those sites: site details, site target, scan status, and the failed, passed and potential counts of every check. Without IDs it picks a few sites from `data/sites.json`: some without a target, some with 0 pages, some without a score, and two healthy ones. It writes nothing.

The output contains your sites' names and numbers. As a workflow ("Siteimprove API diagnostic") it prints them to a log that everyone with access to the repository's Actions can read.

## check_site_tags_age.py

```bash
python3 scripts/check_site_tags_age.py --dry-run
```

Says how long ago the site export was last imported, going by the newest commit on the default branch to `data/site-tags.csv` or `data/site-tags-checked.json`, and what it would do about the reminder issue. Without `--dry-run` it opens the issue when the last import is older than the limit, and closes it after the next one. It needs the GitHub CLI, signed in. It does nothing while `data/` holds sample data.

## stand_in_api.py

```bash
python3 scripts/stand_in_api.py
```

Describes the made-up account, prints the command that points the fetch at it, and serves requests on `127.0.0.1:8765` until you press Ctrl+C. Options: `--port`, `--date`, `--seed`, `--sites`, `--weeks`, `--flaky`, `--verbose`. It accepts one key, `sample-key`, and listens on this computer only.

## make_sample_data.py

```bash
python3 scripts/make_sample_data.py --end-date 2026-12-15
```

Rebuilds `data/` as shipped: 119 sites, 57 checks, seventeen weekly observations. Options: `--out`, `--end-date`, `--weeks`, `--sites`, `--seed`, `--verbose`. The same options give the same files, byte for byte. It refuses to write where real data is. It builds in a temporary folder and replaces the old sample data only when the new one is complete, so a build that stops changes nothing.

[docs/sample-data.md](../docs/sample-data.md) covers the account, the stand-in and the generator.

## How they fit together

The scripts import each other by plain name, which is why they are run from the repository's folder.

| Script | Imports |
| --- | --- |
| `site_urls` | `dashboard_config` |
| `fetch_siteimprove` | `dashboard_config`, `sample_data`, `site_urls` |
| `progress_history` | `dashboard_config`, `sample_data`, `site_urls` |
| `publish_progress` | `progress_history`, `sample_data` |
| `update_site_tags` | `dashboard_config`, `sample_data` |
| `check_site_tags_age` | `sample_data` |
| `siteimprove_diagnostic` | `fetch_siteimprove` |
| `stand_in_api` | `sample_portfolio` |
| `make_sample_data` | `dashboard_config`, `fetch_siteimprove`, `progress_history`, `sample_data`, `sample_portfolio`, `stand_in_api` |
| `dashboard_config`, `encrypt_data`, `sample_data`, `sample_portfolio` | None of the others |

Two things are worth knowing about this shape:

- **The generator runs the real fetch.** `make_sample_data.py` makes no numbers of its own. It starts the stand-in, points `fetch_siteimprove.main()` at it and archives with `progress_history`, so the sample files are always in the current format.
- **Settings are read in one place.** Nothing but `dashboard_config.py` opens the settings file.

## Changing a script

[docs/development.md](../docs/development.md) has the conventions and how to test. The short version: a missing number is `None` and never `0`; files are written whole or not at all; and a change to what the fetch asks Siteimprove for needs the same change in `stand_in_api.py`.
