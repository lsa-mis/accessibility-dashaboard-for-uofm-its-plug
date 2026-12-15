# Documentation

Back to the [README](../README.md)

Start with the question you have.

## I want to see what this is

1. The [README](../README.md) shows the dashboard's two pages and how the pieces connect.
2. Run it with the sample data. It takes one command: [README](../README.md#see-it-now-with-the-sample-data).
3. [sample-data.md](sample-data.md) describes the made-up account you are looking at.
4. [progress.md](progress.md) explains the second page, Progress over time.

## I am setting it up for my unit

Read these in order. Allow about an hour, plus any time you wait for someone who holds Siteimprove administrator rights. The README has [the whole setup on one page](../README.md#set-it-up-step-by-step), including which secrets to create and how.

1. [setup.md](setup.md): every step from an empty repository to a published dashboard, with a checklist.
2. [configuration.md](configuration.md): each key of `dashboard.config.json`, the one file you edit.
3. [site-tags.md](site-tags.md): the Siteimprove export that carries your site tags.

## I keep it running

| When | Read |
| --- | --- |
| Once a month, and when sites are added or retagged | [site-tags.md](site-tags.md#the-monthly-routine) |
| A run failed, or the dashboard looks wrong | [troubleshooting.md](troubleshooting.md) |
| The name, the deadline, a platform or the ready line changes | [configuration.md](configuration.md) |
| Someone asks who should fix a problem, or disagrees with the advice shown | [guidance.md](guidance.md) |
| Someone asks what the password protects | [architecture.md](architecture.md#publishing-and-the-password) |
| Someone asks where a number comes from | [data-format.md](data-format.md), and for "points you can gain" [points.md](points.md) |
| Someone asks what changed since last month, or why two pages show different numbers | [progress.md](progress.md) |

The README has a table of [everyday tasks](../README.md#everyday-tasks).

## I am changing the code

1. [development.md](development.md): running it locally, the tests, where things are, the habits of the code.
2. [architecture.md](architecture.md): the pipeline step by step, the rules it keeps, what fails how.
3. [data-format.md](data-format.md): every field of every file.
4. [sample-data.md](sample-data.md): the stand-in API and the generator, which let you run everything without Siteimprove.
5. The README of the folder you are working in: [`scripts/`](../scripts/README.md), [`assets/`](../assets/README.md), [`data/`](../data/README.md), [`tests/`](../tests/README.md).

## All pages

| Page | What it covers |
| --- | --- |
| [setup.md](setup.md) | Connecting the template to your Siteimprove account and publishing it. The schedule. Using a branch other than `main`. |
| [configuration.md](configuration.md) | The settings file: every key, the checker, when a change takes effect, what is not a setting. |
| [site-tags.md](site-tags.md) | Why tags come from an export, the import script, the reminder, tagging advice. |
| [progress.md](progress.md) | The Progress over time page: choosing dates, the four tabs, how each number is counted, sharing a comparison, links that open a view. |
| [sample-data.md](sample-data.md) | What ships in `data/`, the made-up account, the generator, the stand-in API, how sample and real data are kept apart. |
| [architecture.md](architecture.md) | The parts, the refresh step by step, the saved history, the deploy, the password, failure handling, the workflows. |
| [data-format.md](data-format.md) | `sites.json`, `rules.json`, `refresh-status.json`, history observations, the index, the export. |
| [points.md](points.md) | "Points you can gain": the calculation, the evidence, the limits, how to check it yourself. |
| [guidance.md](guidance.md) | The who-fixes-it text: fields, audiences, adding a check, the coverage test. |
| [development.md](development.md) | Local setup, tests, working on the page and the pipeline, the password screen, conventions. |
| [troubleshooting.md](troubleshooting.md) | Failed runs, page messages and surprising numbers, with what to do. |

## Words used here

The documentation and the dashboard try to use one word for one thing. Where Siteimprove or GitHub uses another word, it is given too.

**Area.** The part of your unit a site belongs to, taken from its tags: any tag that is not a platform tag, a hidden tag or one of the `nonAreaTags`. Used in the "Sites by area" chart of a problem, and on the Areas tab of Progress over time.

**Check.** One automated accessibility test that Siteimprove runs on every page, for example "Image missing a text alternative". Siteimprove also says *rule*, and each has a *rule ID*. A check that fails somewhere is an *issue*; the dashboard says *problem*.

**Confirmed score.** A score that Siteimprove calculated, from a scan that worked. The opposite is an *estimated* score. Only confirmed scores count toward "ready for manual testing" and toward changes over time.

**Deploy.** Publishing the page to GitHub Pages. Done by the workflow "Deploy static site to GitHub Pages" after every push to `main` and after every refresh.

**Eligible.** Said of a site in a saved observation: its score is confirmed, so it can be compared with another date.

**Estimated score.** A stand-in for a score Siteimprove has not calculated yet, worked out from sites with a similar overall score. Marked "(estimated)". [architecture.md](architecture.md#estimated-targets)

**Export, site export.** The list of sites downloaded from **Settings → Sites** in Siteimprove. Committed as `data/site-tags.csv` after the import script has removed the user names. The only source of tags.

**Export-only site.** A site that is in the export and that the API did not return. Listed without numbers, as "In the site export only".

**Hidden site.** A site with one of the `excludedTags`. Never shown and never counted, but still in the data files.

**History.** The folder `data/history/`: one observation per successful refresh, kept for good. Progress over time is drawn from it.

**Label.** The dashboard's word for a tag.

**Last check.** The dashboard's words for Siteimprove's latest scan (*crawl*) of a site, and for how it went: Worked, Failed, Not checked recently, In progress, Unknown.

**Level.** How a check is classified: Level A and Level AA (WCAG levels), Level AAA (the strictest WCAG level, not shown on the dashboard), ARIA (code that describes controls to screen readers), and best practices (optional).

**Live snapshot.** The dashboard's first page, `index.html`: the latest results.

**Matched site.** A site with a confirmed score on both of two dates. Only matched sites show a change of their own.

**Observation.** One night's results as saved in the history: for each site, the few numbers a comparison needs and whether each can be trusted. The Progress over time page calls it a *snapshot*.

**Occurrence.** One place where a check fails. A missing alt text on 40 images is 40 occurrences of one issue. The dashboard's "Issues (occurrences)" counts these.

**Overall score.** Siteimprove's accessibility score for a site, which counts every check, optional ones included. Siteimprove calls it the DCI score.

**Platform.** What a site runs on, for example WordPress. Decided from the site's tags by the `platforms` setting. A site has exactly one; without a matching tag it is "Uncategorized".

**Points you can gain.** How much fixing one problem on one site adds toward that site's target score. [points.md](points.md)

**Problem.** The dashboard's word for a check that fails on at least one site.

**Progress over time.** The dashboard's second page, `progress.html`: any two saved dates side by side. [progress.md](progress.md)

**Ready line, ready for manual testing.** The score at which a site is handed on for testing by a person: the `readyLine` setting, 98% unless you change it. It is a working threshold of your programme, not a statement about compliance.

**Refresh.** One run of the pipeline: collect from Siteimprove, save an observation, commit, deploy. Done by the workflow "Refresh Siteimprove data".

**Sample data.** The made-up data the template ships with, flagged `"sample": true` in every file. [sample-data.md](sample-data.md)

**Scan.** Siteimprove visiting a site's pages and running its checks. Siteimprove says *crawl*. The dashboard never starts one.

**Score.** On the dashboard, a site's *site target percentage*: how far its overall score has come toward its target score. 100% is the goal.

**Settings file.** `dashboard.config.json`.

**Site target.** In Siteimprove, the set of checks a site is expected to pass. The dashboard takes it to be Level A, Level AA and ARIA.

**Slug.** The short name from the settings file that starts the names of downloaded files.

**Snapshot.** In this documentation, the latest results in full: `data/sites.json` and `data/rules.json`, replaced at every refresh. On the Progress over time page, "a snapshot" is one saved date: an observation.

**Stand-in API.** `scripts/stand_in_api.py`: a small program that answers like the Siteimprove API, from the made-up account, on your own computer.

**Tag.** A label that a Siteimprove administrator puts on a site. The dashboard uses tags for platforms, areas and hiding.

**Target score.** The overall score a site would have if every check of its site target passed.
