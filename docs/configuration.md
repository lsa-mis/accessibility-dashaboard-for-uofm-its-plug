# The settings file

Back to the [README](../README.md) · [All documentation](README.md)

[`dashboard.config.json`](../dashboard.config.json), in the root of the repository, holds everything that is specific to a unit: the dashboard's name, the deadline, which Siteimprove tags mean which platform, the line a site must reach to be ready for manual testing, and so on. Nothing else in the repository needs to change to make the dashboard yours.

- [Who reads it](#who-reads-it)
- [Checking the file](#checking-the-file)
- [Rules of the file](#rules-of-the-file)
- [Every key at a glance](#every-key-at-a-glance)
- [The keys in detail](#the-keys-in-detail)
- [When a change takes effect](#when-a-change-takes-effect)
- [Wording that is not a setting](#wording-that-is-not-a-setting)
- [Other things that are not settings](#other-things-that-are-not-settings)
- [Examples](#examples)

## Who reads it

| Reader | How | What it does with a mistake |
| --- | --- | --- |
| The Python scripts | [`scripts/dashboard_config.py`](../scripts/dashboard_config.py) | Stops, and lists every problem in the file. |
| The page | [`assets/config.js`](../assets/config.js), which fetches the file when the page opens | Never complains. It ignores what it cannot use and falls back to the defaults below. |

For any file the checker accepts, both readers arrive at exactly the same settings. A test compares them ([`tests/test_config.py`](../tests/test_config.py)), so the two cannot drift apart.

**The file is published as it is.** GitHub Pages serves `dashboard.config.json` next to the page, outside the password, so anyone who has the dashboard's address can read it. Keep nothing private in it: no passwords, no keys, no personal names.

## Checking the file

```bash
python3 scripts/dashboard_config.py
```

For the file the template ships with, it prints:

```
dashboard.config.json is valid.
  Name:            Example Unit Web Accessibility Data Dashboard
  Unit:            Example Unit (slug "example-unit")
  Deadline:        2027-04-24
  Time zone:       America/Detroit
  Platforms:       WordPress, Drupal, Google Sites, Custom apps; everything else is Uncategorized
  Hidden tags:     test sites, development
  Ready line:      98%
  Scan is stale:   after 14 days
  Tracking start:  first saved snapshot
  Ignored hosts:   weblogin.umich.edu, shibboleth.umich.edu, accounts.google.com
  Siteimprove app: https://my2.us.siteimprove.com
```

When something is wrong it prints `Settings problem:` followed by every problem it found, not only the first, and exits with status 1. A file with a misspelled `platforms`, a slug with a capital and a space, and a deadline written out in words gives:

```
Settings problem: /path/to/dashboard.config.json has settings that cannot be used:
- Unknown setting "platform". Known settings: unit, title, slug, platforms, deadline, refreshLabel, timezone, uncategorizedPlatform, excludedTags, nonAreaTags, readyLine, scanStaleDays, trackingStart, ignoredHosts, siteimproveAppUrl.
- Missing required setting "platforms".
- "slug" must be lowercase letters, digits and single hyphens, for example "example-unit". It names downloaded files and the browser's saved-password entry.
- "deadline" must be a date written as "YYYY-MM-DD", or null.
```

A file that is not valid JSON is reported with the line and column of the mistake.

To check a file somewhere else, name it: `python3 scripts/dashboard_config.py path/to/file.json`.

The refresh, the deploy and the tests run this check as an early step, so a broken file fails the run before anything is collected or published. To see how the settings classify the tags of the export in the repository, run `python3 scripts/update_site_tags.py data/site-tags.csv --tags` ([site-tags.md](site-tags.md#listing-the-tags)).

## Rules of the file

- It is one JSON object. JSON has no comments, so a key that starts with `_` or `$` is ignored: use such keys for notes, as the `_note` at the top of the shipped file does. Notes are also allowed inside a platform entry and inside `readyLine`.
- A key the checker does not know is an error, not a silent no-op. That is deliberate: a typo such as `"platform"` would otherwise fall back to a default without anyone noticing.
- **Tags are compared without regard to capitals or surrounding spaces.** `"WordPress"`, `"wordpress"` and `" WORDPRESS "` are the same tag. Write them as they are spelled in Siteimprove; the checker's summary shows them in lowercase.
- A date is written `"YYYY-MM-DD"` and must be a real calendar day.

## Every key at a glance

| Key | Required | Default | Example |
| --- | --- | --- | --- |
| [`unit`](#unit) | yes | | `"History Department"` |
| [`title`](#title) | yes | | `"History Department Web Accessibility Data Dashboard"` |
| [`slug`](#slug) | yes | | `"history-department"` |
| [`platforms`](#platforms) | yes | | `[{ "name": "WordPress", "tags": ["WordPress"] }]` |
| [`uncategorizedPlatform`](#uncategorizedplatform) | no | `"Uncategorized"` | `"Other"` |
| [`excludedTags`](#excludedtags) | no | `[]` | `["Test Sites", "Development"]` |
| [`nonAreaTags`](#nonareatags) | no | `[]` | `["History Department", "Cloud Hosting"]` |
| [`readyLine`](#readyline) | no | `{ "default": 98, "byPlatform": {} }` | `{ "default": 98, "byPlatform": { "Drupal": 95 } }` |
| [`deadline`](#deadline) | no | `null` | `"2027-04-24"` |
| [`refreshLabel`](#refreshlabel) | no | `""` | `"every night at 2 a.m. Detroit time"` |
| [`timezone`](#timezone) | no | `"UTC"` | `"America/Detroit"` |
| [`scanStaleDays`](#scanstaledays) | no | `14` | `21` |
| [`trackingStart`](#trackingstart) | no | `null` | `"2027-01-05"` |
| [`ignoredHosts`](#ignoredhosts) | no | `[]` | `["weblogin.umich.edu"]` |
| [`siteimproveAppUrl`](#siteimproveappurl) | no | `"https://my2.us.siteimprove.com"` | `null` |

## The keys in detail

### unit

The name of the unit whose sites these are. It completes the sentence under the page heading: "Welcome. Siteimprove accessibility data for *History Department* websites, updated December 15, 2026."

Text, not empty.

### title

The dashboard's name: the page heading, the browser tab and the heading of the password screen.

Text, not empty.

### slug

A short machine-friendly name. It is used in two places:

- the names of downloaded files, for example `history-department-accessibility-2026-12-15-412sites.csv`, and from Progress over time `history-department-progress-2026-11-15-to-2026-12-15.csv`;
- the name under which a visitor's browser keeps the password for the session, `history-department-dashboard-password`, so that two dashboards opened in the same browser do not mix up their passwords.

Lowercase letters, digits and single hyphens: `history`, `history-department`, `unit-2`.

### platforms

Which Siteimprove tags mean which platform. The Platform filter, the Platform column, the per-platform ready lines and the "Sites by platform" chart all come from this list.

```json
"platforms": [
  { "name": "WordPress", "tags": ["WordPress", "WP"], "tagPrefixes": ["WP-"] },
  { "name": "Drupal", "tags": ["Drupal"] },
  { "name": "Google Sites", "tags": ["Google Sites", "Google-Sites"] }
]
```

| Part | Meaning |
| --- | --- |
| `name` | The name shown on the dashboard. |
| `tags` | Tags that mean this platform, matched in full. |
| `tagPrefixes` | Beginnings of tags that mean this platform. `"WP-"` claims `WP-Courses`, `WP-Labs` and any other tag that starts with those three characters. Optional. |

How a site gets its platform:

1. The platforms are tried **in the order they are listed**. The first one with a tag on the site wins. A site tagged both `WordPress` and `Drupal` is a WordPress site in the example above.
2. A site no platform claims, including a site with no tags at all, belongs to [`uncategorizedPlatform`](#uncategorizedplatform).

The checker refuses a list where a platform has neither `tags` nor `tagPrefixes`, where two platforms have the same name, or where one tag is listed under two platforms (the first would always win, so the second entry would be dead).

### uncategorizedPlatform

The name shown for sites no platform claims. It appears in the Platform filter like any other platform, which makes it a useful worklist: these are the sites to tag in Siteimprove.

A platform in `platforms` may not have the same name.

### excludedTags

Tags of sites that must never be shown or counted: test sites, development copies, sites about to be retired.

A site carrying one of these tags is left out of every tab, every total, every export and the search, and is not saved in the history. The More filters section of the page says how many sites are hidden and by which tags.

Hidden is not the same as removed. The site's row is still in `data/sites.json` and in the encrypted copy that is published, because the page does the hiding. Anyone with the password and some skill can read it. To keep a site out of the data altogether, remove the API user's access to it in Siteimprove.

### nonAreaTags

Tags that are neither a platform nor a part of your unit: a tag every site carries, hosting tags, billing tags.

The detail of a common problem has a "Sites by area" chart, and the Progress over time page has an Areas tab. An *area* is any tag on a site that is not a platform tag, not an excluded tag and not listed here. So if every site is tagged `History Department`, list that tag here. Otherwise the chart's biggest bar will always be "History Department", and the Areas tab will carry a row that is simply the whole unit.

This setting changes nothing else. All tags, these included, remain available in the Labels filter.

### readyLine

The score at which a site is ready to be handed over for manual testing.

```json
"readyLine": { "default": 98, "byPlatform": { "Drupal": 95 } }
```

`default` applies to every platform; `byPlatform` sets a different line for the platforms named. Each value is a number from 0 to 100. A name under `byPlatform` must be one of your platform names (or the `uncategorizedPlatform` name).

A site is *ready* when all of these hold:

- its score is on or above its platform's line;
- the score is confirmed by Siteimprove, not estimated by the pipeline;
- its last scan worked, whether recently or not, and the collection recorded no error for it.

The ready line is a hand-over threshold for your own programme. It says nothing about legal compliance, and the page says so.

Progress over time applies the line as it is set today to every saved date. Raising it lowers the number of sites "ready" on past dates as well.

### deadline

The date you are working toward. The Overview shows it with the number of days left, and "Deadline reached" from that day on. With `null` the countdown is not shown.

### refreshLabel

Words that complete the footer's sentence "Siteimprove data is pulled …". For the shipped value the footer reads "Siteimprove data is pulled every night at 2 a.m. Detroit time."

It is only text. The real schedule is in `.github/workflows/fetch-siteimprove.yml`, so change both together: [setup.md](setup.md#the-schedule-and-the-time-zone). With `""` the sentence is left out.

### timezone

The time zone that decides which calendar day an observation belongs to, as an [IANA name](https://en.wikipedia.org/wiki/List_of_tz_database_time_zones) such as `America/Detroit` or `Europe/London`.

A collection that finishes at 2:10 a.m. on 5 March in Detroit happened at 07:10 UTC on 5 March, so either zone gives the same date. One that runs at 9 p.m. Detroit time happened at 02:00 UTC *the next day*. With the right zone the observation is dated the day your team thinks it was.

Use the zone the schedule is written in. The setting dates each observation when it is saved, and the pages show dates as they were saved. Progress over time also uses it to print the time of day at which each snapshot was collected.

### scanStaleDays

After how many days a finished scan is reported as "Not checked recently" instead of "Worked". A whole number, 1 or more.

A site with a stale scan keeps its score, but it drops out of the default view. Every tab opens showing only sites whose last check "Worked", so a stale site and its numbers appear once **More filters → Last check** includes "Not checked recently" (or is set to All).

The status is worked out when the data is collected, from the time of that collection.

The environment variable `SITEIMPROVE_SCAN_STALE_DAYS` overrides this setting for one run of the fetch.

### trackingStart

The first day that comparisons may start from. Observations saved before this date are ignored by both pages: the change strip on the Overview does not compare with them, and Progress over time does not offer or download them. Nothing is deleted: the files stay in `data/history/`.

Use it when the early observations should not be compared with, for example because the site list was still being cleaned up. With `null`, every saved observation counts.

### ignoredHosts

Host names of sign-in pages. When a Siteimprove crawl follows a link into a sign-in flow, it can leave a "site" behind whose address is the login page. A row whose address is on one of these hosts is dropped everywhere: it is not requested from the API, not saved and not shown.

Bare host names only: `weblogin.umich.edu`, not `https://weblogin.umich.edu/`. The shipped file lists the two University of Michigan sign-in hosts and Google's; replace them with your own.

Rows are also dropped, without any setting, when the address carries a user name or password, or when its query string has the marks of a sign-in flow (`execution=e1s1`, `ServiceLogin`, `test_login`, `token=`). The patterns are in [`scripts/site_urls.py`](../scripts/site_urls.py).

### siteimproveAppUrl

Where your Siteimprove account lives, for the links from the dashboard into Siteimprove: "Open this site's issues in Siteimprove" in a site's side panel and "Open in Siteimprove" next to each site of a common problem.

Sign in to Siteimprove and copy the address up to the first single slash: `https://my2.us.siteimprove.com` for accounts on the US service. It must start with `https://` and have no path.

- `null` turns the links off.
- The links are always off while the dashboard shows sample data, because the sample sites' made-up numbers open nothing.
- A link opens for a visitor only if they can sign in to Siteimprove and have access to that site.

The link format assumes a site target of Level A, AA and ARIA under WCAG 2.1. [`assets/siteimprove-links.js`](../assets/siteimprove-links.js) builds the links and says what to change if yours differs.

## When a change takes effect

Commit the file to `main`. What happens next depends on the key:

| Keys | Take effect | Why |
| --- | --- | --- |
| `unit`, `title`, `slug`, `platforms`, `uncategorizedPlatform`, `nonAreaTags`, `readyLine`, `deadline`, `refreshLabel`, `trackingStart`, `siteimproveAppUrl` | A few minutes later, when the deploy that your push started has finished | Only the page reads them. |
| `excludedTags` | On the page: with that deploy. In the saved history: from the next refresh on | The page hides the sites itself. Observations already saved are not rewritten, but the page applies the current setting when it compares them. |
| `scanStaleDays`, `ignoredHosts` | At the next refresh | The fetch applies them while it collects. |
| `timezone` | At the next refresh | It dates new observations. Observations already saved keep their date. |

To apply a collection-time setting sooner, run **Actions → Refresh Siteimprove data → Run workflow**.

## Wording that is not a setting

The page calls a site's score "Siteimprove's Title II target (Level A, AA and ARIA checks)". "Title II" is the United States regulation the dashboard was first written for; the number itself is simply the site target percentage of your Siteimprove account. If your site target has another name or purpose, change the wording in these places:

| File | Where |
| --- | --- |
| [`index.html`](../index.html) | The glossary at the bottom of the page: the "Score" entry and the "Level A, AA" entry. |
| [`progress.html`](../progress.html) | The glossary at the bottom of the page: the "Score" entry. |
| [`assets/dashboard.js`](../assets/dashboard.js) | The two sentences under "How much of the problem this is", and the CSV column heading "Score (Title II target %)", which appears twice. |
| [`assets/problems-core.js`](../assets/problems-core.js) | A code comment only. |

Search the repository for `Title II` to find them all.

## Other things that are not settings

These are fixed in the code. Each is one small edit if you need another value.

| What | Where |
| --- | --- |
| The score groups: "Meets the goal" at 100%, "Close" from 95%, "Needs work" below | `targetGroupOf` and `GROUPS` in [`assets/dashboard.js`](../assets/dashboard.js) |
| What the page shows when it opens: issue types Level A, AA and ARIA, and sites whose last check worked | `DEFAULT_LEVELS` and `DEFAULT_SCAN` at the top of [`assets/dashboard.js`](../assets/dashboard.js) |
| What Progress over time opens on (the last month), and its shortcuts: 7 days, a calendar month, 91 days | `start()` and `periodStart()` in [`assets/progress-page.js`](../assets/progress-page.js) |
| When a score counts as improved or slipped: a change of more than 0.05 points | `SITE_FILTERS` in [`assets/progress-page.js`](../assets/progress-page.js) |
| The time of the nightly refresh | `.github/workflows/fetch-siteimprove.yml`: [setup.md](setup.md#the-schedule-and-the-time-zone) |
| How old the site export may get before a reminder opens | The `SITE_TAGS_MAX_AGE_DAYS` repository variable: [site-tags.md](site-tags.md#the-reminder) |
| Who fixes each problem, and the advice shown | [`assets/rule-guidance.js`](../assets/rule-guidance.js): [guidance.md](guidance.md) |
| Colours and fonts | The custom properties at the top of [`assets/site-shell.css`](../assets/site-shell.css) |

## Examples

**One platform, no deadline.** Every site is a WordPress site, so the platform filter is not much use, but the setting is required:

```json
{
  "unit": "Museum of Natural History",
  "title": "Museum Web Accessibility Dashboard",
  "slug": "museum",
  "platforms": [{ "name": "WordPress", "tagPrefixes": ["WP"] }],
  "refreshLabel": "every night",
  "timezone": "America/Chicago"
}
```

**Different ready lines.** Drupal sites carry a theme problem that is being fixed centrally, so they are handed to manual testers earlier:

```json
"readyLine": { "default": 98, "byPlatform": { "Drupal": 93 } }
```

The Ready for manual testing tab then says "Confirmed score of 93%+ for Drupal or 98%+ for other platforms."

**A new start for comparisons.** The site list was cleaned up in January, so earlier observations should not be compared with:

```json
"trackingStart": "2027-01-18"
```

**No links into Siteimprove.** The dashboard's readers do not have Siteimprove accounts:

```json
"siteimproveAppUrl": null
```
