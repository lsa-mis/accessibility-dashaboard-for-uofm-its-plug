# data/

The dashboard's data: the latest results, the saved history and the site export. The repository is the database, and this folder is where it lives.

Back to the [README](../README.md) · [All documentation](../docs/README.md)

## What is here

```
data/
  sites.json             the latest snapshot: one row per site
  rules.json             the same snapshot by accessibility check, with the sites that fail each
  refresh-status.json    whether the latest refresh attempt worked
  site-tags.csv          your Siteimprove site export, user names removed
  site-tags-checked.json the date of the last export imported (from your first import on)
  history/
    index.json           the list of saved observations
    <time>-<digest>.json.gz   one observation per successful refresh
```

| File | Written by | Changes |
| --- | --- | --- |
| `sites.json`, `rules.json` | The nightly refresh | Every successful refresh replaces both. |
| `refresh-status.json` | The nightly refresh | Every attempt, successful or not. |
| `history/*.json.gz` | The nightly refresh | One file is added each time. Existing files are never changed. The Progress over time page is drawn from these. |
| `history/index.json` | The nightly refresh | Rebuilt each time from the files in the folder. |
| `site-tags.csv` | You, with `scripts/update_site_tags.py` | About once a month, and when sites are added or retagged. |
| `site-tags-checked.json` | You, with `scripts/update_site_tags.py` | With every import, also one that found nothing to change. The site tags reminder counts from it. Not in the sample data. |

[docs/data-format.md](../docs/data-format.md) describes every field of every file.

## Until your first refresh, this is sample data

The template ships with a made-up account so that the dashboard opens right away: 119 sites, 57 checks and seventeen weekly observations. Every address is on `example.edu`, and none of it describes a real website. You can tell sample data by a line near the top of each JSON file:

```json
"sample": true,
```

Your first successful refresh replaces `sites.json` and `rules.json` and deletes the sample observations from `history/`. You replace `site-tags.csv` yourself, by importing your own export; the refresh stops with an explanation if you have not. [docs/setup.md](../docs/setup.md) has the steps, and [docs/sample-data.md](../docs/sample-data.md) describes the sample account.

## Leave these files to the scripts

- **Do not edit the JSON files by hand.** They are replaced at the next refresh, and a hand-made change to an observation breaks the rule that history is never rewritten.
- **Do not commit data from your own computer.** If you run the fetch locally, send its output elsewhere (`SITEIMPROVE_OUTPUT_DIR=.try/data`). Local commits to these files collide with the nightly commit.
- **Change `site-tags.csv` only through `scripts/update_site_tags.py`.** A raw Siteimprove export names every user with access to each site. The script removes those names; a file copied here by hand would publish them to everyone who can read the repository.
- **Pull before you work.** The refresh commits here every night.

To drop early observations from comparisons, set [`trackingStart`](../docs/configuration.md#trackingstart) instead of deleting files. [docs/troubleshooting.md](../docs/troubleshooting.md#starting-over) covers the rare cases where files have to go.

## Who can read this

Everything here is plain text. **Anyone who can read the repository can read every site's results**, without the dashboard's password. That is why the repository must be private or internal.

The published dashboard does not serve these files. The deploy encrypts each one and publishes only the encrypted copies: [docs/architecture.md](../docs/architecture.md#publishing-and-the-password). `site-tags.csv` and `site-tags-checked.json` are not published at all.

## How it grows

| What | Size |
| --- | --- |
| `sites.json` | About 1.7 KB per site. |
| `rules.json` | A few hundred KB to a few MB. It grows with the number of sites and, more, with the number of different tags. |
| One observation | About 120 bytes per site, compressed. |
| A year of nightly observations | About 20 MB for 500 sites. |

Observations are kept for good. The refresh prints the size of the history in its log each night and warns above 500 MiB. Because `sites.json` and `rules.json` are rewritten nightly, the repository's Git history grows faster than the folder does; for a few hundred sites that is no concern for years.
