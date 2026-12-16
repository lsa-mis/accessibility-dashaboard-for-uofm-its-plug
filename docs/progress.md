# Progress over time

Back to the [README](../README.md) · [All documentation](README.md)

The dashboard's second page, `progress.html`. The live snapshot shows the latest results. This page puts two saved dates side by side and says what changed between them: for the whole unit, for each area, for each site and for each accessibility check.

![The Progress over time page: the comparison of two dates, the key numbers and the trend](images/progress.png)

- [What it needs](#what-it-needs)
- [Choosing the two dates](#choosing-the-two-dates)
- [The four tabs](#the-four-tabs)
- [How the numbers are counted](#how-the-numbers-are-counted)
- [Filters](#filters)
- [Sharing a comparison](#sharing-a-comparison)
- [Linking to a view](#linking-to-a-view)
- [Why a number differs from the live snapshot](#why-a-number-differs-from-the-live-snapshot)
- [Messages on the page](#messages-on-the-page)
- [Settings the page uses](#settings-the-page-uses)
- [Where it is in the code](#where-it-is-in-the-code)

## What it needs

**Two saved snapshots, from two different days.** Every successful refresh saves one ([the saved history](architecture.md#the-saved-history)), so the page works from the second night on. Until then it says so:

| Snapshots saved | The page says |
| --- | --- |
| None | "No snapshots have been saved yet. The first refresh saves the first one." |
| One | "Only one snapshot has been saved so far, on December 15, 2026. Progress over time needs two: the next refresh saves the second." |

Until there are two, that sentence is all the page shows: the dates, the shortcuts and the filters appear with the second snapshot, and the search (Ctrl+K) offers only the way to the live snapshot.

There is nothing to set up. The deploy publishes this page next to the live snapshot, and the same password opens both. Moving between the two pages in one browser tab does not ask for the password again.

Every number on the page comes from the saved history, `data/history/`, so the page shows what was recorded on each date. The latest snapshot in `sites.json` and `rules.json` plays no part in it.

The template's sample data holds seventeen weekly snapshots, 25 August to 15 December 2026, so every part of the page has something to show.

## Choosing the two dates

The comparison always ends on a saved date and starts on an earlier one. The page opens with the newest snapshot as the end date and the snapshot from a month before it as the start.

| Control | What it does |
| --- | --- |
| **Last week**, **Last month**, **Last 3 months** | Start 7 days, one calendar month or 91 days before the end date. When no snapshot was saved on exactly that day, the newest one before it is used. The start date button always shows the date in use: with weekly snapshots, **Last month** on 15 December starts on 10 November. |
| **Since tracking began** | Start at the first snapshot that can be compared. |
| The two date buttons after "Comparing" | Open a calendar. Days with a snapshot can be chosen; the others cannot. Either date can be changed. |
| **← Earlier start**, **Later start →** | Move the start date by one snapshot. Keyboard focus stays on the button, so it can be pressed again; at the first or last possible start it moves to the other one. |
| A dot on the trend chart, or **Start here** in the trend's table | Start the comparison on that snapshot. From the table, keyboard focus moves to "In plain words", the summary of the new comparison. |

A shortcut that would start before the first snapshot is switched off, and a line under the shortcuts says why: "Last 3 months opens once there's a snapshot that far back." While the history is shorter than a month the page therefore opens on **Since tracking began**.

When several refreshes ran on one day, the last one counts for that day.

Snapshots saved before [`trackingStart`](configuration.md#trackingstart) are not offered at all.

## The four tabs

A strip above every tab gives the number of sites on each date, how many sites are on only one of them, and how many sites had a score that could be counted.

### Overview

| Part | What it shows |
| --- | --- |
| **In plain words** | One sentence. For the sample data since tracking began: "Over 112 days, 3 more sites are ready for manual testing (38 in all), and the average score rose 0.4 points to 96.3%." |
| **Sites ready for manual testing** | The number on the end date, the number it started from, and how many sites crossed the ready line in each direction. **became ready** and **no longer ready** open those sites on the Sites tab. |
| **Average score** | The average of the confirmed scores on each date, and the change in percentage points. |
| **Issues (occurrences)** | How often a required check (Level A, AA or ARIA) failed on each date, and the change in per cent. |
| **Trend: average score** | A line through every snapshot between the two dates. A stretch of more than ten days without a snapshot is drawn as a gap, not as a line. **Show data as a table** lists every snapshot with its average and how many sites it rests on. |
| **How sites are counted** | The sites in four groups: matched, needs reliable data, only at the end, only at the start. Each opens its sites. |
| **Other measures** | Level AAA, best practices and PDFs on both dates. |

### Areas

One row for each part of your unit, with the same figures as the Overview: sites, sites ready, average score, issues, and how many sites lack a reliable score. Selecting an area opens the Sites tab with that area's sites.

An area is a site tag that is not a platform tag, not a hidden tag and not one of the [`nonAreaTags`](configuration.md#nonareatags): the same rule as the "Sites by area" chart on the live snapshot. A site with two area tags counts in both rows, so the rows can add up to more than the total. Sites without an area tag are gathered in a last row, "No area tag".

### Sites

Every site that is on either date, with its score, its issues and its pages on both, and a status.

| Filter | Sites it shows |
| --- | --- |
| **Improved**, **Slipped** | A score on both dates that moved by more than 0.05 points. |
| **Became ready**, **No longer ready** | A score on both dates that crossed the site's ready line. |
| **Needs reliable data** | On both dates, but without a confirmed score on at least one of them. The Status column says why. |
| **Only at end**, **Only at start** | On one date only. The site was added or removed, or it moved in or out of the filters because its tags changed. |

The table sorts by site, by score change and by occurrence change. It shows the first 100 rows until you choose **Show all**, which moves keyboard focus to the 101st. **Export comparison CSV** downloads every site in the comparison, whichever filter is chosen here.

### Issues

One row for each accessibility check: how often it failed on each date, the change, and on how many sites it failed. The checks carry the same plain names as the Common problems tab of the live snapshot, with Siteimprove's own title beneath.

The tab opens on the required checks. The other choices are **Required and best practice**, **Best practice** and **Level AAA**. **Export issues CSV** downloads every check, whichever is chosen.

## How the numbers are counted

These rules are also on the page itself, under **How these numbers work, and terms used**.

**Each date is counted on its own.** A date's totals cover every site with reliable data on that date, under that date's own tags. They do not change when you pick another date to compare with. The price is that the two dates can cover different sites: when they do, the page says "Site coverage differs" and shows the change without calling it better or worse, because a total can move without anything having been fixed or broken.

**Only confirmed scores count.** A site enters the average and the "ready" count when Siteimprove confirmed its score and its last check worked. Estimated scores, failed or running checks and sites never scanned are listed as "Needs reliable data". They are never counted as zero.

**A site's own change needs the site on both dates.** The Score change column, the Improved and Slipped filters and the crossings of the ready line use *matched* sites only: a confirmed score on both dates.

**A drop in issues is a net change.** It is what Siteimprove detected on two days. It is not a count of verified fixes: pages are added and removed, and a check can stop applying.

**Counts for each check are used only when they add up.** The Issues tab counts a site only if its per-check counts were saved and agree with its totals, on each date independently. The line above the table says how many sites that was.

**Tags are read as they were.** Platforms and areas come from each date's own tags. A site that was retagged between the two dates can therefore show as "only at the start" under one filter and "only at the end" under another.

**The ready line is each site's own.** [`readyLine`](configuration.md#readyline) can differ by platform. The page applies today's setting to both dates.

[`assets/progress-core.js`](../assets/progress-core.js) holds these rules and [`tests/progress-core.test.js`](../tests/progress-core.test.js) pins them down.

## Filters

| Filter | Notes |
| --- | --- |
| **Platform** | One or more platforms. Each chip shows its number of sites on the start and on the end date. |
| **Find a site** | Part of a name or of a web address. |
| An area | Chosen on the Areas tab. |

The chosen filters are listed under "Showing", each with a button that removes it, next to **Clear filters**. Every tab, the trend and every export follow them. Removing a filter, or all of them, moves keyboard focus to **Find a site**; the **Clear filters** link in an empty Sites table moves it to the table's heading.

Ctrl+K, or Cmd+K on a Mac, finds a site from anywhere and offers the shortcuts as commands: "Compare with last week", "Show sites that slipped", "Share or export this comparison", "Go to the live snapshot". It offers only what can be done at that moment: a period only when a snapshot that far back exists, as with the shortcut buttons, and the rest once a comparison is on the page.

## Sharing a comparison

**Share or export**, on the Overview, opens a panel with two forms of the same comparison:

- **Summary**: a few plain sentences to paste into an email or a report.
- **CSV of sites**: one row per site, for a spreadsheet.

Both can be copied. **Download CSV** saves the file and **Print report** prints the page with every folded section opened.

Whatever leaves the page starts with its context: the two dates, the filters, when each snapshot was collected, how many sites each date covers, and the sentence "The score tracks progress; it is not proof of compliance or manual testing." Leave those lines in when you pass the numbers on.

Downloads are named after the [`slug`](configuration.md#slug) setting and the two dates, for example `example-unit-progress-2026-11-10-to-2026-12-15.csv` and `example-unit-progress-issues-2026-11-10-to-2026-12-15.csv`.

## Linking to a view

The tab is part of the address: `progress.html#areas`, `#sites`, `#issues`.

Filters can be put in the address too. They are read once, when the page opens:

| In the address | Opens the page with |
| --- | --- |
| `?platform=Drupal` | That platform. Repeat it for several: `?platform=Drupal&platform=WordPress`. |
| `?area=Humanities` | That area. `?area=` with nothing after it means the sites without an area tag. |
| `?tag=tag:Research` | Sites with that tag, written as it is saved: `tag:` and the tag's name. |
| `?search=lab` | Sites whose name or address contains the text. |

The page does not write filters back to the address, and the two dates cannot be put in it. A link therefore opens on the last month, with the filters you gave.

## Why a number differs from the live snapshot

**"Ready for manual testing" can be a little higher here.** The live snapshot opens with its Last check filter on "Worked", which leaves out sites that Siteimprove has not checked for a while. This page counts such a site with its last confirmed score. In the sample data that is 38 sites here and 37 there. Set **More filters → Last check** to All on the live snapshot and the two agree.

**The newest date here is the newest saved snapshot.** After a failed refresh both pages show the last good data, and both say so.

**Issues counts required checks only,** as the live snapshot does when it opens. Best practices and Level AAA are under **Other measures** and on the Issues tab.

**The "Change since" strip on the live snapshot's Overview** compares the same two dates as **Last month** here, but in another way: it counts only sites with a confirmed score on *both* dates, so that it measures one fixed set of sites. This page counts each date on its own and tells you when the two sets differ. The two agree when the same sites have scores on both dates, and differ a little when they do not. In the sample data the strip reads "Average score up 0.1 points" and "4.5% fewer issues found", based on the 100 sites with a score on both dates, while this page shows +0.15 points and −6.9%, from the 103 sites that had a score on each date.

## Messages on the page

| Message | Meaning | What to do |
| --- | --- | --- |
| "This start date can't be compared" | No site had a confirmed score on the start date. | Use the button the notice offers, **Compare from … instead**, or choose another start date. |
| "Reliable scores start …, so the comparison starts there." | The shortcut's start date had no confirmed scores, so the first snapshot that has some is used. | Nothing. |
| "… opens once there's a snapshot that far back." | The history is shorter than that shortcut. | Wait, or use **Since tracking began**. |
| "Site coverage differs; changes are not a measure of fixes or regressions." | The two dates count different sites. | Read the change as a change in what was measured. The Sites tab shows which sites are on one date only. |
| "Counts for each issue were not saved on …" | That snapshot is from before per-check counts were saved, or its counts did not add up. | Use **Compare from … instead** on the Issues tab. |
| "Issue counts are unavailable for one or both dates; missing counts are not zero." | No site had a reliable issue list on one of the dates. | Choose another date. |
| "Filtered trend is unavailable: …" | A snapshot between the two dates could not be read. | Reload the page. If it stays, run the deploy. |
| "Progress history is unavailable: …" | The list of snapshots could not be read. | [troubleshooting.md](troubleshooting.md#messages-on-the-page) |
| "The password no longer opens this data. Reload the page and enter the dashboard's current password" | The password was changed while the page was open. | Reload and type the new password. |

## Settings the page uses

Everything comes from [`dashboard.config.json`](configuration.md), the same file the live snapshot reads.

| Setting | Used for |
| --- | --- |
| `title`, `unit` | The heading, the browser tab and the first line of every export. |
| `slug` | The names of downloaded files. |
| `platforms`, `uncategorizedPlatform` | Each site's platform, on each date. |
| `nonAreaTags`, `excludedTags` | What counts as an area, and which sites are hidden. |
| `readyLine` | Which sites are ready, and the crossings. |
| `trackingStart` | The first snapshot the page offers. |
| `timezone` | The time shown for each snapshot's collection. The *date* of a snapshot was fixed when it was saved. |
| `refreshLabel` | The footer's sentence about when data is pulled. |

A change to one of these shows after the next deploy, and it applies to every saved date at once. Raising the ready line, for example, lowers the "ready" count on past dates too.

## Where it is in the code

| File | Holds |
| --- | --- |
| [`progress.html`](../progress.html) | The markup, the help texts and the glossary. |
| [`assets/progress-page.js`](../assets/progress-page.js) | The page: dates, tabs, tables, the trend and the exports. |
| [`assets/progress-core.js`](../assets/progress-core.js) | The rules: `compareDates()` for the totals, `issueChanges()` for the Issues tab, `baseline()` for "a month earlier". Shared with the live snapshot and tested. |
| [`assets/progress-client.js`](../assets/progress-client.js) | The password screen and reading the data files. Shared with the live snapshot and tested. |
| [`assets/progress.css`](../assets/progress.css) | The styles only this page needs. |

The page loads every snapshot since `trackingStart` when it opens, because the trend needs each one. A snapshot is about 120 bytes per site, so a year of nightly snapshots of 500 sites is roughly 20 MB to download and decrypt. If that becomes slow, set [`trackingStart`](configuration.md#trackingstart) to a later date: older snapshots stay in the repository and are no longer loaded.

[development.md](development.md) says how to run the page on your own computer and how to change it.
