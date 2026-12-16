# tests/

The tests for the pipeline, for the rules the pages apply, and for the password screen. They need no Siteimprove account, no secrets and no network beyond this computer. They run on every pull request and on every push to `main` (the **Tests** workflow), and they should run on your computer before that.

Back to the [README](../README.md) · [All documentation](../docs/README.md)

## Running them

```bash
pip install -r scripts/requirements.txt cryptography
```

```bash
python3 -m unittest discover -s tests -p "test_*.py"
```

```bash
node --test tests/*.test.js
```

Python 3.12 or newer, Node.js 22 or newer. No npm packages. Expect 127 Python tests in about fifteen seconds and 64 JavaScript tests in under one.

Part of the Python tests (keep `discover`, add `-k`):

```bash
python3 -m unittest discover -s tests -p "test_sample_data.py" -k StandInTests
```

One JavaScript file:

```bash
node --test tests/problems-core.test.js
```

## What each file covers

### Python

| File | Tests | Covers |
| --- | --- | --- |
| [`test_config.py`](test_config.py) | 10 | The settings file. |
| [`test_progress.py`](test_progress.py) | 47 | The fetch, "points you can gain", the saved history, publishing, encryption and what the deploy copies. |
| [`test_sample_data.py`](test_sample_data.py) | 38 | The made-up account, the stand-in API, the generator, and the data in `data/`. |
| [`test_site_tags.py`](test_site_tags.py) | 32 | The site-export import, how the fetch finds a site's tags in it, and the reminder. |

**`test_config.py`**

| Class | What it pins down |
| --- | --- |
| `ValidateTests` | The repository's own settings file is valid. Values are tidied, optional keys get their defaults, every problem is reported in one run, and impossible dates are refused. |
| `LoadTests` | A missing or damaged file is explained in words. The command prints a summary or the problems. |
| `PageReaderTests` | The page's reader (`assets/config.js`) arrives at exactly the settings the checker does, and falls back to defaults where the checker would stop. Needs Node.js. |

**`test_progress.py`**

