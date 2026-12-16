# The site export and site tags

Back to the [README](../README.md) · [All documentation](README.md)

The dashboard groups sites by platform and by part of your unit. Both come from the tags your Siteimprove administrators put on each site, and those tags reach the dashboard through one file: `data/site-tags.csv`, an export you download from Siteimprove and commit with a script.

- [Why a file, and not the API](#why-a-file-and-not-the-api)
- [The monthly routine](#the-monthly-routine)
- [What the import script does](#what-the-import-script-does)
- [Listing the tags](#listing-the-tags)
- [Reading the summary](#reading-the-summary)
- [When the script stops](#when-the-script-stops)
- [The reminder](#the-reminder)
- [What the pipeline takes from the file](#what-the-pipeline-takes-from-the-file)
- [Tagging advice](#tagging-advice)

## Why a file, and not the API

The Siteimprove API returns each site's name, address and numbers, but not its tags. The tags are visible only in the Siteimprove interface, which needs a person signed in with a browser, so a scheduled job cannot read them.

The interface can export the site list with its tags, though. Someone downloads that export now and then, and the pipeline merges it with what the API returns. Nothing refreshes the file on its own: a site added or retagged in Siteimprove shows the old state on the dashboard until the next export is committed.

## The monthly routine

Do this about once a month, and whenever sites were added, removed or retagged in Siteimprove. It takes five minutes.

1. **Export.** In Siteimprove, open **Settings → Sites**. Clear any search or filter so that every site is listed, then choose **Export**. This guide calls the downloaded file `~/Downloads/sites.csv`.

2. **Preview.** From the repository folder:

   ```bash
   python3 scripts/update_site_tags.py ~/Downloads/sites.csv
   ```

   Nothing is written. The script prints what would change. Read it: [Reading the summary](#reading-the-summary).

3. **Open a pull request.**

   ```bash
   python3 scripts/update_site_tags.py ~/Downloads/sites.csv --pr
   ```

   The script commits the cleaned file on a new branch cut from the latest `main` and opens a pull request with the same summary. Your local files and your current branch are not touched.

   If nothing changed in Siteimprove since the last import, the export matches the committed file exactly. The pull request then changes only `data/site-tags-checked.json`, the record of the check: see [The reminder](#the-reminder).

4. **Merge the pull request.** The new tags are used at the next nightly refresh. To use them sooner, run **Actions → Refresh Siteimprove data → Run workflow**.

5. **Delete the download.** `~/Downloads/sites.csv` still lists user names.

**The raw export names every user with access to each site.** Never commit it, attach it to an issue or paste from it. Always go through the script, which keeps the names out. As a safety net, a file named `sites.csv` in the repository folder is ignored by Git.

`--pr` needs the [GitHub CLI](https://cli.github.com), signed in. Without it, use `--write`, which replaces your local `data/site-tags.csv` and `data/site-tags-checked.json` and commits nothing. Then commit and push those two files yourself.

| Command | What it does |
| --- | --- |
| `update_site_tags.py <export>` | Preview: prints the summary, writes nothing. |
| `update_site_tags.py <export> --tags` | Lists every tag in the export and what the settings file makes of it. Writes nothing. |
| `update_site_tags.py <export> --pr` | Commits the cleaned file and the record of the check on a new branch from the latest `main` and opens a pull request. |
| `update_site_tags.py <export> --write` | Replaces the local `data/site-tags.csv` and `data/site-tags-checked.json`. Commits nothing. |
| `--force` with `--pr` or `--write` | Accepts an export that drops many sites or leaves many untagged. See [When the script stops](#when-the-script-stops). |

## What the import script does

[`scripts/update_site_tags.py`](../scripts/update_site_tags.py) does four things, in this order.

**1. It keeps private data out.** The export has a column "Users with access" that names every user of each site. The script replaces the content of that column with a fixed placeholder text. (It is the text Siteimprove itself prints there when an export covers many sites, so rows that did not change stay identical from one import to the next.) A column the script has never seen is blanked, so a column Siteimprove adds one day cannot slip into the repository unnoticed. To publish such a column, add its name to `PUBLISHABLE` in the script after checking what it holds.

Every other byte of the export is preserved: its encoding (UTF-16 as Siteimprove writes it, or UTF-8), its separators, its quoting and its line ends. The script proves this to itself before it writes anything. It reads the original and the cleaned file again with a second, independent parser and checks that only the withheld columns differ. If that check fails it stops with "Internal check failed" and writes nothing.

**2. It checks the file.** The right export (one row per site, with Site ID, Site name, Site URL and Tags columns), every row complete, every Site ID a number and none repeated.

**3. It compares with the file in the repository** and prints what changed. It refuses an export that looks filtered or cut short: one that is missing more than a fifth of the sites in the current file, or in which more than a tenth of the sites have no tags.

**4. It writes the result,** if you asked it to. With `--pr` it works in a temporary copy of the repository cut from the latest `main` on GitHub, so it does not matter what your local checkout looks like, and it compares with the file on `main`, not with your local file. Only one site-tags pull request may be open at a time.

With the CSV it writes a second, small file, `data/site-tags-checked.json`. It holds one thing, the date of the export (`{"export_date": "2026-12-14"}`), and the [reminder](#the-reminder) counts from it. An export that matches the committed file exactly changes no tags, but it is a check all the same: the script then writes only this record, unless it already holds that date.

While the repository still holds the template's sample data, the current file is the sample export. There is nothing meaningful to compare with, so the script says so and reports only what your export contains.

## Listing the tags

```bash
python3 scripts/update_site_tags.py ~/Downloads/sites.csv --tags
```

This is the tool for writing and checking the `platforms`, `excludedTags` and `nonAreaTags` settings. It lists every tag in the export, most common first, with the number of sites that carry it and what [`dashboard.config.json`](configuration.md) makes of it:

```
119 sites with 19 different tags.

    Sites  Tag               What dashboard.config.json makes of it
      116  Example Unit      neither a platform nor an area (nonAreaTags)
       47  Cloud Hosting     neither a platform nor an area (nonAreaTags)
       44  On-Premises       neither a platform nor an area (nonAreaTags)
       39  WordPress         platform: WordPress
       27  Humanities        area: a part of your unit
      ...
        4  WP-Labs           platform: WordPress
        3  Test Sites        hidden: sites with this tag are never shown
      ...

3 sites have no tags at all.
With these settings, 5 sites would be hidden and 3 sites would have no platform (shown as "Uncategorized").

Nothing was written. The tags are named under "platforms", "excludedTags" and "nonAreaTags" in dashboard.config.json: docs/configuration.md.
```

That is what the template's sample export gives. The file can also be the one the dashboard already uses, which is the quick check after you edit the settings:

```bash
python3 scripts/update_site_tags.py data/site-tags.csv --tags
```

| It says | Meaning |
| --- | --- |
| `platform: <name>` | The tag is listed under that platform's `tags`, or starts with one of its `tagPrefixes`. |
| `hidden: …` | The tag is in `excludedTags`. Sites carrying it are left out everywhere. |
| `neither a platform nor an area (nonAreaTags)` | The tag is in `nonAreaTags`. |
| `area: a part of your unit` | Everything else. These tags appear in the "Sites by area" chart of a common problem. |

The roles are worked out with the same rules, in the same order, as the page uses. A test compares the two.

## Reading the summary

The preview and the pull request carry the same summary. An example:

```
## Summary

Replaces `data/site-tags.csv` with the Dec 14 per-site export from Siteimprove (Settings → Sites → Export).

- **Sites:** 5 (previously 4). 2 added, 1 removed.
- **Retagged:** 1 existing site (1 × +Drupal +Research −WordPress).
- **Sites per tag:** Drupal 1 → 2, Research 0 → 1, WordPress 2 → 1.
- **URL changes:** `https://www.example.edu/folklore/` → `https://www.example.edu/folklore-studies/`
- **Pages crawled:** updated on 1 site.

"Users with access" holds the placeholder text instead of user names, which are kept out of the repository. Every other field matches the export exactly.

## Heads-up

- **1 new or changed site has no tags in Siteimprove.** They show untagged until someone tags them there:
  - https://sites.example.edu/field-school/
- **1 site was re-created in Siteimprove with a new ID**, so earlier score history does not carry over:
  - `https://apps.example.edu/room-booking/` (4 → 7)
```

| Line | What to look for |
| --- | --- |
| **Sites** | Added and removed sites, compared by Site ID. A large number removed usually means a filter was active during the export. |
| **Retagged** | Sites whose tags changed, grouped by the kind of change. `+` is a tag gained, `−` a tag lost. |
| **Sites per tag** | Tags whose number of sites changed, biggest change first. At most twelve are shown. |
| **URL changes** | Sites that kept their ID and changed their address. |
| **Pages crawled** | Sites whose "Pages crawled in last scan" changed. Expected on nearly every import. |
| **Heads-up: no tags** | New sites without tags, and sites that lost all their tags. They appear under "Uncategorized" until someone tags them in Siteimprove. |
| **Heads-up: re-created** | A site that disappeared and came back at the same address with a new Site ID. The dashboard follows sites by ID, so the site's saved history starts again. |

In a pull request the summary also lists every added and removed site, folded away under a heading.

The dates in the title and the summary ("Dec 14") are the day the export file was last changed on your computer, normally the day you downloaded it.

## When the script stops

The script prints `Stopped:` and a reason, and writes nothing.

| Message | What it means and what to do |
| --- | --- |
| `… is not a file.` | The path is wrong. Check the file name in your Downloads folder. |
| `The file is not readable text.` | Not a CSV file. Export again from **Settings → Sites**. |
| `This is not the per-site export: it has no … column` | You exported another report, often the tag summary (one row per tag). Use **Export** on the site list itself. |
| `The header names a column twice.` `Row N has X columns; the header has Y.` `Row N has a quote that is never closed.` `Row N has text after a closing quote.` | The file is damaged, perhaps opened and saved again in a spreadsheet program. Export again and do not open the file in between. |
| `Row N: Site ID … is not a number.` `Site ID … is on rows A and B.` `The export lists no sites.` | Also a damaged or edited file. Export again. |
| `N of the M sites in the current file are missing from this export.` | More than a fifth of the sites are gone. A search or filter was probably active in Siteimprove: clear it and export again. If the sites really were removed, run again with `--force`. |
| `N of the M sites have no tags, so the export may be missing its tag data.` | More than a tenth of the sites are untagged. If that is true of your account, run again with `--force`. |
| `A site tags update is already open: <address>` | An earlier pull request was not merged. Merge or close it, then run again. |
| `Branches update-site-tags-<date> to …-9 already exist on GitHub.` | Old branches from earlier imports on the same day. Delete them on GitHub. |
| `--pr needs the GitHub CLI` | Install `gh` and sign in with `gh auth login`, or use `--write`. |
| `The current data/site-tags.csv could not be read.` | The file in the repository is damaged, so there is nothing to compare with. Delete it, then import a fresh export with `--write` and commit the result. |
| `Internal check failed: …` | The script could not prove that it changed only what it meant to. Nothing was written. Keep the export and report the problem to whoever maintains your copy of the dashboard. |
| `` `git …` failed. `` | A Git or GitHub command failed; its own message follows. The usual causes are no network, or no permission to push to the repository. |

Two answers are not errors:

| It says | Meaning |
| --- | --- |
| `… already holds this export, so the tags are current.` | Nothing changed in Siteimprove since the last import. With `--pr` the script opens a pull request that changes only `data/site-tags-checked.json`, titled "Confirm site tags data from … Siteimprove export". Merge it: that is what tells the reminder the export was checked. |
| `Nothing to do: … already holds this export, and its check is recorded.` | The repository is up to date, the record of the check included. |

## The reminder

Because nothing refreshes the file on its own, the **Site tags reminder** workflow watches how long ago the export was last imported.

- Every Monday at 9 a.m. (`America/Detroit`), and whenever `data/site-tags.csv` or `data/site-tags-checked.json` changes on `main`, it looks up the newest commit to either file. That is the last import, also when the export changed nothing.
- When that was more than 30 days ago it opens one GitHub issue titled "Refresh site-tags.csv (last updated YYYY-MM-DD)", with the steps above. It never opens a second one while the first is open.
- After the next import it closes the issue with a comment.
- While the repository still holds the template's sample data it does nothing.

Without the record, an export identical to the committed file would leave the CSV's last commit where it was, and the issue would reopen every Monday however often someone checked.

Two repository variables adjust it (**Settings → Secrets and variables → Actions → Variables**):

| Variable | Default | Meaning |
| --- | --- | --- |
| `SITE_TAGS_MAX_AGE_DAYS` | `30` | Days before the file counts as stale. |
| `SITE_TAGS_REMINDER_ASSIGNEES` | nobody | Comma-separated GitHub user names to assign the issue to. Assign someone, or nobody is notified. |

To see what it would do without touching any issue (needs `gh`, signed in):

```bash
python3 scripts/check_site_tags_age.py --dry-run
```

## What the pipeline takes from the file

The fetch ([`scripts/fetch_siteimprove.py`](../scripts/fetch_siteimprove.py)) reads `data/site-tags.csv` at every refresh and takes three things from it.

**Tags.** Each site the API returns gets the tags of its row in the file. The row is found by Site ID; if the ID is not in the file, by address; if that fails too, by name. A cell such as `WordPress, Humanities, Research` is split at commas (semicolons and vertical bars also work).

Nothing is ever guessed from a site's name or address, and two details keep it that way:

- **A row without tags is an answer.** The first of the three lookups that finds the site's row settles it, also when that row has no tags. A site that the file lists without tags therefore has no tags on the dashboard. It never goes on to take the tags of another site that happens to have the same name.
- **A shared address or name finds nothing.** When two rows have the same address, or the same name, and different tags, that address or name does not say which row is meant. It is left out of the lookup, and those sites are found by their ID only.

The refresh log says how the file was read. For the sample export:

```
  read the site export (utf-16, tab-separated): 119 rows, 116 with tags; matched 119 by id, 119 by url, 119 by name
```

When rows disagree, the line ends with a count: `(2 URL(s) or name(s) shared by rows with different tags are not used)`.

**The list of sites.** A site that is in the file but that the API did not return is still shown, with its name, address and tags and no numbers. The Missing data tab lists it as "In the site export only". The usual reasons are that the API user has no access to the site, or that the site was deleted in Siteimprove after the export was made.

**A page count,** as a fallback. When the API gives no usable page count for a site, "Pages crawled in last scan" from the file is used. A cell that is not a whole number of 0 or more is left out, never read as a count.

The fetch takes nothing from `data/site-tags-checked.json`; only the reminder reads it.

Two guards stop a refresh rather than publish something misleading:

| Message in the refresh log | Meaning |
| --- | --- |
| `… does not look like the per-site inventory export` | The committed file has no site columns at all. It is the wrong report. Import a proper export. |
| `… does not match this Siteimprove account: none of its N sites were returned by the API.` | The file belongs to another account. Most often it is still the template's sample file: do [step 6 of the setup](setup.md#6-commit-your-site-export). |

To run without tags, delete `data/site-tags.csv`. Every site then appears under "Uncategorized". The environment variable `SITEIMPROVE_SITE_TAGS_CSV` points the fetch at another file.

## Tagging advice

- **Give every site one platform tag.** Sites without one land in "Uncategorized", which is a handy list of sites to tag.
- **Decide on one spelling per tag.** `Google Sites` and `Google-Sites` are two different tags. You can list both under one platform in the settings, but one spelling is easier.
- **Prefixes group families of tags.** If you tag sites `WP-Courses`, `WP-Labs` and so on, one `tagPrefixes` entry `"WP-"` covers them all, including ones created later.
- **Tag test and development sites** with a tag of their own and list it in `excludedTags`. They then stay out of every number.
- **Do not delete and re-create a site in Siteimprove to rename it.** A re-created site gets a new ID and its history on the dashboard starts over. Renaming or moving a site keeps the ID.
