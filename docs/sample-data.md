# The sample data

Back to the [README](../README.md) · [All documentation](README.md)

The template opens with made-up data so that the dashboard works the moment you copy it, before any Siteimprove account is connected. This page describes that data, the made-up account it comes from, and the stand-in for the Siteimprove API that lets you run the whole pipeline on your own computer.

- [What ships in the repository](#what-ships-in-the-repository)
- [The made-up account](#the-made-up-account)
- [How the sample data is made](#how-the-sample-data-is-made)
- [Rebuilding the sample data](#rebuilding-the-sample-data)
- [A scratch copy with other data](#a-scratch-copy-with-other-data)
- [Running the pipeline against the stand-in API](#running-the-pipeline-against-the-stand-in-api)
- [How sample data and real data are kept apart](#how-sample-data-and-real-data-are-kept-apart)
- [What is real about it, and what is a guess](#what-is-real-about-it-and-what-is-a-guess)

## What ships in the repository

Everything in [`data/`](../data/README.md) is sample data until your first refresh:

| File | Contents |
| --- | --- |
| `data/sites.json` | 119 made-up sites, as the newest collection left them. |
| `data/rules.json` | The 57 accessibility checks those sites fail, with the sites that fail each. |
| `data/history/` | Seventeen weekly observations, 25 August to 15 December 2026, and their index. |
| `data/site-tags.csv` | The matching site export, in the format Siteimprove writes. |
| `data/refresh-status.json` | "The last refresh worked." |

Each of these (except the CSV) carries `"sample": true`. That flag has four effects:

- Both pages show a yellow notice: "This is sample data."
- Links from the dashboard into Siteimprove are off, because the made-up site numbers would open nothing.
- The site-tags reminder does nothing, because there is no real export to keep fresh.
- The first real collection replaces the sample data, and the sample observations are deleted from the history. Nobody has to clean up by hand.

**Nothing in the sample data describes a real website.** The names are invented, every address is on `example.edu`, a domain reserved for examples, and the site numbers start at 99,900,100,000. The export's "Users with access" column holds only Siteimprove's placeholder text, never a name.

## The made-up account

The sample account is a university unit called "Example Unit" with about 120 websites: departments, labs, student services and offices, on four platforms. It lives in [`scripts/sample_portfolio.py`](../scripts/sample_portfolio.py).

Its tags match the settings file the template ships with:

| Kind of tag | Tags in the sample |
| --- | --- |
| A tag every site carries | `Example Unit` |
| Platform | `WordPress`, `WP`, `WP-Courses`, `WP-Labs`, `Drupal`, `Google Sites`, `Google-Sites`, `Custom Apps` |
| Part of the unit | `Humanities`, `Natural Sciences`, `Social Sciences`, `Research`, `Student Services`, `Administration` |
| Hosting | `Cloud Hosting`, `On-Premises` |
| Sites to hide | `Test Sites`, `Development` |

The two spellings of some platform tags are on purpose: real accounts have them, and they show what `tags` and `tagPrefixes` in the settings are for.

### The awkward cases

A real Siteimprove account is never tidy, and most of the pipeline's care goes into the untidy parts. The sample account therefore contains one or more of each case the pipeline has to cope with:

| In the sample account | Sites | What the dashboard does |
| --- | --- | --- |
| Scanned, with a score | most | The normal case. |
| Never scanned: the API answers 400 to every question about it | 2 | "Never scanned by Siteimprove". No numbers, and never a zero. |
| The last scan found 0 pages | 2 | "Last check failed". |
| A scan is running right now | 3, different ones each week | "Check in progress". |
| Not scanned for weeks | 2 | "Not checked recently". |
| A score, but Siteimprove reports no target yet (it sends zeros) | 2 | The target is estimated from sites with a similar score and marked "(estimated)". |
| The PDF list answers 404 | 2 | PDF counts are unavailable, not zero. |
| The spelling module is not licensed (403) | 1 | Spelling counts are unavailable. |
| In the export without tags | 2 | Shown under "Uncategorized". |
| Created after the export was made | the newest site | In the API only, so untagged until the next export. |
| In the export but not in the API | 1 | "In the site export only". Listed with its tags and no numbers. |
| A sign-in page that Siteimprove lists as a site | 1 | Dropped everywhere. |
| Tagged as a test or development site | 5 | Hidden everywhere. |
| Added during the weeks of history | 3 | Not scanned for its first six days, then a normal site without earlier history. |
| Removed during the weeks of history | 1 | In the early observations only. |

Open the Missing data tab and set **More filters → Last check** to All to see most of them at once.

One site is in three rows of this table. The newest site was added five days before the story ends, so on the last day it is not in the export yet and has not had its first scan. That is why the tab lists three sites as "Never scanned by Siteimprove" and not two, and why three sites have no tags.

### The story

The account changes over the sixteen weeks before its end date, so that the saved history has something to compare. That is long enough for every shortcut on the Progress over time page, "Last 3 months" included, to find a snapshot to start from. Each ordinary site follows one of five paths:

| Path | Share of sites | What happens |
| --- | --- | --- |
| Idle | most | Nothing changes. |
| Steady | about a fifth | The team fixes a little every week. |
| Release | a few | One theme release fixes the theme's problems on every page at once. |
| Finish | a few | The site works through its whole list and reaches the goal. |
| Worse | about a tenth | New content arrives part-way through with a problem the site did not have. |

The export is always a little older than the data, as in real life: the sample export is the site list as it stood nine days before each collection.

### The scores

Every check a sample site fails takes points off its score, more the larger the share of its elements that fail. The site's target score is what it would score with every Level A, AA and ARIA problem fixed. These are the same rules the dashboard relies on for "points you can gain" ([points.md](points.md)), so on most sample sites the points add up exactly to the gap between score and target score.

Real accounts are not that neat. About one sample site in eleven is therefore given a score that its checks do not fully explain, and colour contrast is scored by an invented "how far off are the colours" figure, because that is roughly what Siteimprove does and what the API does not reveal. Those sites show what the dashboard does when the arithmetic does not close: it leaves the points for contrast blank.

## How the sample data is made

Nothing writes the sample files by hand. They come out of the real pipeline:

```
 scripts/sample_portfolio.py      the made-up account, at any moment in time
            │
            ▼
 scripts/stand_in_api.py          serves it over HTTP on this computer, in the
            │                     shape of the Siteimprove API
            ▼
 scripts/fetch_siteimprove.py     the real fetch, pointed at the stand-in
            │
            ▼
 scripts/progress_history.py      the real archiver
            │
            ▼
 data/                            the files the dashboard reads
```

[`scripts/make_sample_data.py`](../scripts/make_sample_data.py) drives this once for each week of the story. For each week it sets the stand-in and the fetch's clock to the same night, writes the site export as it stood then, runs the fetch exactly as the nightly workflow does, and archives the result. The last week's collection becomes `sites.json` and `rules.json`.

Two consequences:

- **The sample data is always in the format the current code writes.** If you change the fetch, rebuild the sample data and it follows.
- **The same arguments always give the same files, byte for byte.** A test checks this. A rebuild that changes a file therefore means the code changed, not chance.

## Rebuilding the sample data

Only do this in a repository that still holds sample data. The script refuses to touch a folder that holds real data.

It builds everything in a temporary folder first and replaces the old sample data only once every week has been collected. A build that stops on the way, for example because you were in the middle of changing the fetch, changes nothing in `data/`: the pages keep working on the sample data that was there.

```bash
python3 scripts/make_sample_data.py
```

The story then ends today. To end it on a day of your choosing, for example to reproduce the shipped files exactly:

```bash
python3 scripts/make_sample_data.py --end-date 2026-12-15
```

It takes a few seconds and prints one line per week:

```
Building sample data in …/data ...
  2026-08-25  117 sites collected and archived
  ...
  2026-12-15  119 sites collected and archived

Done: 119 sites, 57 accessibility checks, 17 weekly observations from 2026-08-25 to 2026-12-15.
Every file is flagged as sample data. Open the dashboard to see it: docs/development.md.
```

| Option | Default | Meaning |
| --- | --- | --- |
| `--out FOLDER` | `data/` | Where to write. |
| `--end-date YYYY-MM-DD` | today | The day of the newest snapshot. |
| `--weeks N` | 16 | Weeks of history before it, one observation a week. With the newest one that makes seventeen observations. |
| `--sites N` | 120 | Sites in the account, from 30 to 300. |
| `--seed N` | 1817 | Which made-up account. Another number gives other sites. |
| `--verbose` | off | Show the fetch's own progress messages. |

It needs the `requests` package (`pip install -r scripts/requirements.txt`).

## A scratch copy with other data

To see the dashboard with a smaller or larger account, or a longer history, build one in the `.try/` folder, which Git ignores:

```bash
python3 scripts/make_sample_data.py --out .try/site/data --sites 40 --weeks 12 --seed 7
```

```bash
cp -R index.html progress.html favicon.svg dashboard.config.json assets .try/site/
```

```bash
python3 -m http.server 8001 --bind 127.0.0.1 --directory .try/site
```

Open <http://127.0.0.1:8001/>. Delete `.try/` when you are done.

With fewer than about 50 scored sites the pipeline does not estimate missing targets, because there are too few similar sites to compare with. A small account therefore shows the "no target yet" sites as "No score yet", which is the other branch of that rule.

## Running the pipeline against the stand-in API

The stand-in lets you watch the real fetch work, step through it in a debugger, or try a change, without an account and without touching `data/`.

In one terminal, start it:

```bash
python3 scripts/stand_in_api.py
```

It prints what the account holds and the command for the other terminal:

```
Sample account, seed 1817: 119 sites in the API on 2026-12-15, 119 in the export.
  97 ordinary sites; special cases: 2 failed, 5 hidden, 1 junk, 2 never, 3 new, 2 no pdfs, 1 no spelling, 2 pending, 2 stale, 2 untagged.

Listening on http://127.0.0.1:8765/v2  (Ctrl+C to stop)
```

In a second terminal, run the fetch against it. This is one command over several lines:

```bash
SITEIMPROVE_API_ROOT=http://127.0.0.1:8765/v2 \
SITEIMPROVE_EMAIL=you@example.edu SITEIMPROVE_API_KEY=sample-key \
SITEIMPROVE_OUTPUT_DIR=.try/data \
  python3 scripts/fetch_siteimprove.py
```

Then archive what it collected:

```bash
python3 scripts/progress_history.py --data-dir .try/data
```

`.try/data/` now holds `sites.json`, `rules.json` and `history/`, all flagged as sample data.

Things to know:

- **Any user name is accepted; the API key must be `sample-key`.** Anything else answers 401, which is a quick way to see the fetch's "Auth check failed" message.
- **`SITEIMPROVE_OUTPUT_DIR` keeps `data/` out of it.** If you leave it out in a repository that holds real data, the fetch stops rather than replace real data with sample data.
- **The stand-in listens on this computer only** (`127.0.0.1`). Because the API root is on this computer, the fetch knows the data cannot be real and flags it as sample data.
- **The fetch still reads `data/site-tags.csv`,** the shipped sample export. The stand-in's story ends today, while that file is the export as it stood when the sample data was built. On a later day two or three sites therefore differ, for example a site the story has not "created" yet shows as "In the site export only". That is harmless.

Options of the stand-in:

| Option | Meaning |
| --- | --- |
| `--port N` | Listen on another port (default 8765). Use the same port in `SITEIMPROVE_API_ROOT`. |
| `--date YYYY-MM-DD` | Serve the account as it stood on that day. |
| `--flaky` | Answer "429 Too Many Requests" to about one request in forty, the first time it is made. Run the fetch against it to watch it wait and try again. |
| `--seed`, `--sites`, `--weeks` | Another account, as for the generator. |
| `--verbose` | Print every request. |

To try only the sign-in: add `--check` to the fetch command. It signs in, counts the sites and writes nothing.

## How sample data and real data are kept apart

[`scripts/sample_data.py`](../scripts/sample_data.py) holds two rules, and every script that writes data keeps them.

**Real data replaces sample data.** The first real observation that is archived or published deletes the sample observations around it. This is what turns the template into your dashboard at the first refresh.

**Sample data never joins real data.**

| Attempt | What happens |
| --- | --- |
| The fetch runs against the stand-in with a real `data/` folder as its output | It stops before the first request: "holds real data, and a collection from the stand-in API would replace it". |
| `make_sample_data.py` is pointed at a folder with real data | It stops: "holds real data. Sample data would replace it; use --out". |
| A sample snapshot is archived into a history with real observations | Refused: "Refusing to add sample data to a history that holds real observations". |
| A sample collection is published over real observations | Refused: "Refusing to publish sample data over real observations". |

What counts as sample data is decided in one place: data collected from an API root on this computer (`localhost`, `127.0.0.1` or `::1`) is sample data, and is flagged `"sample": true` when it is written. Nothing else sets the flag.

The tests in [`tests/test_sample_data.py`](../tests/test_sample_data.py) cover each of these rules, and also check the `data/` folder of the repository they run in: it must be all sample or all real, never a mix.

**Keep the sample tools after you go live.** The tests use the made-up account and the stand-in, so `sample_portfolio.py`, `stand_in_api.py`, `make_sample_data.py` and `sample_data.py` are needed even when `data/` holds your own data.

## What is real about it, and what is a guess

The stand-in exists to exercise this pipeline. **It is not a reference for the Siteimprove API**, and nothing should be built against it other than this pipeline.

Taken from how the real API behaves, as the fetch has to handle it:

- the addresses of the eleven requests the fetch makes, and HTTP Basic sign-in;
- lists that arrive in pages, with `items`, `total_items` and `total_pages` on every page, which is what the fetch checks each list against;
- 400 answers for a site that was never scanned;
- a target score and target percentage of 0 for a site whose target Siteimprove has not worked out yet;
- the `conformance` values `a`, `aa`, `aaa`, `aria` and `si`;
- the fields of the crawl status that the fetch reads: `last_crawl`, `next_crawl`, `is_crawl_running`, `is_crawl_enabled`;
- the site export: its thirteen columns, UTF-16 encoding with a byte-order mark, tabs between cells, and the placeholder text in "Users with access";
- the check numbers and titles (rule 2 "Image missing a text alternative" and so on), so that the guidance text lines up with the sample data. The descriptions of the checks were written for the sample.

Guesses, and deliberate simplifications:

- **The PDF rows.** The stand-in gives each PDF an `issues` number. The fetch looks for a count under several field names because the real field was never pinned down.
- **The passed-checks rows.** They have the same shape as the failed-checks rows. The fetch reads only `rule_id` and `occurrences` from them.
- **Spelling.** Only the totals are served; the lists themselves are empty, because the fetch reads only the totals.
- **Site detail.** `GET /sites/{id}` returns a handful of fields, including a `product` list that is only there to look plausible.
- **Everything else answers 404,** including the extra requests the diagnostic makes (`/a11y/overview/groups`, `/content/crawl/history`, `/dci/overview`, the potential issues).
- **The scores.** They follow the "points you can gain" arithmetic by construction. That shows the dashboard working as designed; it is not evidence that the arithmetic matches Siteimprove. The evidence for that is in [points.md](points.md), and you should repeat the check on your own account.