| Class | What it pins down |
| --- | --- |
| `FetchTests` | A site that was never scanned is "unavailable", not a failure. Authentication errors, rate limits and server errors do fail the run. A list that could not be read never becomes zero. A failing check without a usable count of occurrences or of pages fails its site, and the log names the site. A total that is not a whole number of 0 or more (spelling, a site's pages) is unknown, never a number. A list is read page by page; one that is cut short, has an empty page in the middle or changes its totals is read again, and stops the collection if it still does not add up. `--check` says so too. A failed collection leaves both files as they were. Timeouts are retried, and the log names the slow address. Stand-in collections are flagged and never replace real data. An export from another account stops the run. Missing targets are estimated or left blank. |
| `PointsTests` | The calculation matches every row of the Siteimprove exports in `fixtures/siteimprove-points.csv`. Colour contrast comes from the target gap. Checks outside the site target get none. A problem with the passed counts never stops a collection. A passed row without a check or a usable count leaves the site without points; it is never read as "passed zero times". |
| `HistoryTests` | An observation keeps the right fields and the right local date, also across a daylight-saving change. Missing, failed and estimated sites are not eligible. Zero is not missing. Incomplete snapshots, duplicate sites and times without a zone are refused. Hidden sites and sign-in pages are left out. Archiving twice changes nothing. Per-check counts are archived only when they add up. |
| `PublicationTests` | Encrypted files share one salt and can be decrypted. Encryption needs a password and complete data. Publishing keeps the history, survives a push from someone else, and after a failed collection records only the attempt. An incomplete collection is never published. The deploy copies every page at the top of the repository, and every page loads its scripts and styles from `assets/` only. |

**`test_sample_data.py`**

| Class | What it pins down |
| --- | --- |
| `PortfolioTests` | The same options give the same account. Nothing in it is real. Every awkward case is present. Scores follow the points arithmetic. The account changes over its weeks, and its export lags behind it. |
| `StandInTests` | The stand-in answers each request as Siteimprove does: pages of lists, 400 for a site never scanned, 404 for a site outside the API, 401 for a wrong key. `--flaky` refuses once. It listens on this computer only. The real fetch, and `--check`, work against it over HTTP. |
| `GeneratorTests` | The generator writes every file the dashboard reads, with every awkward case in the form the page expects. The same options give the same bytes. A folder with real data is left alone. A build that stops on the way leaves the earlier sample data as it was. The fetch is put back as it was afterwards. |
| `SeparationTests` | Only an address on this computer is a stand-in. Only the flag marks sample data. Real data replaces sample data, never the reverse. |
| `ShippedDataTests` | The `data/` folder of this repository, whatever it holds: the index lists exactly the observations present, and sample and real data are not mixed. While it is the sample data, it also shows every case the dashboard handles. |

**`test_site_tags.py`**

| Class | What it pins down |
| --- | --- |
| `PrepareTests` | User names are withheld and nothing else changes, byte for byte, even in awkward cells. Unknown columns are blanked. UTF-8 and comma-separated exports work. A wrong or damaged export is refused. The fetch reads the result: every row, the untagged ones too. An untagged site does not borrow the tags of a site with the same name, and an address or name that rows with different tags share is not used. |
| `SummaryTests` | Added, removed, retagged and renamed sites are classified, and the pull request text says so. A filtered or untagged export is refused. |
| `TagReportTests` | `--tags` gives each tag one role, the same role the page gives it (needs Node.js), and counts what the settings leave out. |
| `CommandTests` | The default run and `--tags` change nothing. `--write` replaces only the local files. `--pr` makes one commit that changes only the CSV and the record of the check, from the newest `main`, not from local edits; it is refused while another is open. An export that changes nothing opens a pull request that changes only the record, and nothing at all once that record is on `main`. The first real export replaces the sample export. Only a file that really names people is reported as one. |
| `ReminderTests` | Sample data needs no reminder. A stale file opens one assigned issue, not two. A refreshed file closes it, and so does an import that found nothing to change. `--dry-run` touches nothing. |

### JavaScript

| File | Tests | Covers |
| --- | --- | --- |
| [`config.test.js`](config.test.js) | 8 | `assets/config.js`: defaults, tidying, dates, the Siteimprove app address, loading the file. |
| [`progress-core.test.js`](progress-core.test.js) | 23 | `assets/progress-core.js`: which sites count, platforms and areas, the ready line, comparing two observations, each date counted on its own, changes by check, picking the observation a month back, sums that are unknown instead of zero, CSV cells that cannot run as formulas, and only http and https addresses as links. |
| [`progress-client.test.js`](progress-client.test.js) | 12 | `assets/progress-client.js`: the password screen and reading data, on a made-up page with real encryption. The password form has no field names and is never submitted by the browser. A password is checked against the data as it is published now, and the one kept for the session is the one that opened it. Each file is opened with a key made from its own salt, one key for each deploy. A changed password is said in words. The plain copy is read on this computer only. |
| [`problems-core.test.js`](problems-core.test.js) | 12 | `assets/problems-core.js`: totals for the sites in view, shares, audiences, the training brief, the Issue type filter, points and the "Most impact" order. |
| [`siteimprove-links.test.js`](siteimprove-links.test.js) | 6 | `assets/siteimprove-links.js`: the two link formats, the conformance filter, and no links without an address or an ID. |
| [`rule-guidance.test.js`](rule-guidance.test.js) | 3 | `assets/rule-guidance.js`: every entry is complete, and every check in `data/rules.json` has one. |

## The other files

| File | What it is |
| --- | --- |
| [`support.py`](support.py) | Fixed settings (`SETTINGS`) and `SettingsCase`, the base class that makes a test use them. It also puts `scripts/` on the import path, which is why the tests are run through `discover`. |
| [`fixtures/siteimprove-points.csv`](fixtures/siteimprove-points.csv) | The evidence for the points calculation: 75 rows from three sites, with the site names removed. Real measurements, not sample data. [docs/points.md](../docs/points.md#the-evidence) |

## What to know before you rely on a green run

- **The tests do not use your settings.** `SettingsCase` swaps in fixed settings, so the same tests pass in every unit's repository. The exception is one test that checks your `dashboard.config.json` is valid.
- **Three tests are skipped without Node.js.** Skipped is not failed, but install Node.js so that the comparisons between the Python and JavaScript readers run.
- **`rule-guidance.test.js` reads your data.** It fails when `data/rules.json` has a check without a guidance entry. That can happen after a refresh, with no change to the code: [docs/guidance.md](../docs/guidance.md#the-coverage-test).
- **Some tests are about the template's sample data** and skip themselves in a repository that is in use. "Sample data shows every case the dashboard handles" and "the settings file recognises the sample tags" are skipped once `data/` holds real data, and the second already when `unit` is no longer "Example Unit". All of `ShippedDataTests` is skipped while there is no `data/sites.json`.
- **Nothing is tested against Siteimprove itself.** The stand-in API answers as the real one was seen to answer. When Siteimprove changes an answer, no test notices: the nightly refresh does. The diagnostic workflow shows what the real API returns.
- **The pages' drawing code is not tested**, only the rules behind it and the password screen. After a change to `assets/dashboard.js`, `assets/progress-page.js` or the styles, open the page and use it, with the keyboard too: [docs/development.md](../docs/development.md#working-on-the-page).

## Adding a test

- A rule about data goes next to the rule: Python in the matching `test_*.py`, page rules in the matching `*.test.js`.
- Build the smallest example that shows the rule, by hand, in the test. Do not compare against a large saved output.
- Python tests that read settings extend `SettingsCase`. If the class has its own `setUp`, call `super().setUp()` first.
- Use made-up sites: names of your own invention, addresses on `example.edu`. Never a real one.
- A test that needs the fetch to "talk" to an API uses the stand-in (`stand_in_api.running(...)`) or patches `fetch.get`. No test may reach the internet.
