# Points you can gain

Back to the [README](../README.md) · [All documentation](README.md)

Siteimprove's Issues table has a column called "Points you can gain": how much a site's accessibility score rises when one issue is fixed completely. It is the best single answer to "what should we fix first?". The Siteimprove API does not return it.

The dashboard works the number out itself, from counts the API does return. This page explains the calculation, shows the evidence that it matches Siteimprove, says plainly where it does not, and tells you how to check it against your own account. **Do that check before you rely on the points.**

- [What the dashboard shows](#what-the-dashboard-shows)
- [The calculation](#the-calculation)
- [A worked example](#a-worked-example)
- [Which checks get points](#which-checks-get-points)
- [Colour contrast](#colour-contrast)
- [How the page uses the points](#how-the-page-uses-the-points)
- [The evidence](#the-evidence)
- [What is not known](#what-is-not-known)
- [Checking it against your own account](#checking-it-against-your-own-account)
- [If it does not match](#if-it-does-not-match)

## What the dashboard shows

For one check on one site, the points are what the site's score gains toward its **target score** when every occurrence of that check is fixed on that site.

Two things follow from "every occurrence":

- The points are for finishing the job. Because of how the calculation works (below), fixing half the occurrences gains far less than half the points.
- A check that fails on a handful of elements can be worth as much as one that fails thousands of times, if those few elements are all there are.

## The calculation

Siteimprove's score gives every check an equal share of 100 points:

| Kind of check | Checks | Points for all of them | Each check is worth |
| --- | --- | --- | --- |
| WCAG 2.1 checks (Level A, AA and AAA) | 57 | 90 | 90 ÷ 57 = 1.58 |
| Best practices: ARIA and Siteimprove's own | 19 | 10 | 10 ÷ 19 = 0.53 |

A check that fails on a site loses part of its share. How much depends on how often it fails compared with how often it was checked:

```
points = weight × ln(1 + failed) ÷ ln(1 + failed + passed)
```

- `weight` is 1.58 or 0.53, from the table. ARIA checks have the smaller weight.
- `failed` is the number of occurrences of the issue: the API's confirmed count for the check on that site.
- `passed` is how often the same check passed on that site: the API's passed count.
- `ln` is the natural logarithm.

The result is rounded to two decimals, as Siteimprove shows it.

The logarithm is why a few failures cost a lot. One failure among 1,000 checked elements already costs a Level A check 0.16 of its 1.58 points. A check that fails everywhere (`passed` is 0) costs its full share.

In the code this is `points_you_can_gain()` in [`scripts/fetch_siteimprove.py`](../scripts/fetch_siteimprove.py), with the constants `POINTS_PER_WCAG_CHECK` and `POINTS_PER_BEST_PRACTICE_CHECK`.

## A worked example

A site fails "Image missing a text alternative" (Level A) on 23 images. 1,415 images pass.

```
points = (90 ÷ 57) × ln(1 + 23) ÷ ln(1 + 23 + 1,415)
       = 1.5789 × 3.1781 ÷ 7.2717
       = 0.6901
```

The dashboard shows **0.69**. Siteimprove shows 0.69 for this check on this site. The counts are a row of the fixture described under [The evidence](#the-evidence).

## Which checks get points

Only the checks of the site target: **Level A, Level AA and ARIA**.

| Check | Points | Why |
| --- | --- | --- |
| Level A and Level AA | From the calculation | They are in the site target. |
| ARIA | From the calculation, with the smaller weight | They are in the site target. |
| Level AA colour contrast (rule 69) | What is left of the gap: [below](#colour-contrast) | The calculation does not reproduce Siteimprove's value. |
| Level AAA and best practices | None | Fixing one raises the site's score and its target score by the same amount. The gap between them, which is what the dashboard's "Score" measures, stays the same. |
| Level AAA colour contrast (rule 66) | None | As for AAA, and the calculation does not reproduce it either. |
| Rule 113, a WCAG 2.2 check | None | Siteimprove's WCAG 2.1 scoring does not count it. |

The calculation itself matches Siteimprove for AAA and best-practice checks too; the tests check those values. The dashboard leaves them out on purpose, because its subject is the site target.

For a check without points the page shows the reason instead. The texts are `NO_POINTS_RULES` and `NOT_IN_TARGET_NOTE` in the fetch, and they travel to the page in the `points_note` field of [`rules.json`](data-format.md#rulesjson).

**A site has no points at all** when its passed counts could not be read. That covers a list that is not available, a list that did not arrive whole, and a list with a row that names no check or has no usable count. Nothing is guessed: the points are left empty for that site, and the rest of the collection carries on.

The last case matters more than it looks. If such a row were only skipped, its check would be missing from the passed counts, the calculation would read that as "never passed", and the check would be given its full weight: the largest possible number of points, from a row nobody could read. The refresh log names the site instead: `passed checks unreadable (a row without a check or a count); no points for site …`.

## Colour contrast

No formula on the API's counts gives Siteimprove's points for colour contrast. Siteimprove most likely weighs how far each piece of text misses the required contrast, and the API does not expose that.

For Level AA contrast the dashboard therefore uses a different fact: **a site's target score is its score plus the points of all its site-target checks.** So what contrast is worth is whatever is left over:

```
contrast points = target score − score − (points of the site's other Level A, AA and ARIA checks)
```

The leftover is used only when it can be the points of one check: between 0 and 1.58, give or take 0.05 for rounding. Anything else means the arithmetic does not close for that site, and the points for contrast stay empty there. In the code: `contrast_points_from_target()`.

This is weaker than the main calculation. It carries every rounding error of the site's other checks, and it is only as good as the claim that score plus points equals target score. See [What is not known](#what-is-not-known).

## How the page uses the points

| Where | What it shows |
| --- | --- |
| Common problems, each problem | "Points per site": the average over the sites in view that have points for it. |
| Common problems, the "Most impact" order | Problems sorted by their points **added up** over the sites in view. A problem on many sites comes before one worth as much on a few. This is the order the tab opens in. |
| A problem's site table | Each site's own points, and the sites that would gain most first. |
| A site's side panel | The site's five biggest problems, most points first. |
| The site list download of a problem, and the training brief | The same figures. |

"In view" means after the filters. Filter to one platform and the order becomes that platform's.

When `rules.json` holds no points at all, the page hides the points and the "Most impact" order and sorts by the number of sites.

## The evidence

[`tests/fixtures/siteimprove-points.csv`](../tests/fixtures/siteimprove-points.csv) holds every row of the Issues table of three sites, as exported from Siteimprove in December 2026, next to the failed and passed counts the API returned for the same checks at the same time. The site names are replaced by "Site A", "Site B" and "Site C". The counts and the points are real measurements, not sample data.

`PointsTests` in [`tests/test_progress.py`](../tests/test_progress.py) recomputes every row on each test run.

| | Rows | Without colour contrast | Match Siteimprove to the hundredth |
| --- | --- | --- | --- |
| Site A | 22 | 20 | 20 |
| Site B | 22 | 20 | 20 |
| Site C | 31 | 29 | 29 |
| **All** | **75** | **69** | **69** |

The 69 rows are 33 Level A, 15 Level AAA, 4 ARIA and 17 best-practice results, from 30 different checks, with failed counts from 1 to more than 470,000. None is a Level AA check: apart from colour contrast, the three sites failed none.

The same three sites test the claim behind the contrast figure:

| | Score | Points of the other target checks | Sum | Target score | Left for contrast | Siteimprove shows for contrast |
| --- | --- | --- | --- | --- | --- | --- |
| Site A | 78.97 | 6.99 | 85.96 | 85.96 | 0.00 | 0 |
| Site B | 74.76 | 7.99 | 82.75 | 82.76 | 0.01 | 0 |
| Site C | 65.51 | 10.81 | 76.32 | 74.76 | −1.56 | 0.02 |

For Sites A and B the sum lands on the target score. For Site C it overshoots by a whole check's worth, so the dashboard shows no contrast points there. That is the honest outcome, and it is also a sign that something about Site C's target is not captured.

## What is not known

- **Three sites from one account are thin evidence.** The 69 matches make the main calculation convincing. Three sites say little about the target-score claim, and it already fails for one of them.
- **Level AA is assumed, not measured.** The evidence has no Level AA check other than colour contrast. Level AA checks are taken to have the same weight as Level A and AAA checks, 1.58, which is what one equal share of the 57 WCAG checks means.
- **The number of checks is built in.** 57 and 19 are Siteimprove's counts under WCAG 2.1 at the time of the export. If Siteimprove adds or retires checks, or your account scores against another WCAG version, both weights change, and every figure with them.
- **The site target is taken to be Level A, AA and ARIA.** With another site target, the points of the wrong checks are shown, and the leftover for contrast is wrong.
- **Contrast is a remainder, not a measurement.** For a site where it is shown, read it as "about this much".
- **Counts move.** The points come from the counts at collection time. Siteimprove's own table is worked out when Siteimprove scans. A site scanned between the two can differ by a few hundredths.

The page's glossary says the same in one sentence: for most sites the points add up to the gap between score and target score, and for some they do not quite match.

## Checking it against your own account

Twenty minutes, once, before you tell anyone to plan by these numbers.

1. Pick three or four sites of different sizes. Note each one's site ID: it is the "Site ID" column of your site export and of the dashboard's site list download.
2. In Siteimprove, open the site's accessibility **Issues** table, the list of issues that has a "Points you can gain" column. Clear its filters so that every conformance level is listed, and export the table.
3. Right away, so the counts are the same, run **Actions → Siteimprove API diagnostic → Run workflow** with the site IDs, separated by commas. The run's log prints, for each site, the raw answers of `…/a11y/issue_kinds/confirmed/issues` (the failed counts, as `occurrences`) and `…/a11y/issue_kinds/passed/issues` (the passed counts), each with its `rule_id` and `conformance`.

   The log shows names, addresses and numbers of your sites to everyone who can read the repository's Actions runs.
4. For each row of the export, find the check's `rule_id` in the log and put the two counts into the calculation above. A spreadsheet does it: `=ROUND(weight * LN(1 + failed) / LN(1 + failed + passed), 2)`.
5. Compare with Siteimprove's column. Leave out colour contrast (rules 66 and 69).
6. For the target-score claim, add up your calculated points for the site's Level A, AA and ARIA checks, leaving out rule 69. Add the site's score. Compare with its target score; both are in the diagnostic log under `…/a11y/overview/site_target/overview`.

To keep your result as a permanent test, add your rows to `tests/fixtures/siteimprove-points.csv` with the same columns (`site,rule_id,check,conformance,failed,passed,siteimprove_points`) and site names replaced, and raise the two counts, 75 and 69, in `test_points_match_every_row_of_siteimprove_exports`.

To do the same on your own computer instead of in Actions:

```bash
SITEIMPROVE_EMAIL='you@example.edu' SITEIMPROVE_API_KEY='…' python3 scripts/siteimprove_diagnostic.py 1234567890,1234567891
```

## If it does not match

- **Every value is off by the same factor.** The number of checks differs for your account. Work out the weight from a check that fails everywhere (`passed` is 0): Siteimprove's points for it are the weight. Change `POINTS_PER_WCAG_CHECK` or `POINTS_PER_BEST_PRACTICE_CHECK` in `scripts/fetch_siteimprove.py`, and their counterparts in `scripts/sample_portfolio.py` (`POINTS_PER_WCAG_CHECK`, `POINTS_PER_OTHER_CHECK`) so that the sample data stays consistent.
- **Single checks are off.** Add their rule IDs to `NO_POINTS_RULES` with a sentence that says why. The page then shows that sentence in place of a number.
- **Your site target is not Level A, AA and ARIA.** This is the largest change. `TARGET_LEVELS` in the fetch and in [`assets/problems-core.js`](../assets/problems-core.js), the page's default issue types (`DEFAULT_LEVELS` in `assets/dashboard.js`), the headline counts that name the three levels in `assets/dashboard.js` and `assets/progress-core.js` (search for `"ARIA"`), the conformance codes in [`assets/siteimprove-links.js`](../assets/siteimprove-links.js), and the [wording](configuration.md#wording-that-is-not-a-setting) all take the target to be those three.
- **Nothing fits.** Do not show the points. There is no setting for this; it is one line. In `fetch_one()` in the fetch, change the call to `add_points(issues, None, target)`. Every point is then empty, the page hides the points and the "Most impact" order, and you can delete the "Points you can gain" entry from the glossary in `index.html`. Two assertions in `tests/test_sample_data.py` expect at least one point in the collected sample data; remove them with the feature.

Whatever you change, run the tests ([development.md](development.md#running-the-tests)) and rebuild the sample data ([sample-data.md](sample-data.md#rebuilding-the-sample-data)).
