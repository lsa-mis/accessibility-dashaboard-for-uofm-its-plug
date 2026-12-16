# Setting up your own dashboard

Back to the [README](../README.md) · [All documentation](README.md)

This guide takes the template from its sample data to a published dashboard of your own Siteimprove data. Allow about an hour, most of it waiting for the first refresh. You do not need to be a programmer, but you will run a few commands in a terminal.

- [Before you start](#before-you-start)
- [1. Create your repository](#1-create-your-repository)
- [2. Export your site list and look at its tags](#2-export-your-site-list-and-look-at-its-tags)
- [3. Describe your unit in the settings file](#3-describe-your-unit-in-the-settings-file)
- [4. Get Siteimprove API credentials](#4-get-siteimprove-api-credentials)
- [5. Add the secrets](#5-add-the-secrets)
- [6. Commit your site export](#6-commit-your-site-export)
- [7. Turn on GitHub Pages](#7-turn-on-github-pages)
- [8. Run the first refresh](#8-run-the-first-refresh)
- [9. Open the dashboard and share it](#9-open-the-dashboard-and-share-it)
- [Afterwards](#afterwards)
- [The schedule and the time zone](#the-schedule-and-the-time-zone)
- [If your default branch is not main](#if-your-default-branch-is-not-main)
- [Checklist](#checklist)

## Before you start

You need:

| What | Why |
| --- | --- |
| A Siteimprove account with the Accessibility product | The source of the data. |
| A Siteimprove **Account owner** or **Administrator**: you or a colleague | Only they can create the API key that the nightly refresh signs in with (step 4). The key's user must be able to see every site you want on the dashboard. |
| Permission to open **Settings → Sites** in Siteimprove and use **Export** | Site tags are not available from the API, so they come from this export. [site-tags.md](site-tags.md) explains. |
| A GitHub account or organisation where you can create a **private or internal** repository that may use GitHub Actions and GitHub Pages, and in which you are an administrator | The pipeline and the published page. You add the secrets and turn on GitHub Pages in the repository's settings, which only its administrators see. GitHub Pages for a private or internal repository needs a paid GitHub plan (Pro, Team or Enterprise). |
| A password that you make up for the dashboard | Everyone who views the dashboard types it (step 5). |
| On your computer: Git, and Python 3.12 or newer | To check the settings file, try the API key and import the site export. |
| Recommended: the [GitHub CLI](https://cli.github.com) (`gh`), signed in with `gh auth login` | The import script uses it to open its pull request, and you can add the secrets with it. Everything can also be done without it. |
| Optional: Node.js 22 or newer | Only to run the JavaScript tests. |

The commands in this guide are written for the macOS or Linux terminal (zsh or bash). On Windows, run them in WSL or Git Bash.

The dashboard also assumes two things about how your Siteimprove account is used:

1. **The site target covers WCAG Level A, Level AA and ARIA.** The dashboard's "score" is each site's *site target* percentage in Siteimprove: how far the site is toward its target score. The page's wording, the "points you can gain" arithmetic and the links into Siteimprove all take the target to be those three kinds of check. If your site target is set up differently the numbers still load, but read [points.md](points.md) before you trust the points, and see [the wording that is not a setting](configuration.md#wording-that-is-not-a-setting).
2. **Sites are grouped with tags.** One tag (or a tag starting with a known prefix) says which platform a site runs on, for example `WordPress`. Other tags can say which part of your unit owns it. Sites without tags still appear, under "Uncategorized".

## 1. Create your repository

Create a new repository from this one and make it **private** or **internal**. The data is committed to the repository in plain form, so everyone who can read the repository can read every site's results.

If this repository is offered as a template on GitHub, choose **Use this template → Create a new repository**. Otherwise copy it:

```bash
git clone <address of this repository> accessibility-dashboard
```

```bash
cd accessibility-dashboard
```

```bash
git remote set-url origin <address of your new, empty repository>
```

```bash
git push -u origin main
```

Keep the branch name `main`: the workflows publish only from it. ([If you cannot](#if-your-default-branch-is-not-main).)

Two things happen on that first push, and both are expected:

- The **Tests** workflow runs and passes.
- The **Deploy static site to GitHub Pages** workflow runs and **fails**, because Pages is not on yet and there is no password. Steps 5 and 7 fix that.

The nightly **Refresh Siteimprove data** workflow also fails until step 5 is done. A failed refresh is harmless: it commits one small file, `data/refresh-status.json`, recording the attempt, and leaves all other data as it was. If you would rather not have those commits while you set up, open **Actions → Refresh Siteimprove data → ··· → Disable workflow**, and enable it again at step 8.

## 2. Export your site list and look at its tags

Do this before the settings file, because the settings name your tags.

1. In Siteimprove, open **Settings → Sites**.
2. Clear any search or filter, so that the list shows every site.
3. Choose **Export** and save the file. This guide calls it `~/Downloads/sites.csv`.

This file lists the name of every user with access to each site. Do not commit it, attach it to an issue or paste from it. (A file named `sites.csv` in the repository folder is ignored by Git as a safety net, but keep it in Downloads anyway.)

Now list the tags it holds. From your repository folder:

```bash
python3 scripts/update_site_tags.py ~/Downloads/sites.csv --tags
```

Nothing is written. The script prints every tag in the export with the number of sites that carry it and, in the last column, what the settings file makes of that tag. The settings still describe the template's sample unit, so for now most of your tags will read "area":

```
412 sites with 23 different tags.

    Sites  Tag               What dashboard.config.json makes of it
      398  History Dept      area: a part of your unit
      240  WordPress         platform: WordPress
       96  Drupal            platform: Drupal
       31  Test              area: a part of your unit
      ...

14 sites have no tags at all.
With these settings, 0 sites would be hidden and 76 sites would have no platform (shown as "Uncategorized").
```

Note which tags name a platform, which name a part of your unit, which are neither (a tag every site carries, for example), and which mark sites that should never be shown, such as test and development sites. You need them in the next step.

If the script stops with a message instead, [site-tags.md](site-tags.md#when-the-script-stops) explains each one.

## 3. Describe your unit in the settings file

Open [`dashboard.config.json`](../dashboard.config.json). It is the only file with anything specific to a unit in it. [configuration.md](configuration.md) describes every key; these are the ones to change now:

| Key | Set it to |
| --- | --- |
| `unit` | Your unit's name, as in "accessibility data for *History Department* websites". |
| `title` | The dashboard's name, shown as the page heading and the browser tab. |
| `slug` | A short lowercase name with hyphens, such as `history-department`. It names downloaded files. |
| `deadline` | The date you are working toward, as `"YYYY-MM-DD"`, or `null` for no countdown. |
| `platforms` | One entry per platform, each with the tags (or tag prefixes) that mean it. Use the tags you saw in step 2. |
| `excludedTags` | Tags of sites that must never be shown or counted. |
| `nonAreaTags` | Tags that are neither a platform nor a part of your unit, such as a tag every site carries. |
| `readyLine` | The score at which a site is ready for manual testing. |
| `refreshLabel`, `timezone` | Leave these unless you change [the schedule](#the-schedule-and-the-time-zone). |
| `ignoredHosts` | Host names of your sign-in pages, in case Siteimprove lists one as a site. |
| `siteimproveAppUrl` | The address you see when you use Siteimprove, up to and not including the first single slash. `https://my2.us.siteimprove.com` for accounts on the US service. |

Check your edits:

```bash
python3 scripts/dashboard_config.py
```

It prints a summary of the settings, or every problem it found, each with what is expected. The refresh, the deploy and the tests run the same check as their first step, so a broken settings file stops the run with a clear message instead of publishing something wrong.

Then list the tags again:

```bash
python3 scripts/update_site_tags.py ~/Downloads/sites.csv --tags
```

Every tag should now have the role you meant. Read the last line too: the number of hidden sites should match what you expect, and the sites without a platform are the ones that will appear under "Uncategorized".

Look at the page with the sample data before going further:

```bash
python3 -m http.server 8000 --bind 127.0.0.1
```

Open <http://127.0.0.1:8000/>. Your name and deadline should be there. The sample sites carry the sample tags, so if you changed `platforms` most of them now show as "Uncategorized". That is expected and goes away with your own data. Stop the server with Ctrl+C.

Commit the settings file when you are happy with it:

```bash
git add dashboard.config.json
```

```bash
git commit -m "Describe our unit in the settings file"
```

```bash
git push
```

One test, "the settings file recognises the sample tags", applies only to the template's own settings. It is skipped once `unit` is no longer `Example Unit`, so the Tests workflow keeps passing.

## 4. Get Siteimprove API credentials

The Siteimprove API signs in with two values: an **API username** and an **API key**. A Siteimprove **Account owner** or **Administrator** creates them:

1. In Siteimprove, open **Settings → Integrations → API → API Keys**.
2. Decide which Siteimprove user the key will belong to. The key sees exactly the sites that user sees, so the user needs access to every site that should be on the dashboard. Read access is enough: the pipeline only ever sends `GET` requests. Prefer a shared or service account over a person's own, so the refresh does not stop when someone leaves. If the user does not exist yet, choose **Add user** and create it.
3. Choose **Create API Key**, type a description such as "Accessibility dashboard", select that user, and choose **Create API Key** again.
4. The new key is in the table on that page, next to its **API username**. The username is usually the user's email address.

Siteimprove describes the same steps in its Help Center article [How to connect to the Siteimprove API](https://help.siteimprove.com/support/solutions/articles/80000448206-how-to-connect-to-the-siteimprove-api). If your menus are arranged differently, look for **API** under **Integrations**.

Treat the key like a password. Do not put it in an email, a chat message, an issue or a file in the repository.

Try the credentials from your computer before you store them. Install the one Python package the pipeline needs, in a virtual environment so nothing else on your computer changes:

```bash
python3 -m venv .venv
```

```bash
source .venv/bin/activate
```

```bash
pip install -r scripts/requirements.txt
```

Then:

```bash
python3 scripts/fetch_siteimprove.py --check
```

It asks for the API username and the key (the key is not shown as you type, and is not saved anywhere), signs in, counts the sites and writes nothing:

```
Signed in to https://api.siteimprove.com/v2 as dashboard-api@example.edu.
The API lists 412 sites for this user. Nothing was written.
```

- `Auth check failed: 401 Unauthorized` means the API username or the key is wrong. Copy both again from the table of API keys.
- A number of sites much lower than the number in your export means the API user cannot see everything. Ask your Siteimprove administrator to widen its access. (Sites that are in the export but not in the API still appear on the dashboard, without numbers.)

## 5. Add the secrets

The pipeline needs three values that must never be written into a file in the repository. GitHub stores them as **repository secrets**: encrypted, handed only to the workflows, and never shown again. GitHub's own instructions are under [Using secrets in GitHub Actions](https://docs.github.com/en/actions/security-for-github-actions/security-guides/using-secrets-in-github-actions).

| Secret | Value | Used by |
| --- | --- | --- |
| `SITEIMPROVE_EMAIL` | The API username from step 4. Despite the name of the secret, it is whatever the table of API keys shows as the username; usually that is an email address. | The refresh, the diagnostic |
| `SITEIMPROVE_API_KEY` | The API key from step 4. | The refresh, the diagnostic |
| `DASHBOARD_PASSWORD` | The password people will type to see the dashboard. You make it up now. Choose a long one: several unrelated words are better than a short mix of symbols. Everyone who views the dashboard shares it. | The deploy |

**In the browser:**

1. Open your repository on GitHub and choose **Settings**. On a narrow window it is under the **···** menu at the end of the row of tabs. If it is not there either, you are not an administrator of the repository: ask someone who is.
2. In the sidebar, under **Security**, choose **Secrets and variables**, then **Actions**.
3. On the **Secrets** tab, choose **New repository secret**.
4. In **Name** type the secret's name exactly as in the table, capitals and underscores included. In **Secret** paste the value. Choose **Add secret**.
5. Repeat until all three are listed.

**Or with the GitHub CLI,** from your repository's folder. Each command asks you to paste the value:

```bash
gh secret set SITEIMPROVE_EMAIL
```

```bash
gh secret set SITEIMPROVE_API_KEY
```

```bash
gh secret set DASHBOARD_PASSWORD
```

Either way, check the result. This lists the names of the secrets, never their values:

```bash
gh secret list
```

Secrets cannot be read back, by you or by anyone else, so keep the password somewhere your team can find it, such as a shared password manager. The API key can always be looked up again in Siteimprove.

If a name is misspelled, the secret is simply not found. The refresh then stops with `Missing required env var: SITEIMPROVE_EMAIL` (or `SITEIMPROVE_API_KEY`), and the deploy with `DASHBOARD_PASSWORD is not set`.

On the **Variables** tab of the same page you can add any of these. None is required.

| Variable | Default | What it changes |
| --- | --- | --- |
| `SITE_TAGS_REMINDER_ASSIGNEES` | nobody | Comma-separated GitHub user names to assign the "refresh the site export" reminder to, so they are notified. |
| `SITE_TAGS_MAX_AGE_DAYS` | `30` | How many days after the last import of the site export that reminder opens. |
| `SITEIMPROVE_MAX_WORKERS` | `8` | How many sites the refresh asks about at once. Lower it if Siteimprove answers with "429 Too Many Requests". |
| `SITEIMPROVE_TIMEOUT` | `300` | Seconds to wait for one answer from Siteimprove. Very large sites can take minutes. |

## 6. Commit your site export

Run the import, this time asking for a pull request:

```bash
python3 scripts/update_site_tags.py ~/Downloads/sites.csv --pr
```

The script replaces the user names with a fixed placeholder, checks the file, and opens a pull request that replaces the sample `data/site-tags.csv` with yours. The same pull request adds `data/site-tags-checked.json`, which records the date of the export for the monthly reminder. Your local files are not touched. Read the summary in the pull request, then merge it.

Without the GitHub CLI, use `--write` instead of `--pr`. That writes both files locally, and you then commit and push them yourself.

Do not skip this step. While `data/site-tags.csv` still lists the template's made-up sites, the refresh stops with *"does not match this Siteimprove account"* rather than publish your sites without tags next to sites that do not exist. (To run with no tags at all, delete the file instead.)

Delete `~/Downloads/sites.csv` once the pull request is merged.

## 7. Turn on GitHub Pages

In your repository on GitHub, open **Settings → Pages**. Under **Build and deployment**, set **Source** to **GitHub Actions**.

That is the only setting needed. The **Deploy static site to GitHub Pages** workflow builds and publishes the page.

A site published from a private repository is still reachable by anyone who has its address; that is what the password is for. If your organisation has GitHub Enterprise Cloud, the same screen offers to publish the site *privately*, so that only people who can read the repository can open it. That is a useful second layer, and the password still applies.

## 8. Run the first refresh

1. Open **Actions → Refresh Siteimprove data**. If you disabled it in step 1, choose **Enable workflow**.
2. Choose **Run workflow**, leave the branch on `main`, and confirm.

The run takes a couple of minutes for a few dozen sites and half an hour or more for a thousand. It:

1. checks the settings file;
2. asks Siteimprove about every site, eight at a time;
3. saves the result as tonight's dated observation;
4. commits `data/sites.json`, `data/rules.json`, the observation and `data/refresh-status.json` to `main`, and removes the template's sample observations;
5. starts the deploy.

When it has finished, open **Actions → Deploy static site to GitHub Pages** and wait for the run it started to turn green.

If the refresh fails, open the failed step: the last lines say why. [troubleshooting.md](troubleshooting.md#the-refresh-failed) lists the usual causes.

## 9. Open the dashboard and share it

The address is on the deploy run's summary page, and under **Settings → Pages**. It normally looks like `https://<owner>.github.io/<repository>/`.

Open it and type the password. Check that:

- the yellow "This is sample data" notice is gone;
- the number of sites looks right;
- the Platform filter shows your platforms, and "Uncategorized" holds only sites that really have no platform tag;
- a site's side panel (select any site name) has the link **Open this site's issues in Siteimprove**, and it opens that site;
- **Progress over time**, the second link at the top, opens without asking for the password again. On this first day it says that only one snapshot has been saved. That is correct: it compares two dates, and the next nightly refresh saves the second.

Then share the address and the password with the people who should see the dashboard. Send the password by another route than the address.

## Afterwards

- **Refresh the site export about once a month**, and whenever sites are added or retagged in Siteimprove. The Site tags reminder opens an issue when the last import is over 30 days old. [site-tags.md](site-tags.md) has the routine.
- **Read the guidance text with your accessibility lead.** The Common problems tab says who fixes each problem and how. That text is a draft meant to be edited: [guidance.md](guidance.md).
- **Changes over time need two days of data.** The change strip on the Overview compares the newest observation with the one a month earlier, or with your first observation until a month has passed. On the first day it reads "Changes appear once two reliable snapshots exist." The Progress over time page starts on the second day too, and its shortcuts open one by one as the history grows: "Last week" after a week, "Last 3 months" after thirteen. [progress.md](progress.md)
- **Check "points you can gain" against your own account** before you rely on it: [points.md](points.md#checking-it-against-your-own-account).
- **Pull before you change anything.** The refresh commits to `main` every night, so a local copy falls behind quickly. Run `git pull` before you start work.

## The schedule and the time zone

The refresh runs at 2 a.m. and the site-tags reminder on Mondays at 9 a.m., both in the `America/Detroit` time zone. GitHub starts scheduled runs when it has capacity, so a run can begin some minutes late.

To change the time of the refresh, edit two places and keep them in step:

| File | What to change |
| --- | --- |
| `.github/workflows/fetch-siteimprove.yml` | `cron: "0 2 * * *"` (minute, hour, day of month, month, day of week) and the `timezone:` line under it |
| `dashboard.config.json` | `refreshLabel`, the words the page's footer uses: "Siteimprove data is pulled *every night at 2 a.m. Detroit time*." |

To change the time zone, also set `timezone` in `dashboard.config.json`. It decides which calendar day an observation belongs to: collected at 2 a.m. in Detroit, an observation is dated that day, while in UTC the same moment can fall on another date. The reminder's schedule is in `.github/workflows/site-tags-reminder.yml`.

Choose a time when your sites' scans have usually finished. The refresh reads the results Siteimprove already has; it never starts a scan.

## If your default branch is not main

Everything publishes from `main`, and the name is written in these places. Keeping `main` is far simpler; if you cannot, change all of them:

| File | Where |
| --- | --- |
| `.github/workflows/fetch-siteimprove.yml` | `if: github.ref == 'refs/heads/main'` and `gh workflow run pages.yml --ref main` |
| `.github/workflows/pages.yml` | `branches: - main` and `if: github.ref == 'refs/heads/main'` |
| `.github/workflows/site-tags-reminder.yml` | `branches: - main` and `if: github.ref == 'refs/heads/main'` |
| `.github/workflows/tests.yml` | `branches: - main` |
| `scripts/publish_progress.py` | `BRANCH = "main"` |
| `scripts/update_site_tags.py` | `BASE_BRANCH = "main"` |

Scheduled workflows run from the repository's default branch, and the jobs above do nothing on any other branch, so the default branch and the name in these files must agree.

**Branch protection.** The refresh pushes its commit straight to `main` as `github-actions[bot]`. If a rule requires pull requests for every change to `main`, that push is rejected and the run ends with *"Publication failed after five attempts"*. Either add GitHub Actions to the rule's bypass list, or do not require pull requests on `main`.

## Checklist

- [ ] The repository is private or internal.
- [ ] `python3 scripts/dashboard_config.py` prints a summary with your unit's name and platforms.
- [ ] `python3 scripts/fetch_siteimprove.py --check` signs in and counts about as many sites as your export has.
- [ ] The secrets `SITEIMPROVE_EMAIL`, `SITEIMPROVE_API_KEY` and `DASHBOARD_PASSWORD` exist.
- [ ] `data/site-tags.csv` on `main` is your export, imported with `scripts/update_site_tags.py`.
- [ ] **Settings → Pages → Source** is **GitHub Actions**.
- [ ] **Refresh Siteimprove data** has run green once, and the deploy after it.
- [ ] The published page asks for the password, shows your sites, and no longer says "sample data".
- [ ] The **Progress over time** link opens the second page without asking again.
- [ ] The downloaded export is deleted from your computer.
- [ ] Someone is named in `SITE_TAGS_REMINDER_ASSIGNEES`.
