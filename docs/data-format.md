# The data files

Back to the [README](../README.md) · [All documentation](README.md)

Everything the dashboard shows comes from a handful of files in [`data/`](../data/README.md). This page describes each file field by field. Read it when you want to use the data somewhere else, when a number on the dashboard needs explaining, or before you change what the pipeline collects.

- [The files](#the-files)
- [Conventions](#conventions)
- [sites.json](#sitesjson)
- [rules.json](#rulesjson)
- [refresh-status.json](#refresh-statusjson)
- [History observations](#history-observations)
- [history/index.json](#historyindexjson)
- [site-tags.csv](#site-tagscsv)
- [site-tags-checked.json](#site-tags-checkedjson)
- [The published copies](#the-published-copies)
- [Changing the format](#changing-the-format)

## The files

| File | What it holds | Written by | Read by |
| --- | --- | --- | --- |
| `data/sites.json` | The latest snapshot: one row per site. | The fetch | The live snapshot page, the archiver, the diagnostic |
| `data/rules.json` | The latest snapshot seen from the other side: one row per accessibility check, with the sites that fail it. | The fetch | The live snapshot page, the archiver |
| `data/refresh-status.json` | Whether the latest refresh attempt worked. | The publisher | Both pages |
| `data/history/<time>-<digest>.json.gz` | One observation per successful refresh. Never edited. | The archiver | Both pages: the live snapshot reads two for its change strip, Progress over time reads all of them |
| `data/history/index.json` | The list of observations. | The archiver, the publisher | Both pages |
| `data/site-tags.csv` | Your Siteimprove site export. | You, with `scripts/update_site_tags.py` | The fetch |
| `data/site-tags-checked.json` | The date of the last export imported, whether or not it changed the CSV. | You, with `scripts/update_site_tags.py` | The site tags reminder |

"The fetch" is [`scripts/fetch_siteimprove.py`](../scripts/fetch_siteimprove.py), "the archiver" is [`scripts/progress_history.py`](../scripts/progress_history.py) and "the publisher" is [`scripts/publish_progress.py`](../scripts/publish_progress.py). [architecture.md](architecture.md) says when each one runs.

The sample data that ships with the template has exactly this format. Open the files next to this page while you read.

## Conventions

- **`null` means "not available".** It never means zero. A count is `0` only when Siteimprove reported zero.
- **Times** are ISO 8601 in UTC, for example `2026-12-15T07:21:00+00:00`. Scan times come from Siteimprove as they are, in its own style: `2026-12-10 00:35:53Z`.
- **Tags** carry the prefix `tag:` and keep the spelling of the export: `"tag:WordPress"`. Comparisons ignore upper and lower case.
- **Site IDs** are the numbers Siteimprove gives its sites.
- **`"sample": true`** marks made-up data. Real data never has the key. See [sample-data.md](sample-data.md#how-sample-data-and-real-data-are-kept-apart).
- **Levels** are `A`, `AA`, `AAA`, `ARIA` and `BP` (best practices, which Siteimprove calls `si`). The dashboard counts and lists A, AA, ARIA and BP. It never shows AAA, but the files keep it.
- The "Page" column in the tables below says whether the dashboard reads the field. Fields it does not read are kept for audits and for other tools.

## sites.json

### The top level

```json
{
  "generated_at": "2026-12-15T07:21:00+00:00",
  "started_at": "2026-12-15T07:12:35+00:00",
  "collection_complete": true,
  "source_run": "local",
  "sample": true,
  "site_count": 119,
  "in_progress": false,
  "progress": { "completed": 118, "total": 118 },
  "sites": [ … ]
}
```

| Field | Type | Meaning | Page |
| --- | --- | --- | --- |
| `generated_at` | time | When the collection finished. The dashboard shows the date in its first line ("… updated December 15, 2026"). `rules.json` from the same run has the same value. | Yes |
| `started_at` | time | When the collection started. | No |
| `collection_complete` | `true` | Every site was collected. The file is never written otherwise, and the archiver refuses a file without it. | No |
| `source_run` | text | The GitHub Actions run ID, or `"local"`. | No |
| `sample` | `true` | Only in made-up data. Shows the "This is sample data" notice and turns off the links into Siteimprove. | Yes |
| `site_count` | number | The number of rows in `sites`, export-only rows included. | No |
| `in_progress` | `false` | Always `false`. The page still understands `true` (it would show a notice and reload every 10 seconds), but nothing writes it. | Yes |
| `progress` | object | Sites asked for and sites collected. Always equal. Export-only rows are not counted. | No |
| `sites` | list | One row per site: below. | Yes |

### A site row

```json
{
  "id": 99900100074,
  "site_name": "https://apps.example.edu/linguistics-colloquium/",
  "url": "https://apps.example.edu/linguistics-colloquium/",
  "score": 86.66,
  "target_score": 92.24,
  "target_percentage": 93.95,
  "pages": 54,
  "pages_with_issues": 54,
  "visits": null,
  "policies": 12,
  "issues": 3496,
  "issue_types": 16,
  "by_level": {
    "A":    { "issues": 4, "occurrences": 533,  "pages": 51 },
    "AA":   { "issues": 1, "occurrences": 209,  "pages": 54 },
    "AAA":  { "issues": 5, "occurrences": 2179, "pages": 54 },
    "ARIA": { "issues": 1, "occurrences": 82,   "pages": 52 },
    "BP":   { "issues": 5, "occurrences": 493,  "pages": 54 }
  },
  "other_conformance": {},
  "tags": ["tag:Example Unit", "tag:Custom Apps", "tag:Humanities", "tag:On-Premises"],
  "errors": null,
  "issues_available": true,
  "pdf_count": 2,
  "pdfs_with_issues": 2,
  "pdf_total_issues": 55,
  "pdfs_available": true,
  "misspellings": 7,
  "potential_misspellings": 19,
  "misspelling_pages": 7,
  "pages_source": "api",
  "last_crawl": "2026-12-10 00:35:53Z",
  "next_crawl": "2026-12-17 00:35:53Z",
  "crawl_running": false,
  "crawl_enabled": true,
  "crawl_error": null,
  "scan_status": "ok",
  "site_detail": { "product": ["quality_assurance", "accessibility", "seo", "policy"] }
}
```

**Who the site is**

| Field | Type | Meaning | Page |
| --- | --- | --- | --- |
| `id` | number | Siteimprove's site ID. `null` only for an export row without one. | Yes |
| `site_name` | text | The name in Siteimprove, often the address itself. | Yes |
| `url` | text | The site's address. | Yes |
| `tags` | list | The site's tags from the export, each with the `tag:` prefix. Empty when the site has none or is not in the export. | Yes |
| `source` | `"inventory"` | Only on a row that comes from the export alone: [below](#rows-that-come-only-from-the-export). | Yes |
| `site_detail` | object | Whatever else `GET /sites/{id}` returned that is not already on the row. Varies by account. | No |

**Scores**

| Field | Type | Meaning | Page |
| --- | --- | --- | --- |
| `score` | number | Siteimprove's accessibility score for the site (`accessibility_dci_score`), which counts every check, optional ones included. The dashboard calls it "Overall score". | Yes |
| `target_score` | number | The score the site would have with every check of its site target passing (`accessibility_dci_target_score`). `0` when Siteimprove has not worked it out yet. | No |
| `target_percentage` | number | How far along the site is: its score as a percentage of its target score (`site_target_percentage`). **This is the dashboard's "Score".** 100 is the goal. | Yes |
| `target_estimated` | `true` | Only when `target_percentage` is an estimate: [architecture.md](architecture.md#estimated-targets). `target_score` stays `0`. | Yes |
| `target_pending` | `true` | Only when Siteimprove has no target yet and there were too few sites to estimate one. `target_percentage` is then `null`. | No |
| `errors` | list | Notes on what could not be read: `"target 400"` (or 403, 404) and `"Confirmed issues unavailable"`. `null` when nothing went wrong. A site with errors never counts as ready. | Yes |

**Pages and scans**

| Field | Type | Meaning | Page |
| --- | --- | --- | --- |
| `pages` | number | Pages Siteimprove scanned. `0` is a real value: nothing was scanned. | Yes |
| `pages_source` | text | `"api"`, or `"csv"` when the API gave no usable count (none, or not a whole number of 0 or more) and the export's "Pages crawled in last scan" was used. | No |
| `pages_with_issues` | number | The largest number of pages that any one failing check affects. The API does not say how many different pages have at least one issue, so the true figure can be higher. A failing check without a usable page count fails the site's collection rather than count as 0 pages. | Yes |
| `last_crawl` | time | When Siteimprove last scanned the site. | Yes |
| `next_crawl` | time | When it plans to scan it again. | No |
| `crawl_running` | true/false | A scan is running now. | No |
| `crawl_enabled` | true/false | Scheduled scans are on. | No |
| `crawl_error` | text | An error message from the scan, when the API gives one. | No |
| `scan_status` | text | One word that sums up the fields above: see the next table. Missing on export-only rows. | Yes |
| `visits`, `policies` | number | Taken from the site list as they are. | No |

`scan_status` is worked out in this order:

| Value | When | On the dashboard |
| --- | --- | --- |
| `running` | A scan is running now. | In progress |
| `failed` | The API reports a scan error, or the last scan found 0 pages. | Failed |
| `no status` | Siteimprove has no scan time for the site. | Unknown |
| `stale` | The last scan is more than [`scanStaleDays`](configuration.md#scanstaledays) days old. | Not checked recently |
| `ok` | Anything else. | Worked |

**Issues**

| Field | Type | Meaning | Page |
| --- | --- | --- | --- |
| `issues_available` | true/false | `false` when the list of failing checks could not be read. Every count in this table is then `null`. | Yes |
| `issues` | number | Occurrences of all failing checks, every level together. | No |
| `issue_types` | number | How many different checks fail. The "Kinds of issues" column. | Yes |
| `by_level` | object | For each level: `issues` (how many checks fail), `occurrences` (how often they fail) and `pages` (the most pages any one of them affects). | `occurrences` only |
| `other_conformance` | object | `issues` and `occurrences` for a level the pipeline does not know, by Siteimprove's name for it. Normally empty. The page looks here for `aria` and `si` only when `by_level` lacks ARIA or BP, which the current fetch never produces. | Fallback |

The dashboard's "Issues (occurrences)" is not `issues`. It is the sum of `by_level[…].occurrences` over the levels chosen in the Issue type filter: A, AA and ARIA unless you change it.

**PDFs and spelling**

| Field | Type | Meaning | Page |
| --- | --- | --- | --- |
| `pdfs_available` | true/false | `false` when the PDF list could not be read. The three counts below are then `null`. | Yes |
| `pdf_count` | number | PDFs Siteimprove found on the site. | Yes |
| `pdfs_with_issues` | number | PDFs with at least one accessibility issue. "PDFs to fix". | Yes |
| `pdf_total_issues` | number | Issues in all PDFs together. | No |
| `misspellings` | number | Confirmed misspellings. `null` without Siteimprove's Quality Assurance module, and when the total Siteimprove sent is not a whole number of 0 or more (the same for the two fields below). | Yes |
| `potential_misspellings` | number | Words Siteimprove is not sure about. | No |
| `misspelling_pages` | number | Pages with a misspelling. | No |

### Rows that come only from the export

A site that is in `data/site-tags.csv` but that the API did not return still gets a row, so that the dashboard lists every site you know about. Such a row has `"source": "inventory"`, its name, address and tags, the page count from the export if there is one, and nothing else:

```json
{
  "id": 99900105949, "site_name": "Giving", "url": "https://apps.example.edu/giving/",
  "pages": 12, "pages_source": "csv",
  "score": null, "target_score": null, "target_percentage": null,
  "issues": null, "issue_types": null, "issues_available": false, "by_level": {},
  "pdf_count": null, "pdfs_available": false,
  "tags": ["tag:Example Unit", "tag:Custom Apps", "tag:Administration", "tag:On-Premises"],
  "source": "inventory"
}
```

(The other fields are there too, all `null`. There is no `scan_status`.) The Missing data tab lists these sites as "In the site export only".

## rules.json

```json
{
  "generated_at": "2026-12-15T07:21:00+00:00",
  "sample": true,
  "rules": [ … ],
  "by_tag": { "tag:WordPress": [ … ], … }
}
```

`generated_at` equals the one in `sites.json` from the same run. The archiver compares the two, and takes per-check counts only when they match.

### A row of `rules`

One row per Siteimprove check that fails on at least one site, the most frequent first.

```json
{
  "rule_id": 66,
  "title": "Color contrast does not meet enhanced requirement",
  "description": "…",
  "conformance": "aaa",
  "level": "AAA",
  "difficulty": 2,
  "sites_affected": 106,
  "total_occurrences": 43062,
  "max_pages": 487,
  "sites": [[99900104427, 4267, 225, null], [99900104408, 3892, 487, null], …],
  "points_note": "Siteimprove scores colour contrast its own way, so points aren't calculated for it."
}
```

| Field | Type | Meaning | Page |
| --- | --- | --- | --- |
| `rule_id` | number | Siteimprove's number for the check. The key into [`assets/rule-guidance.js`](guidance.md). | Yes |
| `title` | text | Siteimprove's name for the check. | Yes |
| `description` | text | Siteimprove's explanation. May contain HTML. | No |
| `conformance` | text | The level as Siteimprove writes it: `a`, `aa`, `aaa`, `aria`, `si`. | No |
| `level` | text | The same, normalised: `A`, `AA`, `AAA`, `ARIA` or `BP`. | Yes |
| `difficulty` | number | Siteimprove's estimate of how hard the fix is. | No |
| `sites_affected` | number | How many sites fail the check. | Fallback |
| `total_occurrences` | number | How often it fails, all sites together. | Fallback |
| `max_pages` | number | The most pages it affects on any one site. | No |
| `sites` | list | One entry per site that fails the check: below. | Yes |
| `points_note` | text | Why the check has no points, for the dashboard to show. `null` for a check that has points. | Yes |

"Fallback" means the page uses the field only for a `rules.json` that has no `sites` lists, for example one written by hand. Normally it adds up the `sites` entries of the sites in view, so the totals follow the filters.

**Each entry of `sites` is a list of four values:**

```
[ site ID, occurrences, pages, points ]
```

| Position | Meaning |
| --- | --- |
| 1 | The site's `id` in `sites.json`. |
| 2 | How often the check fails on that site. |
| 3 | How many of the site's pages it fails on. |
| 4 | "Points you can gain": how much fixing it adds toward the site's target score. `null` when unknown, and always `null` for AAA and best-practice checks. [points.md](points.md) explains the calculation. |

The entries are sorted by occurrences, the largest first. They include sites that the dashboard hides.

### `by_tag`

The same roll-up once more for each tag, counting only the sites that carry it: `{ "tag:WordPress": [ row, row, … ] }`. These rows have no `sites` and no `points_note`. The dashboard does not read `by_tag`. It is there for other tools, and it makes up a large part of the file.

## refresh-status.json

```json
{ "attempted_at": "2026-12-15T07:21:41+00:00", "success": true, "run_url": "https://github.com/…/actions/runs/123" }
```

| Field | Type | Meaning |
| --- | --- | --- |
| `attempted_at` | time | When the latest refresh attempt was published. |
| `success` | true/false | `false` when the collection failed. The other files then still hold the last good data. |
| `run_url` | text | The workflow run, when there is one. |
| `sample` | `true` | Only for made-up data. The pages then show no freshness warning. |

Both pages show "The latest refresh failed" when `success` is `false`, and "Data is overdue" when the newest observation is more than 30 hours old.

## History observations

Each successful refresh adds one file to `data/history/`. An observation is a cut-down copy of that day's `sites.json` and `rules.json`: it keeps what a comparison between two dates needs, and for each number whether it can be trusted.

**The name** is the collection time in UTC and the first 16 characters of a SHA-256 digest of the content: `20261215T072100Z-cb9915378f30f3d3.json.gz`. The digest leaves out `source`, so the same data gives the same name whichever run collected it.

**The content** is gzip-compressed JSON without spaces:

```json
{
  "schema_version": 1,
  "generated_at": "2026-12-15T07:21:00+00:00",
  "reporting_date": "2026-12-15",
  "started_at": "2026-12-15T07:12:35+00:00",
  "source": "sample",
  "sample": true,
  "sites": [ … ],
  "rules": { "1": { "title": "Page missing a title", "level": "A" }, … }
}
```

| Field | Type | Meaning |
| --- | --- | --- |
| `schema_version` | `1` | The archiver refuses any other value. |
| `generated_at` | time | The collection time, from `sites.json`. |
| `reporting_date` | date | The same moment as a date in the [`timezone`](configuration.md#timezone) setting. This is the date the dashboard shows and compares. |
| `started_at` | time | When the collection started. |
| `source` | text | The workflow run ID, `"local"`, or `"sample"`. |
| `sample` | `true` | Only for made-up data. |
| `sites` | list | One row per visible site, sorted by `key`: below. |
| `rules` | object | The name and level of every check that appears in a `rule_occurrences`. Missing when no per-check counts could be archived. |

**Sites that are left out:** sites with one of the [`excludedTags`](configuration.md#excludedtags), and sign-in pages ([`ignoredHosts`](configuration.md#ignoredhosts)). That is why an observation has fewer rows than `sites.json`.

### A site row in an observation

```json
{
  "key": "id:99900100074",
  "id": 99900100074,
  "url": "https://apps.example.edu/linguistics-colloquium/",
  "site_name": "https://apps.example.edu/linguistics-colloquium/",
  "tags": ["tag:Example Unit", "tag:Custom Apps", "tag:Humanities", "tag:On-Premises"],
  "target_percentage": 93.95,
  "pages": 54,
  "target_estimated": false,
  "eligible": true,
  "reasons": [],
  "scan_status": "ok",
  "last_crawl": "2026-12-10 00:35:53Z",
  "issues_reliable": true,
  "by_level": {
    "A": { "issues": 4, "occurrences": 533 }, "AA": { "issues": 1, "occurrences": 209 },
    "ARIA": { "issues": 1, "occurrences": 82 }, "AAA": { "issues": 5, "occurrences": 2179 },
    "BP": { "issues": 5, "occurrences": 493 }
  },
  "pdf_count": 2, "pdfs_with_issues": 2, "pdf_total_issues": 55,
  "pdfs_reliable": true,
  "rule_occurrences": { "8": 99, "13": 51, "14": 198, … }
}
```

| Field | Meaning |
| --- | --- |
| `key` | What identifies the site from one date to the next: `id:<site ID>`, or `url:<address>` for a row without an ID. The address is written without `https://`, `www.` and a trailing slash. Two rows with the same key stop the archiver. |
| `id`, `url`, `site_name`, `tags` | As in `sites.json`. |
| `target_percentage`, `pages` | As in `sites.json`. Anything that is not a number of zero or more becomes `null`. |
| `target_estimated` | `true` when the score is an estimate. |
| `eligible` | `true` when the score can be compared: `reasons` is empty. |
| `reasons` | Why not, in words: `"Missing or estimated target"`, `"Siteimprove target unavailable"` (the row has `errors`), `"Scan: failed"`, `"Scan: running"`, `"Scan: no status"`, `"Scan: unknown"` (an export-only row). |
| `scan_status`, `last_crawl` | As in `sites.json`. `"unknown"` for an export-only row. |
| `issues_reliable` | `true` when the site is eligible and every issue count is there. |
| `by_level` | `issues` and `occurrences` for each level. No `pages`. |
| `pdf_count`, `pdfs_with_issues`, `pdf_total_issues` | As in `sites.json`. |
| `pdfs_reliable` | `true` when the PDF list was read. |
| `rule_occurrences` | Occurrences of each failing check on this site, by rule ID. |

A site gets `rule_occurrences` only when its issue counts are reliable and the per-check counts add up, level by level, to its `by_level` totals. When `rules.json` is missing, comes from another run or does not add up, no site gets them, the observation has no `rules`, and the archiver prints a warning. A site with reliable counts and no failing checks has an empty `rule_occurrences`.

A stale scan is still eligible. Only `ok` and `stale` are.

## history/index.json

```json
{
  "schema_version": 1,
  "entries": [
    {
      "path": "history/20261215T072100Z-cb9915378f30f3d3.json.gz",
      "generated_at": "2026-12-15T07:21:00+00:00",
      "date": "2026-12-15",
      "site_count": 114,
      "eligible_count": 103,
      "mean_target": 96.34601941747572,
      "rule_counts": true,
      "sample": true
    }
  ]
}
```

| Field | Meaning |
| --- | --- |
| `path` | The observation, relative to `data/`. |
| `generated_at`, `date` | Its collection time and its `reporting_date`. |
| `site_count` | Rows in the observation. |
| `eligible_count` | Rows with `eligible: true`. Neither page uses an observation with none as a starting point. |
| `mean_target` | The average `target_percentage` of the eligible rows. `null` when there are none. |
| `rule_counts` | Whether the observation has per-check counts. The Issues tab of Progress over time needs them on both dates. |
| `sample` | Only for made-up data. |

The index is rebuilt from the observation files every time, oldest first. Never edit it by hand: delete or add observation files and let `scripts/progress_history.py` or the next refresh rebuild it. When two observations have the same `date`, the page uses the later one.

## site-tags.csv

Your Siteimprove site export, exactly as Siteimprove wrote it with one exception: in the "Users with access" column the import script puts a fixed placeholder text where the user names were. (It also blanks any column it does not know.) It may be UTF-16 or UTF-8, tab-separated or comma-separated. Column names are matched without regard to case, and spaces and underscores are the same.

| Column | Used for |
| --- | --- |
| `Site ID` (or `ID`) | Matching a row to an API site. |
| `Site URL` (or `URL`) | Matching when the ID does not match, and the address of an export-only row. The pages link to an address only when it starts with `http://` or `https://`; anything else is shown as text. |
| `Site name` (or `Name`) | Matching when neither ID nor address match, and the name of an export-only row. |
| `Tags` (or `Labels`) | The site's tags, separated by commas, semicolons or vertical bars. |
| `Pages crawled in last scan` | The page count when the API gives none. |

Every other column is ignored. [site-tags.md](site-tags.md) covers the export itself.

## site-tags-checked.json

Written by the import script next to `site-tags.csv`, with every import:

```json
{
  "export_date": "2026-12-14"
}
```

`export_date` is the day the export file was last changed on the computer that imported it, normally the day it was downloaded. The [site tags reminder](site-tags.md#the-reminder) counts from the newest commit to this file or to the CSV, so an export that matched the committed CSV exactly still counts as an import. Nothing else reads it. The sample data has none.

## The published copies

GitHub Pages never gets these files as they are. The deploy encrypts each one into `<name>.enc.json`; an observation `x.json.gz` becomes `x.enc.json` and stays compressed inside. [architecture.md](architecture.md#publishing-and-the-password) describes the format.

## Changing the format

Other tools may read these files, and old observations stay in the archive for good. So:

- **Add fields rather than change them.** A new field on a site row in `sites.json` needs nothing else. The page ignores what it does not know.
- **A new field in observations** needs a line in `normalize()` in `scripts/progress_history.py`. Old observations will not have it, so whatever reads it must cope with its absence.
- **Changing the meaning of an existing observation field** means a new `schema_version`, and code that still reads version 1 files. Avoid it.
- **Keep "not available" as `null`.** A missing number that turns into `0` somewhere is the worst mistake this pipeline can make.
- Update this page, the [stand-in API](sample-data.md) if the new field comes from a new request, and the tests: `tests/test_progress.py` for the fetch and the archiver, `tests/progress-core.test.js` for comparisons.
- Rebuild the sample data so that the shipped files show the new field: [sample-data.md](sample-data.md#rebuilding-the-sample-data).
