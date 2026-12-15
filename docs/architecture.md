# How it works

Back to the [README](../README.md) · [All documentation](README.md)

This page describes the parts of the dashboard, how data moves through them, and the rules they keep. Read it before you change the pipeline, or when you need to know exactly what is published and to whom.

- [The parts](#the-parts)
- [Rules the parts keep](#rules-the-parts-keep)
- [The nightly refresh, step by step](#the-nightly-refresh-step-by-step)
- [The saved history](#the-saved-history)
- [The deploy](#the-deploy)
- [Publishing and the password](#publishing-and-the-password)
- [The page](#the-page)
- [What happens when something fails](#what-happens-when-something-fails)
- [Workflows, permissions and secrets](#workflows-permissions-and-secrets)
- [Why it is built this way](#why-it-is-built-this-way)

## The parts

```
                        ┌──────────────────────────── GitHub Actions ───────────────────────────┐
 Siteimprove API ──────►│ fetch_siteimprove.py ─► progress_history.py ─► publish_progress.py    │
                        │        ▲                                              │               │
 data/site-tags.csv ────┼────────┘                                              ▼               │
 (a Siteimprove export, │                                         one commit on main: data/     │
  committed by hand     │                                                       │               │
  with a script)        │                                                       ▼               │
                        │                              encrypt_data.py ─► GitHub Pages          │
                        └───────────────────────────────────────────────────────┼───────────────┘
                                                                                ▼
                                             the visitor's browser: password ─► decrypt ─► dashboard
```

| Part | What it is | Where |
| --- | --- | --- |
| The settings | One JSON file with everything specific to a unit. | [`dashboard.config.json`](../dashboard.config.json), [configuration.md](configuration.md) |
| The site export | Tags and the site list, from the Siteimprove interface. | `data/site-tags.csv`, [site-tags.md](site-tags.md) |
| The fetch | Asks the Siteimprove API about every site and writes the latest snapshot. | [`scripts/fetch_siteimprove.py`](../scripts/fetch_siteimprove.py) |
| The archiver | Saves each snapshot as one small dated observation. | [`scripts/progress_history.py`](../scripts/progress_history.py) |
| The publisher | Commits a collection, or the fact that one failed, to `main`. | [`scripts/publish_progress.py`](../scripts/publish_progress.py) |
| The encryptor | Makes password-protected copies of the data for the published page. | [`scripts/encrypt_data.py`](../scripts/encrypt_data.py) |
| The page | Plain HTML, CSS and JavaScript. No framework and no build step. | [`index.html`](../index.html), [`assets/`](../assets/README.md) |
| The data | The latest snapshot and the history, as files in the repository. | [`data/`](../data/README.md), [data-format.md](data-format.md) |

There is no server and no database. The repository is the database: every night's data is a commit.

## Rules the parts keep

These rules explain most of the code. A change that breaks one of them is almost certainly a mistake.

1. **Missing is never zero.** When Siteimprove cannot give a number (a site never scanned, a module not licensed, a list that fails to load), the pipeline records "not available", and the page shows "—". A zero on the dashboard always means that Siteimprove reported zero.
2. **A refresh is all or nothing.** The collection is written to a scratch folder. It reaches `main` only if every site was collected. If anything fails, the last good data stays exactly as it was and only the failed attempt is recorded.
3. **Observations are never edited.** Each saved observation is named by its collection time and a digest of its content. Later runs add files; they never change one.
4. **Tags are never guessed.** A site's tags are exactly what the export says. Nothing is inferred from a name or an address.
5. **Private data stays out.** The names of Siteimprove users never reach the repository. What is published is encrypted. No password or key is stored in any file.
6. **Sample data and real data never mix.** [sample-data.md](sample-data.md#how-sample-data-and-real-data-are-kept-apart) has the details.
7. **Only confirmed numbers are compared.** An estimated score, or a score from a failed scan, is shown but never counts as "ready" and never enters a comparison between two dates.

## The nightly refresh, step by step

The workflow is [`.github/workflows/fetch-siteimprove.yml`](../.github/workflows/fetch-siteimprove.yml). It runs every night and whenever someone chooses **Run workflow**. Only one refresh runs at a time; a second one waits.

### 1. Check the settings

`python scripts/dashboard_config.py`. A broken settings file stops the run here.

### 2. Collect

`python scripts/fetch_siteimprove.py`, with the output folder set to a scratch folder on the runner.

1. **Sign in.** `GET /ping/account` with HTTP Basic authentication. A wrong user name or key stops the run with "Auth check failed".
2. **List the sites.** `GET /sites`, page by page.
3. **Read the export.** `data/site-tags.csv` is loaded twice: once for the tags, once as the list of sites. If not one site in the file was returned by the API, the run stops, because the file belongs to another account.
4. **Leave out sign-in pages.** Rows whose address is a login page are dropped ([`ignoredHosts`](configuration.md#ignoredhosts)).
5. **Ask about each site,** eight sites at a time (`SITEIMPROVE_MAX_WORKERS`):

   | Request | Gives | If it is not available |
   | --- | --- | --- |
   | `/sites/{id}/a11y/overview/site_target/overview` | Score, target score, target percentage | The site has no score; the error is noted on its row. |
   | `/sites/{id}/a11y/issue_kinds/confirmed/issues` | Each failing check with its occurrences and pages | Issue counts are "not available". |
   | `/sites/{id}/a11y/issue_kinds/passed/issues` | How often each check passed, for "points you can gain" | The site gets no points. Nothing else changes. |
   | `/sites/{id}` | Extra details, kept for reference | Ignored. |
   | `/sites/{id}/a11y/validation/pdfs` | The PDFs found, with their issues | PDF counts are "not available". |
   | `/sites/{id}/quality_assurance/spelling/misspellings`, `…/potential_misspellings`, `…/pages` | Three spelling totals | That total is "not available". |
   | `/sites/{id}/content/crawl` | When the site was last scanned, and whether a scan is running | The scan status is "no status". |

   "Not available" here means the API answered 400, 403 or 404 for that site: never scanned, module not licensed, or no such list. That is normal and does not fail the run.

6. **Try again when Siteimprove is busy.** A "429 Too Many Requests", a 5xx answer, a timeout or a dropped connection is retried, up to five attempts in all, waiting 5, 10, 15 and 20 seconds between them. Each answer may take up to 300 seconds (`SITEIMPROVE_TIMEOUT`).
7. **Stop if any site failed.** A site that still fails after the retries is named in the log (`! skipping site …`), the others are finished, and then the run stops with "Collection incomplete". Nothing is written.
8. **Add the sites that are only in the export,** with their tags and no numbers.
9. **Fill in missing targets.** For a site with a score but no target yet, see [estimated targets](#estimated-targets) below.
10. **Work out the points** each failing check is worth on each site ([points.md](points.md)), and roll the checks up across sites.
11. **Write `rules.json`, then `sites.json`,** each to a temporary file that is renamed into place, both with the same `generated_at` time.

The fetch only ever sends `GET` requests. It never asks Siteimprove to scan anything and never changes anything in your account.

#### Estimated targets

Siteimprove reports a target score and target percentage of 0 for a site whose target it has not worked out yet, even though the site's overall score is real. Showing 0% would be wrong.

When at least 50 sites have a real target, the pipeline estimates the missing one: it takes the 50 sites with the closest overall score and uses the median of their target percentages. The row is flagged `target_estimated`, and the page shows "(estimated)". An estimated score is never counted as ready and never compared between dates.

When there are fewer than 50 sites to compare with, nothing is estimated. The target percentage is left empty, the row is flagged `target_pending`, and the page shows "No score yet".

### 3. Archive

`python scripts/progress_history.py --data-dir <scratch folder>` turns the snapshot into one observation: [The saved history](#the-saved-history).

### 4. Publish

`python scripts/publish_progress.py --collection <scratch folder> [--success]`. This step runs whether or not the collection worked.

- It makes a temporary checkout of the newest `main`, so the workflow's own checkout does not matter.
- **After a successful collection** it copies `sites.json` and `rules.json`, adds the new observation to `data/history/`, rebuilds the history index, writes `refresh-status.json` and commits: "Refresh Siteimprove progress snapshot".
- **After a failed collection** it writes only `refresh-status.json` and commits: "Record failed Siteimprove refresh". Every other file stays as it was.
- The commit is pushed as `github-actions[bot]`. If someone else pushed to `main` in the meantime the push is rejected, and the whole step is done again on top of the new `main`, up to five times.
- The first real collection also deletes the template's sample observations.

### 5. Start the deploy

A commit made with the workflow's own token does not start other workflows. So the last step starts the deploy itself: `gh workflow run pages.yml --ref main`.

## The saved history

Every successful refresh leaves one file in `data/history/`, for example `20261215T072100Z-cb9915378f30f3d3.json.gz`: the collection time in UTC, then the first 16 characters of a digest of the content.

An observation is much smaller than the snapshot it comes from. For each visible site it keeps only what a comparison needs: the score, the pages, the issue counts per level, the PDF counts, the occurrences of each check, and for each of these whether it can be trusted. Sites with an excluded tag and sign-in pages are left out. [data-format.md](data-format.md#history-observations) lists every field.

`data/history/index.json` lists the observations with their dates and a few totals. The page reads the index first and then downloads only the two observations it compares.

**What the page compares.** The change strip on the Overview takes the newest observation and the one from a month earlier (or the first one, until the history is a month long). Observations from before [`trackingStart`](configuration.md#trackingstart) are ignored. A site counts only if it is *eligible* on both dates: Siteimprove confirmed its score (not an estimate), its score and its issue list both loaded, and its last scan worked. A scan that is merely old still counts. Sites that were added, removed or not eligible on either date are left out, so the change is always measured on the same set of sites. The comparison follows the Platform, Labels and Search filters, and no others. [`assets/progress-core.js`](../assets/progress-core.js) holds these rules and [`tests/progress-core.test.js`](../tests/progress-core.test.js) pins them down.

**Dates.** An observation's date is its collection time in the [`timezone`](configuration.md#timezone) setting. Two refreshes on one day are both kept; the page uses the later one.

**Size.** Observations are kept indefinitely. Each takes roughly 120 bytes per site, so a year of nightly observations of 500 sites is about 20 MB. The archiver prints the total after every run and warns above 500 MiB. Because every night also rewrites `sites.json` and `rules.json`, the repository's Git history grows too; for a few hundred sites that is not a concern for years.

## The deploy

The workflow is [`.github/workflows/pages.yml`](../.github/workflows/pages.yml). It runs on every push to `main`, when the refresh starts it, and by hand.

1. Check the settings file.
2. Build the folder to publish, `_site/`:

   ```
   _site/
     index.html  favicon.svg  humans.txt  dashboard.config.json
     assets/                      the scripts and styles (not assets/README.md)
     data/
       sites.enc.json  rules.enc.json  refresh-status.enc.json
       history/index.enc.json
       history/<one .enc.json per observation>
   ```

3. Upload it and deploy it to GitHub Pages.

The deploy step is tried up to three times, after 10 seconds, one more minute and two more minutes, because GitHub sometimes needs a while to list a fresh upload. Only the deploy is repeated, never the upload.

**Do not use "Re-run jobs" on a failed deploy.** A re-run uploads a second artifact with the same name, and the deploy then stops because it finds two. Start a new run with **Run workflow** instead.

## Publishing and the password

### What is published, and what is not

| Published on GitHub Pages | Not published |
| --- | --- |
| The page: `index.html`, `assets/`, `favicon.svg`, `humans.txt` | The plain data files in `data/` |
| The settings file, `dashboard.config.json`, as it is | `data/site-tags.csv` |
| Encrypted copies of the data | The scripts, the tests, the workflows and the documentation |

The page and the settings file can be read by anyone who has the dashboard's address. The data cannot be read without the password.

### How the encryption works

[`scripts/encrypt_data.py`](../scripts/encrypt_data.py) runs during the deploy with the `DASHBOARD_PASSWORD` secret.

- A key is derived from the password with PBKDF2-SHA256, 600,000 iterations, and a random 16-byte salt. One salt is used for all the files of a build, so the browser derives the key once.
- Each file is encrypted with AES-256-GCM under its own random 12-byte nonce.
- Each encrypted file is a small JSON document:

  ```json
  { "salt": "…", "iv": "…", "iterations": 600000, "ct": "…", "compression": "gzip" }
  ```

  `salt`, `iv` and `ct` (the ciphertext, with its authentication tag) are base64 text. `compression` is present only for history observations, which stay gzip-compressed inside the encryption.

In the browser, [`assets/dashboard.js`](../assets/dashboard.js) fetches `data/sites.enc.json`, asks for the password, derives the key with the Web Crypto API and tries to decrypt. AES-GCM detects a wrong key, so a wrong password gives "Incorrect password. Try again." and nothing else. The other files are fetched and decrypted when they are needed.

The password is kept in the browser's session storage, under the name `<slug>-dashboard-password`, so that reloading the page does not ask again. Closing the tab forgets it. It is never sent anywhere: the page only ever downloads files.

### What the password does and does not protect

It protects the published data from people who have the address but not the password. Be clear with your unit about the limits:

- **It is one shared password.** There are no accounts, no record of who looked, and no way to take access away from one person. Everyone who has the password can read everything and can keep a copy.
- **Changing the password protects future data only.** Copies made earlier stay readable with the old password.
- **The encrypted files can be downloaded by anyone, and guessed at offline** for as long as they like. The slow key derivation makes each guess expensive, but only a long password makes guessing hopeless. Use several unrelated words.
- **The repository holds the data in plain form.** Everyone who can read the repository can read all of it, without the password. Keep the repository private or internal, and remember that people with access to the repository's Actions can also read the run logs.
- **The settings file and the page's code are public** to anyone with the address. Keep nothing private in `dashboard.config.json`.
- **Sites hidden with `excludedTags` are still in the published data,** because the page does the hiding.

The page carries `<meta name="robots" content="noindex">`, which asks search engines not to list it.

If your organisation has GitHub Enterprise Cloud, publish the Pages site privately as well (**Settings → Pages**). Then only people who can read the repository can open the address at all, and the password becomes a second layer.

### Changing the password

Change the `DASHBOARD_PASSWORD` secret, then run **Actions → Deploy static site to GitHub Pages → Run workflow**. Visitors are asked for the new password the next time they open the page.

### On your own computer

When the page is opened from `localhost`, `127.0.0.1` or `[::1]` and there is no `data/sites.enc.json`, it reads the plain files in `data/` and asks for no password. That is what makes `python3 -m http.server` enough for development. On any other host name the page shows an error instead of falling back, so a published copy can never serve plain data by accident. [development.md](development.md#trying-the-password-screen) shows how to try the encrypted build locally.

## The page

`index.html` loads eleven small scripts, in an order that matters: each one uses only the ones before it. [`assets/README.md`](../assets/README.md) describes each.

When the page opens:

1. `config.js` fetches `dashboard.config.json`. The name, the deadline and the ready line are written into the page.
2. The password screen appears, unless the password is already in the session or the page runs on your own computer.
3. `sites.json` and `rules.json` are loaded. Sites with an excluded tag are removed, and each remaining site gets its platform.
4. Every tab is drawn from those rows and the current filters. Changing a filter redraws everything; there is no stored state besides the filters.
5. The change strip loads `history/index.json`, `refresh-status.json` and two observations.

The rules that matter (which sites count, what "ready" means, how two dates are compared, how a problem's share is worked out) are in `progress-core.js` and `problems-core.js`. Those two files touch neither the page nor the network, so the same code runs in the browser and in the tests.

## What happens when something fails

| What fails | What the run does | What the dashboard shows |
| --- | --- | --- |
| The settings file is broken | The refresh, the deploy and the tests stop at "Check the settings file". | The last published page. |
| The Siteimprove user name or key is wrong | The collection stops at once. The failed attempt is recorded. | Yesterday's data, and "The latest refresh failed" in the change strip. |
| One list is unavailable for one site (400, 403, 404) | The run continues. | "—" for that number on that site. |
| Siteimprove is busy (429, 5xx) or slow | The request is retried, up to five attempts. | Nothing, if a retry works. |
| A site still fails after the retries | The other sites are finished, then the run fails. Nothing is written but the failed attempt. | Yesterday's data, and "The latest refresh failed". |
| The site export does not match the account | The collection stops before asking about any site. | As above. |
| Another commit reaches `main` during publication | The publication is redone on top of it, up to five times. | Nothing. |
| The push to `main` is not allowed (branch protection) | The run fails after five attempts. | Yesterday's data, with no failure recorded. After 30 hours the change strip says "Data is overdue". |
| The deploy fails | The data is on `main` but not published. | The previous page. Start the deploy again by hand. |
| No refresh has run for 30 hours | | "Data is overdue" in the change strip. |

[troubleshooting.md](troubleshooting.md) turns this table around: it starts from what you see.

## Workflows, permissions and secrets

| Workflow | File | Runs | May | Secrets and variables |
| --- | --- | --- | --- | --- |
| Refresh Siteimprove data | `fetch-siteimprove.yml` | Nightly, by hand | Write to the repository, start workflows | `SITEIMPROVE_EMAIL`, `SITEIMPROVE_API_KEY`; variables `SITEIMPROVE_MAX_WORKERS`, `SITEIMPROVE_TIMEOUT` |
| Deploy static site to GitHub Pages | `pages.yml` | Push to `main`, by hand, started by the refresh | Read the repository, deploy Pages | `DASHBOARD_PASSWORD` |
| Site tags reminder | `site-tags-reminder.yml` | Mondays, when the export changes, by hand | Read the repository, open and close issues | Variables `SITE_TAGS_MAX_AGE_DAYS`, `SITE_TAGS_REMINDER_ASSIGNEES` |
| Siteimprove API diagnostic | `siteimprove-diagnostic.yml` | By hand | Read the repository | `SITEIMPROVE_EMAIL`, `SITEIMPROVE_API_KEY` |
| Tests | `tests.yml` | Pull requests, push to `main`, by hand | Read the repository | None |

The refresh, the deploy and the reminder do nothing on a branch other than `main`. The diagnostic and the tests run on whichever branch you start them from.

Each workflow asks for the smallest set of permissions it needs, and none uses a personal access token: the token GitHub gives each run is enough.

## Why it is built this way

- **Files in a repository instead of a database.** The data is small, changes once a day and has a natural history. Git gives storage, an audit trail and backups for nothing, and anyone can open a JSON file.
- **A static page instead of a server.** Nothing to run, patch or pay for. The cost is that access control has to happen in the browser, which is why the data is encrypted.
- **No build step and no dependencies in the page.** A unit should be able to keep this running for years without touching a package manager. The price is plain, sometimes long, JavaScript.
- **The export for tags.** The API does not return them. A committed file is the simplest thing that works, and the import script and the reminder remove most of the nuisance.
- **All or nothing.** A dashboard that silently shows half the sites is worse than one that shows yesterday's numbers and says so.
