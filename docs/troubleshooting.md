# Troubleshooting

Back to the [README](../README.md) · [All documentation](README.md)

This page starts from what you see and works back to the cause. For how the parts fit together, see [architecture.md](architecture.md).

- [Where to look first](#where-to-look-first)
- [The refresh failed](#the-refresh-failed)
- [The refresh did not run](#the-refresh-did-not-run)
- [The deploy failed](#the-deploy-failed)
- [The page will not open](#the-page-will-not-open)
- [Messages on the page](#messages-on-the-page)
- [The numbers are not what you expect](#the-numbers-are-not-what-you-expect)
- [Tags and platforms](#tags-and-platforms)
- [On your own computer](#on-your-own-computer)
- [Starting over](#starting-over)
- [Asking for help](#asking-for-help)

## Where to look first

1. Open the repository's **Actions** tab. A red mark shows which workflow failed and when.
2. Open the failed run, then the failed step. The last lines of its log say what went wrong, in words.
3. Look at the newest commits on `main`. "Refresh Siteimprove progress snapshot" is a refresh that worked. "Record failed Siteimprove refresh" is one that did not.

A failed refresh never damages the dashboard. It keeps showing the last good data, and both pages say "The latest refresh failed."

To try again, use **Run workflow** on the workflow's page. For the deploy, always start a new run this way; see [below](#the-deploy-failed) for why "Re-run jobs" does not work there.

## The refresh failed

The workflow is **Refresh Siteimprove data**. Find the message in the failed step.

### In the step "Check the settings file"

| Message | Cause | What to do |
| --- | --- | --- |
| `Settings problem: … has settings that cannot be used:` and a list | A value in `dashboard.config.json` is not allowed. Every problem is listed. | Fix each line. Run `python3 scripts/dashboard_config.py` before you push. [configuration.md](configuration.md) |
| `Settings problem: … is not valid JSON (line N, column N)` | A missing comma, quote or bracket. | Look at that line and the one before it. |

### In the step "Collect and validate complete observation"

| Message | Cause | What to do |
| --- | --- | --- |
| `Missing required env var: SITEIMPROVE_EMAIL` (or `SITEIMPROVE_API_KEY`) | The secret does not exist, is empty, or was created as an *environment* secret or in another repository. | Add it under **Settings → Secrets and variables → Actions → Repository secrets**. [setup.md](setup.md#5-add-the-secrets) |
| `Auth check failed: 401 Unauthorized` | The API username or the key is wrong, or the key was deleted in Siteimprove. | Try the pair with `python3 scripts/fetch_siteimprove.py --check`, then store the working values again. A secret cannot be read back, only replaced. |
| `Auth check failed: 403 Forbidden` | Siteimprove knows the user and refuses it access to the API. | Ask your Siteimprove administrator. |
| `… does not match this Siteimprove account: none of its N sites were returned by the API.` | `data/site-tags.csv` is still the template's sample export, or an export from another account. | Import your own export: [setup.md](setup.md#6-commit-your-site-export). To run without tags, delete the file. |
| `… does not look like the per-site inventory export (headers found: …)` | The committed file is another Siteimprove report, for example the summary of tags. | Export the site list from **Settings → Sites** and import it with `scripts/update_site_tags.py`. [site-tags.md](site-tags.md) |
| `Collection incomplete: N site(s) failed; last-good snapshot preserved` | One or more sites could not be collected, even after five attempts each. | Scroll up to the lines that start with `! skipping site`. Each names the site and the error: see the next table. |
| `Collection returned no sites; last-good snapshot preserved` | The API user sees no sites. | Check the user's access in Siteimprove. `--check` shows the count. |
| `ListDidNotAddUp: Siteimprove list /sites did not add up: …` | The list of sites arrived incomplete, twice in a row. The rest of the message says how: a page came back empty, the totals changed between pages, or the number of sites received differs from the total Siteimprove stated. Publishing it would drop sites from the dashboard, so the run stops. | Run again. `python3 scripts/fetch_siteimprove.py --check` reads the same list and writes nothing. If it fails every time, report it to Siteimprove with the message. [architecture.md](architecture.md#lists-are-read-whole-or-not-at-all) |
| `ValueError: No compatible target percentages in snapshot` | Not one site has a site target percentage. The dashboard's score *is* that percentage. | Set up the site target for your sites in Siteimprove, wait for the next scans, and run the refresh again. |
| `ValueError: Expected an unambiguous site URL: …` | A site that is only in the export has no site ID, and its address cannot serve as its identity: it is empty, has a query string or a user name, or is not a web address. | Correct or remove that row in Siteimprove, export again and import. |
| `ValueError: Ambiguous duplicate site identity: …` | Two rows describe the same site. | As above: look for the duplicate in the export. |
| `ValueError: Refusing to add sample data to a history that holds real observations` | A collection from the stand-in API met real history. This cannot happen in the workflow unless `SITEIMPROVE_API_ROOT` was pointed at a local address. | Remove that variable. |

**The `! skipping site` lines** look like this:

```
  ! skipping site 1234567890 (Department of History): ReadTimeout on /v2/sites/1234567890/a11y/issue_kinds/confirmed/issues
```

| Error in the line | Cause | What to do |
| --- | --- | --- |
| `ReadTimeout`, `ConnectTimeout` | Siteimprove took longer than the limit to answer, five times. Very large sites do. | Raise the `SITEIMPROVE_TIMEOUT` repository variable (seconds, default 300), and run again. |
| `HTTPError 429` | Too many requests at once. | Lower the `SITEIMPROVE_MAX_WORKERS` variable (default 8) to 4 or 2. The refresh takes longer. |
| `HTTPError 500`, `502`, `503`, `504` | Trouble on Siteimprove's side. | Run again later. If one site fails every night, report it to Siteimprove with the address in the line. |
| `ConnectionError`, `ChunkedEncodingError` | The connection dropped. | Run again. |
| `HTTPError 401` in the middle of a run | The key stopped working during the run. | Check the key. |
| `ListDidNotAddUp: Siteimprove list … did not add up: …` | The site's list of failing checks, or of PDFs, arrived incomplete twice in a row: for example `page 2 of 3 came back empty` or `4 items received, total_items is 5`. | Run again. A scan that finishes on that site while the refresh reads it is the usual cause. If one site fails every night, report it to Siteimprove with the address in the line. |
| `ValueError: …` | Siteimprove returned something the fetch does not understand. The message says what, for example `Malformed Siteimprove issue: missing or invalid occurrence count` (or `page count`): a failing check without a usable count of occurrences or of pages, which is never read as zero. | Run the **Siteimprove API diagnostic** workflow with that site ID and read the raw answer. |

Lines that say `retry 2 after 10s (503)` are normal. They only matter when the fifth attempt fails too.

A line that starts with `reading a list again:` is normal too. A list changed while it was being read, most often because a scan finished, and it is read once more from the start. It matters only when the second read fails as well.

Lines such as `issues fetch failed: 404`, `PDF data unavailable: HTTP 403`, `crawl status unavailable: HTTP 400` and `passed checks unavailable` are also normal: that list does not exist for that site. The site is collected, and the number shows as "—" on the dashboard.

`passed checks unreadable (a row without a check or a count); no points for site …` means that Siteimprove's list of passed checks for that site had a row the fetch could not use. The site is collected. It has no "points you can gain" until a later refresh reads the list in full: [points.md](points.md#which-checks-get-points).

### In the step "Publish observation or failed-attempt status"

| Message | Cause | What to do |
| --- | --- | --- |
| `Publication attempt N rejected; replaying onto latest main.` followed by Git's reason, and at the end `Publication failed after five attempts; no successful refresh may be claimed` | The push to `main` was refused five times. The usual reason is a branch protection rule or ruleset that requires pull requests. Git's message names the rule. | Let GitHub Actions bypass the rule, or do not require pull requests on `main`. [setup.md](setup.md#if-your-default-branch-is-not-main) |
| `ValueError: Cannot publish incomplete collection/history` | The collection step said it worked but left no observation. | Read the collection step's log. Please report this: it should not happen. |
| `ValueError: History identity conflict: …` | An observation with the same name and other content is already on `main`. | Someone edited or replaced a file in `data/history/`. Restore it from Git history. Observations must never be edited. |

One attempt that is rejected and then succeeds is nothing to worry about: someone pushed to `main` while the refresh was running.

### In the step "Publish encrypted dashboard and refresh status"

This step starts the deploy. It fails when the deploy workflow is disabled, was renamed (the step asks for `pages.yml` by name), or lost its `workflow_dispatch` trigger. Enable or restore it, then run the deploy by hand. The data is already on `main`.

## The refresh did not run

- **The workflow is disabled.** Open **Actions → Refresh Siteimprove data**. If GitHub shows a notice that the workflow is disabled, choose **Enable workflow**. You may have disabled it yourself during [setup](setup.md#1-create-your-repository), and in a fork GitHub keeps workflows off until you enable them.
- **The default branch is not `main`.** Scheduled runs start from the default branch, and every job here does nothing unless the branch is `main`. A run that finishes in a few seconds with the job skipped is this. [setup.md](setup.md#if-your-default-branch-is-not-main)
- **It is only late.** GitHub starts scheduled runs when it has capacity. Delays of a quarter of an hour are common, and at busy times a run can be dropped. The dashboard says "Data is overdue" only after 30 hours, so one missed night shows as that warning the next day. Run the workflow by hand.
- **Actions are switched off** for the repository or the organisation: **Settings → Actions → General**.

## The deploy failed

The workflow is **Deploy static site to GitHub Pages**.

| Step | Message | What to do |
| --- | --- | --- |
| Check the settings file | `Settings problem: …` | Fix `dashboard.config.json`. Nothing is published until it is valid. |
| Setup Pages | A message that asks you to verify that Pages is enabled | **Settings → Pages → Build and deployment → Source** must be **GitHub Actions**. [setup.md](setup.md#7-turn-on-github-pages) |
| Build site | `DASHBOARD_PASSWORD is not set.` | Add the repository secret. [setup.md](setup.md#5-add-the-secrets) |
| Build site | `Missing required publication data: …` | A file is missing from `data/` on `main`. Run the refresh. For a repository that should show sample data, rebuild it: [sample-data.md](sample-data.md#rebuilding-the-sample-data). |
| Deploy to GitHub Pages (all three tries) | `No artifacts named "github-pages" were found` | GitHub was slow to list the upload. Start a **new** run with **Run workflow**. |
| Deploy to GitHub Pages | A message about more than one artifact with the same name | The run was started with "Re-run jobs", which uploads a second copy. Start a new run with **Run workflow** instead. |
| Deploy to GitHub Pages | A message that the branch is not allowed to deploy to the `github-pages` environment | **Settings → Environments → github-pages → Deployment branches** must allow `main`. This happens after a default branch was renamed. |

A yellow warning on the first or second "Deploy to GitHub Pages" step, with a green run, is the retry doing its job.

## The page will not open

| What you see | Cause | What to do |
| --- | --- | --- |
| GitHub's "404: There isn't a GitHub Pages site here" | No deploy has finished yet, or Pages is not turned on. | Run the deploy and wait for it to turn green. The address is on the run's summary. |
| A GitHub sign-in page, or a 404 for some people only | The site is published privately (GitHub Enterprise Cloud). Only people who can read the repository can open it. | Give them access to the repository, or change the visibility under **Settings → Pages**. |
| `Unable to load encrypted dashboard: HTTP 404` under the password field | The page is there but the data is not. | Run the deploy again. If you are looking at a copy on another web server: only GitHub Pages gets the encrypted files, and the page does not read plain data anywhere but on `localhost`. |
| `Unable to load dashboard.config.json: …` | The settings file is missing next to `index.html`, or is not valid JSON. | On GitHub Pages the deploy checks this first, so it means a hand-made copy. Copy `dashboard.config.json` too. |
| `Incorrect password. Try again.` | The password is not the one the data was encrypted with. | See the next paragraph. |
| `Still loading. The dashboard unlocks as soon as it is ready.` | **Unlock** was chosen before the page had finished loading. | Wait. The page unlocks by itself with what was typed. |
| Choosing **Unlock** reloads the page and nothing else happens; the address now ends in `?` | The page's scripts did not load, so nothing handled the form. Nothing that was typed left the browser or reached the address. | Reload without the cache: Cmd+Shift+R on a Mac, Ctrl+Shift+R elsewhere. Check that nothing blocks scripts for the address. |
| Only one of the two pages opens | A hand-made copy without `progress.html`, or a deploy from before the page was added. | Run the deploy. |

**The password.** The data is encrypted with the value the `DASHBOARD_PASSWORD` secret had *when the deploy ran*. After you change the secret, the old password keeps working until the next deploy, and then stops. Nobody can read the secret back. If the password is lost, set a new one and run the deploy. Capital letters and spaces at the ends count.

A page that is already open keeps showing the data it has loaded. When it needs another file after the password changed, it says "The password no longer opens this data. Reload the page and enter the dashboard's current password". After the reload it asks for the new password. An ordinary deploy, with the password unchanged, does not disturb a page that is open.

## Messages on the page

| Message | Meaning | What to do |
| --- | --- | --- |
| "This is sample data." | The data files still hold the template's made-up sites. | Run the first refresh: [setup.md](setup.md#8-run-the-first-refresh). |
| "The latest refresh failed. Showing the last successful observation…" | The newest refresh attempt did not complete. The numbers are from the last one that did. | [The refresh failed](#the-refresh-failed) |
| "Data is overdue: the last successful observation is more than 30 hours old." | No refresh has succeeded for more than a day, and none has recorded a failure. | [The refresh did not run](#the-refresh-did-not-run), or the push was refused: look at the latest run. |
| "Change over time … Changes appear once two reliable snapshots exist." | There is only one observation, or only one in which any site has a confirmed score. | Wait for tomorrow's refresh. |
| "No sites have reliable data on both dates yet." | No site in view has a confirmed score on both dates. | Clear the platform, label and search filters. If it stays, look at the Missing data tab. |
| "Progress history is unavailable: …" | The history could not be read, on either page. "HTTP 404" means the index is missing from the published data. "requires a browser with gzip decompression support" means an old browser: Firefox and Safari gained this in 2023. | Run the deploy. Update the browser. |
| "The password no longer opens this data. Reload the page and enter the dashboard's current password", after "Failed to load data:" or "Progress history is unavailable:" | The dashboard's password was changed while this page was open. | Reload the page and type the new password. |
| "No snapshots have been saved yet. The first refresh saves the first one." | Progress over time found an empty history, or every observation is older than `trackingStart`. | Run the refresh. Check [`trackingStart`](configuration.md#trackingstart). |
| "Only one snapshot has been saved so far … Progress over time needs two" | The history holds one day. The dates and filters stay hidden until there is a second. | Wait for the next nightly refresh. |
| Other messages on Progress over time | | [progress.md](progress.md#messages-on-the-page) |
| "Page counts are not available for these sites", or "—" in a card on the Overview | None of the sites in view has that count. A total covers the sites that have the number and is never filled in with zero. | Open the Missing data tab for the reason. |
| "No scores were collected in the latest pull." | Sites were collected, but none has a score. | The site target is not set up in Siteimprove, or every scan failed. See the Missing data tab. |
| "Site lists start after the next data refresh." | `rules.json` has no list of sites per check. | Only for data files written by hand or by another tool. A refresh fixes it. |
| "Failed to load data: …" | `sites.json` could not be read after the password was accepted. | Run the deploy again. |
| "N sites have missing data, left out of these totals." | Some sites in view lack a number. | Open the Missing data tab. Each reason comes with advice. |

## The numbers are not what you expect

**There are fewer sites than in Siteimprove.** Check these in order:

1. **The Last check filter.** Every tab opens on sites whose last check worked. Sites that were never scanned, failed, are being scanned now or were not scanned recently are left out until you set **More filters → Last check** to **All**. The number on the **All sites** tab is the number of sites in view.
2. **Hidden tags.** Sites with one of the [`excludedTags`](configuration.md#excludedtags) never appear. A note at the bottom of **More filters** says how many are hidden.
3. **Sign-in pages** that Siteimprove lists as sites are dropped: [`ignoredHosts`](configuration.md#ignoredhosts).
4. **The API user cannot see the site.** If the site is in your export, it is on the Missing data tab as "In the site export only". If it is not in the export either, refresh the export.

**A site shows "No score yet".** Siteimprove has not worked out a site target for it. In Siteimprove the site then shows a target of 0. New sites get one after their first complete scan. In an account with 50 or more scored sites the dashboard estimates the score meanwhile and marks it "(estimated)".

**A score is marked "(estimated)".** As above. An estimate is never counted as ready for manual testing and never enters the change strip. It is replaced by the real score as soon as Siteimprove has one.

**A number is "—".** It is not available, which is different from zero. The Missing data tab says why for each site. For PDFs and spelling, "—" on every site means your account does not have that Siteimprove module.

**"Issues" is lower than in Siteimprove.** The dashboard counts the issue types of the site target (Level A, AA and ARIA) unless you change the Issue type filter, and it never counts Level AAA. It also counts only sites in view.

**"Pages with issues" looks low.** It is the largest number of pages that any one check fails on, per site. The API does not say how many different pages have at least one issue. [data-format.md](data-format.md#a-site-row)

**The numbers differ from Siteimprove by a little.** The dashboard shows what the API returned at the time in the page's first line. Siteimprove's own pages move on with every scan.

**The change strip counts fewer "matched sites" than the site list has.** A site is matched only if it has a confirmed score from a working scan on both dates. New, removed, estimated and failed sites are left out on purpose. [architecture.md](architecture.md#the-saved-history)

**Progress over time counts one more site as ready than the live snapshot, or the two disagree about last month.** They count differently on purpose: [progress.md](progress.md#why-a-number-differs-from-the-live-snapshot).

**The change strip compares with the wrong date.** It uses the newest observation on or before the same day a month earlier, and the first observation until the history is that long. [`trackingStart`](configuration.md#trackingstart) moves the start.

**An observation has the wrong date.** Dates follow the [`timezone`](configuration.md#timezone) setting. With the default, UTC, a refresh at 9 p.m. in Detroit is dated the next day.

**"Points you can gain" does not match Siteimprove.** [points.md](points.md#if-it-does-not-match)

**"Open in Siteimprove" goes nowhere useful.** You need a Siteimprove login that can see the site. If the link opens the wrong Siteimprove address for your account, set [`siteimproveAppUrl`](configuration.md#siteimproveappurl). The links are off while the dashboard shows sample data.

**A site is counted under the wrong platform, or twice.** A site has exactly one platform: the first entry of `platforms` that matches one of its tags. Change the order, or the tags.

## Tags and platforms

| What you see | Cause | What to do |
| --- | --- | --- |
| Many sites under "Uncategorized" | Their tags match no entry of `platforms`. | Run `python3 scripts/update_site_tags.py data/site-tags.csv --tags`: it lists every tag and what the settings make of it. Then add tags or prefixes to `platforms`. [site-tags.md](site-tags.md#listing-the-tags) |
| Every site is "Uncategorized" and the Labels filter is empty | There is no `data/site-tags.csv`, or none of its rows matches by ID, address or name. | Import your export. |
| A new site has no tags | The export is older than the site. | Export and import again. The reminder issue exists for this. |
| A site has no tags, and another site with the same name has some | The export lists this site without tags. A site takes its tags from its own row and never from a namesake. | Tag the site in Siteimprove, then export and import again. |
| The refresh log says `… URL(s) or name(s) shared by rows with different tags are not used` | Two rows of the export have the same address or the same name and different tags, so that address or name cannot say which row a site belongs to. Sites are still found by their ID. | Nothing, as long as every site is in the export. A site that is missing from the export and shares its name with another stays untagged until the next export. |
| A tag changed in Siteimprove and the dashboard still shows the old one | Tags come only from the committed export. | Export and import again. |
| A "Refresh site-tags.csv" issue keeps opening | The last import is older than the limit. | Import a fresh export and merge the pull request; the issue closes itself. If nothing changed in Siteimprove, the pull request only records the check, and merging it is what counts. To change the limit: [site-tags.md](site-tags.md#the-reminder). |
| The import script stops | It explains why. | [site-tags.md](site-tags.md#when-the-script-stops) |

## On your own computer

| What you see | Cause | What to do |
| --- | --- | --- |
| `ModuleNotFoundError: No module named 'requests'` | The pipeline's one dependency is not installed in this Python. | `pip install -r scripts/requirements.txt`, in the virtual environment you use. |
| `ModuleNotFoundError: No module named 'cryptography'` | Needed only for the encrypted build and for one test file. | `pip install cryptography` |
| `ModuleNotFoundError: No module named 'support'` | A test file was run by its dotted name. | Use `python3 -m unittest discover -s tests -p "test_*.py"`. [development.md](development.md#running-the-tests) |
| The page is blank, or the browser console shows blocked requests | `index.html` was opened as a file. Browsers do not let a page read data files that way. | Serve the folder: `python3 -m http.server 8000 --bind 127.0.0.1`, then open `http://localhost:8000/`. |
| The local page asks for a password | The folder being served has a `data/sites.enc.json`, usually from running `scripts/encrypt_data.py` without naming an output folder. | Delete `data/*.enc.json` and `data/history/*.enc.json`. Git ignores them, so `git status` will not show them. |
| The browser console shows one `404` for `data/sites.enc.json` | Expected. The page first asks for the encrypted data, to find out whether it is a published copy. On your own computer that file is not there, and the page goes on to the plain files. | Nothing. |
| An edit to a script or style does not show | The browser cached the old file. | Reload without the cache: Cmd+Shift+R on a Mac, Ctrl+Shift+R elsewhere. |
| `… holds real data. Sample data would replace it; use --out …` | `make_sample_data.py` refuses to overwrite real data. | Write the sample data elsewhere: `--out .try/site/data`. |
| `… holds real data, and a collection from the stand-in API would replace it.` | The fetch refuses the same thing. | Set `SITEIMPROVE_OUTPUT_DIR` to a scratch folder. [sample-data.md](sample-data.md#running-the-pipeline-against-the-stand-in-api) |
| `Address already in use`, from the local web server or the stand-in API | Another program, or an earlier run of the same one, uses the port. | Stop it, or use another port: another number in the `http.server` command, `--port` for the stand-in API. |
| Tests are reported as skipped | Node.js is not installed (three comparisons with the page's code need it), or there is no `data/sites.json`. | Install Node.js 22 or newer. Skipped is not failed. |
| `git pull` reports conflicts in `data/` | You committed data files from your computer while the nightly refresh committed newer ones. | Take GitHub's version of everything in `data/`. In a merge that is `git checkout --theirs -- data`, then `git add data` and `git commit`. Afterwards, leave the data files to the refresh. |

## Starting over

**To go back to the last good data,** do nothing. A failed refresh leaves it in place.

**To throw away the history and begin again** (for example after the first weeks were collected with the wrong tags), set [`trackingStart`](configuration.md#trackingstart) to the day the data became right. The earlier observations stay in the archive and are ignored. This is better than deleting files.

**To remove observations for good,** which is rarely needed, delete the files from `data/history/` and rebuild the index in the same commit, so that the page is never told about a file that is gone:

```bash
python3 -c "import sys; sys.path.insert(0, 'scripts'); from pathlib import Path; import progress_history; progress_history.rebuild_index(Path('data/history'))"
```

Pull first, so that you delete from the newest history.

**To go back to the sample data,** in a repository you only use for trying things out: delete `data/sites.json`, `data/rules.json`, `data/refresh-status.json` and `data/history/`, then run `python3 scripts/make_sample_data.py` and commit. The generator refuses while real data is there, which is why the files have to go first. It also replaces `data/site-tags.csv` with the sample export.

## Asking for help

When you ask a colleague or open an issue, include:

- which workflow and which step failed, and the last twenty lines of that step's log;
- the output of `python3 scripts/dashboard_config.py`;
- what you changed last.

Leave out the API key and the password. They are never printed by the scripts, but check anything you paste. Logs of the refresh and the diagnostic contain your sites' names and addresses.
