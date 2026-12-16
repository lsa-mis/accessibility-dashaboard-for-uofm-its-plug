# Web Accessibility Data Dashboard

A dashboard of Siteimprove accessibility results for all of a unit's websites, with the small pipeline that keeps it current. Every night a GitHub Actions workflow reads the latest results from the Siteimprove API, adds the site tags from a Siteimprove export (a CSV file), saves a dated copy, and publishes two password-protected pages on GitHub Pages: the latest results, and how they have changed over time.

This repository is a template. It opens with made-up sample data, so you can see everything work before you connect it to anything. Making it yours takes one settings file, three repository secrets and one export from Siteimprove. [Set it up, step by step](#set-it-up-step-by-step) lists what you need and what to do.

![The Overview tab, showing the sample data](docs/images/overview.png)

## What the dashboard shows

The dashboard is two pages. Each links to the other at the top, and one password opens both.

### Live snapshot

The latest results, on `index.html`.

| Tab | What it answers |
| --- | --- |
| **Overview** | How many sites meet the goal, how many are close, how many days are left, what changed in the last month, and which problems are most common. |
| **Common problems** | Which accessibility problems come up most, who can fix each one (content editors, designers or web developers), on which sites, and how many points a site gains in Siteimprove by fixing it. Each problem has a training brief you can copy and a site list you can download. |
| **Ready for manual testing** | The sites whose score has reached your "ready" line, smallest first, with an export. |
| **All sites** | Every site with its score, pages, issue counts and last check; sortable, with a CSV export. Selecting a site opens its details. |
| **Missing data** | Sites that lack a number: never scanned, last scan failed, no score yet, or in the site export but not in the API. Each reason comes with what to do about it. |

Filters (platform, issue type, last check, labels, a name search) apply to every tab, and Ctrl+K or Cmd+K finds a site from anywhere. Every tab opens on the sites whose last check worked. To see the others too, which matters most on the Missing data tab, open **More filters** and set **Last check** to All.

A number the dashboard does not have is shown as "—". It is never shown as zero.

![The Common problems tab: who needs training, the problems by impact, and one problem in detail](docs/images/common-problems.png)

### Progress over time

Any two saved dates side by side, on `progress.html`, with the average score on every date between them.

| Tab | What it answers |
| --- | --- |
| **Overview** | In one sentence, what changed between the two dates. Then the sites ready for manual testing, the average score and the issues, each with where it started; how many sites crossed the ready line, in either direction; and the trend of the average score, as a chart and as a table. |
| **Areas** | The same figures for each part of your unit, taken from the site tags. Selecting an area lists its sites. |
| **Sites** | Every site on both dates: its score, its issues and its pages, then and now. One click shows the sites that improved, slipped, became ready or are no longer ready. With a CSV export. |
| **Issues** | How often each accessibility check failed on each date, and on how many sites. With a CSV export. |

The page opens on the last month. **Last week**, **Last 3 months** and **Since tracking began** are one click away, and a calendar picks any two saved dates. **Share or export** gives the comparison as a plain-language summary to copy, a CSV file, or a printout; each carries its dates, its filters and its caveats, so a number cannot travel without them.

This page needs two saved snapshots. The sample data has seventeen. Your own history starts with your first refresh and gains one snapshot a night, so the page works from the second day on. [docs/progress.md](docs/progress.md) explains how each number is counted.

![The Progress over time page: the comparison of two dates, the key numbers and the trend](docs/images/progress.png)

## How it works

```
 Siteimprove API ──┐
                   ├─► scripts/fetch_siteimprove.py ─► data/sites.json, data/rules.json
 data/site-tags.csv┘            │
 (export from Siteimprove)      ▼
                    scripts/progress_history.py ─► data/history/ (one dated file per night)
                                │
                                ▼
                    scripts/publish_progress.py ─► one commit on main
                                │
                                ▼
                    scripts/encrypt_data.py ─► GitHub Pages: index.html, progress.html,
                                               assets/ and encrypted copies of the data
                                │
                                ▼
                    Each page asks for the password and decrypts the data in the browser.
```

There is no server, no database and no build step: the pages are plain HTML, CSS and JavaScript, and the pipeline is a handful of Python scripts run by GitHub Actions. [docs/architecture.md](docs/architecture.md) describes each part.

## See it now, with the sample data

You need only Python 3 to look at the dashboard. From a copy of this repository:

```bash
python3 -m http.server 8000 --bind 127.0.0.1
```

Then open <http://127.0.0.1:8000/>. **Progress over time** is the second link at the top of the page. On your own computer the pages read the plain files in `data/` and ask for no password. The yellow notice says the data is made up; [docs/sample-data.md](docs/sample-data.md) describes the made-up account behind it and how to run the whole pipeline against a stand-in for the Siteimprove API.

## Set it up, step by step

You do this once. Allow about an hour, most of it waiting: for the person who holds Siteimprove administrator rights, and for the first refresh. The nine steps below are the whole setup. [docs/setup.md](docs/setup.md) has the same steps under the same numbers with more explanation, and [docs/troubleshooting.md](docs/troubleshooting.md) says what each error message means.

### What you need

| You need | Why, and where it is used |
| --- | --- |
| A Siteimprove account with the Accessibility product | The source of the data. |
| A Siteimprove **Account owner** or **Administrator**: you or a colleague | Only they can create an API key. Step 4. |
| Access to **Settings → Sites** in Siteimprove, and its **Export** button | Site tags are not in the API, so they come from this export. Steps 2 and 6. |
| A **private or internal** GitHub repository in which you are an administrator, with GitHub Actions allowed | You add secrets and turn on GitHub Pages in its settings. Publishing GitHub Pages from a private or internal repository needs a paid GitHub plan: Pro, Team or Enterprise. |
| A password that you make up for the dashboard | Everyone who views the dashboard types it. Step 5. |
| On your computer: Git, and Python 3.12 or newer | To check the settings file, try the API key and import the site export. |
| Optional: the [GitHub CLI](https://cli.github.com) (`gh`), signed in with `gh auth login` | The import script uses it to open a pull request, and you can add the secrets with it. |
| Optional: Node.js 22 or newer | Only to run the JavaScript tests. |

### The three secrets

Three values must never be written into a file in the repository. You store them in GitHub as *repository secrets*: GitHub keeps them encrypted, hands them only to the workflows, and never shows them again, not even to you.

| Name, typed exactly like this | What goes in it | Where you get it | What uses it |
| --- | --- | --- | --- |
| `SITEIMPROVE_EMAIL` | The **API username** of your Siteimprove API key. It is usually the email address of the Siteimprove user the key belongs to. | Siteimprove, step 4 | The nightly refresh and the API diagnostic |
| `SITEIMPROVE_API_KEY` | The API key itself. | Siteimprove, step 4 | The nightly refresh and the API diagnostic |
| `DASHBOARD_PASSWORD` | The password people type to open the dashboard. | You make it up, step 5 | The deploy, which encrypts the data with it |

Those are all of them. Nothing else in the setup is secret, and the settings file must not hold anything private, because it is published as it is.

### The steps

**1. Create your repository.** Make a new repository from this one and set it to **private** or **internal**: choose **Use this template** on GitHub if the button is there, or clone this repository and push it to an empty one of your own ([the commands](docs/setup.md#1-create-your-repository)). Keep the branch name `main`.

Until the setup is finished, three things are normal. The **Tests** workflow passes. **Deploy static site to GitHub Pages** fails, because there is no password and Pages is off. **Refresh Siteimprove data** fails every night, because there are no credentials; each failed refresh adds one small commit that records the attempt and changes nothing else. If you would rather not have those, open **Actions → Refresh Siteimprove data → ··· → Disable workflow** now, and enable it again in step 8.

**2. Export your site list from Siteimprove.** In Siteimprove open **Settings → Sites**, clear any search or filter so that every site is listed, and choose **Export**. This guide calls the downloaded file `~/Downloads/sites.csv`. It names every user with access to each site, so never commit it and never attach it anywhere. List the tags it holds, because the next step needs them:

```bash
python3 scripts/update_site_tags.py ~/Downloads/sites.csv --tags
```

**3. Describe your unit.** Edit [`dashboard.config.json`](dashboard.config.json): the unit's name, the dashboard's title, a short `slug`, the deadline, which tags mean which platform, and which tags hide a site. [docs/configuration.md](docs/configuration.md) describes every key. Check the file with the command below, then commit and push it.

```bash
python3 scripts/dashboard_config.py
```

**4. Create a Siteimprove API key.** A Siteimprove Account owner or Administrator does this. Siteimprove's own instructions are in [How to connect to the Siteimprove API](https://help.siteimprove.com/support/solutions/articles/80000448206-how-to-connect-to-the-siteimprove-api), in case your menus look different.

1. In Siteimprove, open **Settings → Integrations → API → API Keys**.
2. Decide which Siteimprove user the key will belong to. The key sees exactly the sites that user sees, so the user needs access to every site that belongs on the dashboard. Read access is enough. A shared or service account is better than a person's own, because the refresh then keeps working when people leave. If the user does not exist yet, choose **Add user** and create it.
3. Choose **Create API Key**, type a description such as "Accessibility dashboard", select that user, and choose **Create API Key** again.
4. The key is now in the table on that page, next to its **API username**. Those two values are your `SITEIMPROVE_API_KEY` and your `SITEIMPROVE_EMAIL`.

Treat the key like a password. Do not put it in an email, a chat message, an issue or a file in the repository.

Try the pair on your computer before you store it:

```bash
pip install -r scripts/requirements.txt
```

```bash
python3 scripts/fetch_siteimprove.py --check
```

The second command asks for the API username and the key. The key is not shown as you type, and nothing is saved. It signs in and counts the sites:

```
Signed in to https://api.siteimprove.com/v2 as dashboard-api@example.edu.
The API lists 412 sites for this user. Nothing was written.
```

`Auth check failed: 401 Unauthorized` means the username or the key is wrong. A number of sites far below the number in your export means the key's user cannot see every site.

**5. Add the three secrets to your repository.** GitHub describes this under [Using secrets in GitHub Actions](https://docs.github.com/en/actions/security-for-github-actions/security-guides/using-secrets-in-github-actions). In the browser:

1. Open your repository on GitHub and choose **Settings**. On a narrow window it is under the **···** menu at the end of the row of tabs. If it is not there either, you are not an administrator of the repository: ask someone who is.
2. In the sidebar, under **Security**, choose **Secrets and variables**, then **Actions**.
3. On the **Secrets** tab, choose **New repository secret**.
4. In **Name** type `SITEIMPROVE_EMAIL`. In **Secret** paste the API username from step 4. Choose **Add secret**.
5. Do the same twice more: `SITEIMPROVE_API_KEY` with the API key, and `DASHBOARD_PASSWORD` with a password that you make up now.

Or use the GitHub CLI, from your repository's folder. Each command asks you to paste the value:

```bash
gh secret set SITEIMPROVE_EMAIL
```

```bash
gh secret set SITEIMPROVE_API_KEY
```

```bash
gh secret set DASHBOARD_PASSWORD
```

Either way, check that all three are there. This lists the names, never the values:

```bash
gh secret list
```

Three things to get right:

- **The names must match exactly,** capitals and underscores included. A secret under another name is not found, and the refresh stops with `Missing required env var: SITEIMPROVE_EMAIL`.
- **Choose a long password.** Several unrelated words are better than a short mix of symbols. Everyone who views the dashboard shares it.
- **Keep the password where your team can find it,** such as a shared password manager. GitHub will not show it to you again.

**6. Import your site export.**

```bash
python3 scripts/update_site_tags.py ~/Downloads/sites.csv --pr
```

The script takes the user names out, checks the file, and opens a pull request that replaces the sample `data/site-tags.csv` with yours, together with `data/site-tags-checked.json`, which records the date of the export for the monthly reminder. Merge it, then delete the download. Without the GitHub CLI, use `--write` instead of `--pr` and commit and push those two files yourself. Do not skip this step: while the sample export is in place, the refresh stops and says that the file does not match your Siteimprove account.

**7. Turn on GitHub Pages.** In your repository open **Settings → Pages**. Under **Build and deployment**, set **Source** to **GitHub Actions**. Nothing else on that page needs to change.

**8. Run the first refresh.** Open **Actions → Refresh Siteimprove data**. If you disabled it in step 1, choose **Enable workflow**. Then choose **Run workflow** on `main`. The run collects every site, commits your data in place of the sample data, and starts the deploy. A few dozen sites take a couple of minutes; a thousand take half an hour or more. When it has finished, wait for the run it started under **Actions → Deploy static site to GitHub Pages** to turn green.

**9. Open the dashboard.** The address is on the deploy run's summary page and under **Settings → Pages**. It normally looks like `https://<owner>.github.io/<repository>/`. Type the password. The yellow "This is sample data" notice is gone, and the sites are yours. **Progress over time** says that it needs a second snapshot, and shows its dates and filters once tomorrow night's refresh has saved it. Send the address and the password to the people who should see the dashboard, by two different routes.

### After the setup

From now on the data refreshes itself every night. What is left for people to do is under [Everyday tasks](#everyday-tasks): refreshing the site export about once a month, and changing the password or the API key when that is needed. [docs/setup.md](docs/setup.md#afterwards) lists what else to look at in the first week.

## What runs when

| When | Workflow | What it does |
| --- | --- | --- |
| Every night at 2 a.m. | Refresh Siteimprove data | Collects every site's results, commits them with a dated observation, then starts the deploy. A failed run changes nothing but a status file. |
| Every push to `main` | Deploy static site to GitHub Pages | Encrypts the data with the shared password and publishes the two pages. |
| Mondays at 9 a.m. | Site tags reminder | Opens an issue when the site export was last imported more than 30 days ago, and closes it after the next import. |
| Every pull request and push to `main` | Tests | Checks the settings file and runs the Python and JavaScript tests. |
| By hand | Siteimprove API diagnostic | Prints the raw API responses for a few sites to the run log. Changes nothing. |

Times are in the `America/Detroit` time zone; [docs/setup.md](docs/setup.md#the-schedule-and-the-time-zone) says where to change them. The refresh reads the results Siteimprove already has. It never asks Siteimprove to scan a site.

## What is where

| Path | Contents |
| --- | --- |
| [`dashboard.config.json`](dashboard.config.json) | The one settings file: [docs/configuration.md](docs/configuration.md) |
| [`index.html`](index.html), [`progress.html`](progress.html), [`assets/`](assets/README.md) | The two pages, their scripts and their styles |
| [`data/`](data/README.md) | The latest snapshot, the saved history and the site export. Sample data until your first refresh |
| [`scripts/`](scripts/README.md) | The pipeline, the site-tags import, the sample-data generator and the stand-in API |
| [`tests/`](tests/README.md) | Python and JavaScript tests |
| [`.github/workflows/`](.github/workflows) | The five workflows in the table above |
| [`docs/`](docs/README.md) | The documentation |
| `favicon.svg`, `humans.txt` | Small files published with the pages |

## Who can see what

- **The repository holds the data in plain form.** Anyone who can read the repository can read every site's results without the password. Keep the repository private or internal.
- **The published data is encrypted.** GitHub Pages serves only the two pages, their scripts, the settings file and encrypted copies of the data. The data is decrypted in the visitor's browser with the shared password, which is never stored in the repository.
- **The settings file is published as it is**, readable by anyone who has the dashboard's address. Keep nothing private in it.
- **A raw Siteimprove site export names every user with access to each site.** Never commit one. The import script removes the names before anything reaches the repository.

[docs/architecture.md](docs/architecture.md#publishing-and-the-password) has the detail, including what the password does and does not protect.

## Everyday tasks

| To do this | Do this |
| --- | --- |
| Refresh the site tags (monthly, or when tagging changes) | Export the site list in Siteimprove, then `python3 scripts/update_site_tags.py ~/Downloads/sites.csv --pr`: [docs/site-tags.md](docs/site-tags.md) |
| Refresh the numbers now instead of tonight | **Actions → Refresh Siteimprove data → Run workflow** |
| Report what changed since last month, or between any two dates | **Progress over time → Share or export**: [docs/progress.md](docs/progress.md#sharing-a-comparison) |
| Change the name, deadline, platforms or ready line | Edit `dashboard.config.json`: [docs/configuration.md](docs/configuration.md) |
| Change the password | Change the `DASHBOARD_PASSWORD` secret, then run **Actions → Deploy static site to GitHub Pages** |
| Change who fixes a problem, or the advice shown for it | Edit `assets/rule-guidance.js`: [docs/guidance.md](docs/guidance.md) |
| See why a site has no score | **Actions → Siteimprove API diagnostic**, or the Missing data tab: [docs/troubleshooting.md](docs/troubleshooting.md) |
| Replace a leaked Siteimprove API key | Create a new key in Siteimprove, update the `SITEIMPROVE_API_KEY` secret, delete the old key. No code changes |

## Documentation

| Read this | For |
| --- | --- |
| [docs/setup.md](docs/setup.md) | Connecting the template to your Siteimprove account and publishing it |
| [docs/configuration.md](docs/configuration.md) | Every key in `dashboard.config.json` |
| [docs/site-tags.md](docs/site-tags.md) | The Siteimprove site export: why it is needed and how to keep it fresh |
| [docs/progress.md](docs/progress.md) | The Progress over time page: what it compares and how it counts |
| [docs/sample-data.md](docs/sample-data.md) | The sample data, the stand-in API and the generator |
| [docs/architecture.md](docs/architecture.md) | How the pieces fit together, and the rules they keep |
| [docs/data-format.md](docs/data-format.md) | Every field of every data file |
| [docs/points.md](docs/points.md) | How "points you can gain" is worked out, and how to check it |
| [docs/guidance.md](docs/guidance.md) | The who-fixes-it text behind the Common problems tab |
| [docs/development.md](docs/development.md) | Running, changing and testing the code |
| [docs/troubleshooting.md](docs/troubleshooting.md) | What a symptom means and what to do |

## Tests

```bash
pip install -r scripts/requirements.txt cryptography
python3 -m unittest discover -s tests -p "test_*.py"
node --test tests/*.test.js
```

The tests need no Siteimprove account and no secrets; they use the made-up sample account. [tests/README.md](tests/README.md) says what each file covers.
