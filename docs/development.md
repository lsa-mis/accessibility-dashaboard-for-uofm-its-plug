# Developing the dashboard

Back to the [README](../README.md) · [All documentation](README.md)

This page is for whoever changes the code: how to run everything on your own computer, where things are, how to test, and the habits the code keeps. You need no Siteimprove account and no secrets for any of it.

- [What you need](#what-you-need)
- [Run it](#run-it)
- [Where things are](#where-things-are)
- [How a change reaches the dashboard](#how-a-change-reaches-the-dashboard)
- [Running the tests](#running-the-tests)
- [Working on the page](#working-on-the-page)
- [Working on the pipeline](#working-on-the-pipeline)
- [Trying the password screen](#trying-the-password-screen)
- [Rebuilding the sample data](#rebuilding-the-sample-data)
- [How to add things](#how-to-add-things)
- [Habits of this code](#habits-of-this-code)
- [Taking later changes from the template](#taking-later-changes-from-the-template)
- [Before you merge](#before-you-merge)

## What you need

| Tool | Version | For |
| --- | --- | --- |
| Python | 3.12 or newer | The pipeline, the Python tests and the local web server. The workflows run 3.12. |
| Node.js | 22 or newer | The JavaScript tests only. The page itself needs no Node, no npm and no build. |
| Git and the [GitHub CLI](https://cli.github.com) | Any recent version | `gh` is used by the site-tags import (`--pr`) and the reminder. |
| A browser from 2023 or later | | The page uses the Web Crypto API and `DecompressionStream`. |

There are two Python packages to install, and no JavaScript packages at all:

```bash
python3 -m venv .venv
```

```bash
source .venv/bin/activate
```

```bash
pip install -r scripts/requirements.txt cryptography
```

`requests` is what the pipeline needs to talk to Siteimprove. `cryptography` is needed only by `scripts/encrypt_data.py` and by the tests that check it.

## Run it

From the repository's folder:

```bash
python3 -m http.server 8000 --bind 127.0.0.1
```

Open <http://localhost:8000/>. The page reads the plain files in `data/` and asks for no password, because it is running on your own computer ([why](architecture.md#on-your-own-computer)). `--bind 127.0.0.1` keeps the server, and with it the data, off your network.

The repository ships with sample data, so this works on a fresh copy. In a repository that already holds real data you see the real data.

A tab is part of the address: `http://localhost:8000/#problems`, `#ready`, `#sites`, `#missing`.

The second page, Progress over time, is at <http://localhost:8000/progress.html>, with the tabs `#areas`, `#sites` and `#issues`. The sample data gives it seventeen weekly snapshots to compare.

The browser console shows one `404`, for `data/sites.enc.json`, each time a page loads. That is expected: the page asks for the encrypted data first, and falls back to the plain files when it is not there and the address is on your own computer.

## Where things are

```
dashboard.config.json        The one settings file
index.html                   The live snapshot: markup, help texts, glossary
progress.html                Progress over time: markup, help texts, glossary
favicon.svg  humans.txt      Published with the pages

assets/                      Everything the pages load (assets/README.md)
  config.js                    reads the settings file
  progress-core.js             the rules: which sites count, platforms, areas, ready line, comparing two dates
  progress-client.js           the password screen, reading and decrypting data files, freshness warnings
  progress-widget.js           the "Change since …" strip on the live snapshot
  problems-core.js             the figures behind the Common problems tab
  siteimprove-links.js         links into the Siteimprove app
  rule-guidance.js             who fixes each check, and how (docs/guidance.md)
  site-panel.js                the side panel
  site-search.js               the Ctrl+K search
  credits.js                   credits
  dashboard.js                 the live snapshot itself: filters, tabs, tables, exports
  progress-page.js             Progress over time itself: dates, tabs, tables, trend, exports
  site-shell.css               colours, type, header, password screen, shared components
  dashboard.css                layout shared by the tabs of both pages
  progress.css                 what only Progress over time needs

scripts/                     The pipeline and the tools (scripts/README.md)
  dashboard_config.py          reads and checks the settings file
  fetch_siteimprove.py         Siteimprove API -> sites.json, rules.json
  progress_history.py          sites.json -> one dated observation
  publish_progress.py          one commit on main
  encrypt_data.py              encrypted copies for GitHub Pages
  site_urls.py                 recognises sign-in pages
  sample_data.py               keeps sample data and real data apart
  update_site_tags.py          imports a Siteimprove site export
  check_site_tags_age.py       the reminder issue
  siteimprove_diagnostic.py    prints raw API answers
  sample_portfolio.py          the made-up Siteimprove account
  stand_in_api.py              serves that account like the Siteimprove API
  make_sample_data.py          rebuilds the sample data

data/                        The data (data/README.md, docs/data-format.md)
tests/                       Python and JavaScript tests (tests/README.md)
.github/workflows/           The five workflows (docs/architecture.md)
docs/                        This documentation
```

## How a change reaches the dashboard

1. `git pull`. The nightly refresh commits to `main`, so a local copy is out of date every morning.
2. Make a branch, change the code, run the tests.
3. Open a pull request. The **Tests** workflow runs on it.
4. Merge. The push to `main` starts **Deploy static site to GitHub Pages**, and the published page has your change a few minutes later.

A change to a page (anything in `index.html`, `progress.html` or `assets/`) is live after that deploy. A change to the pipeline (`scripts/`) takes effect at the next refresh.

**Do not try out a pipeline change by running the live workflows.** The refresh and the deploy act only on `main`, so they cannot test a branch, and a refresh from a half-finished change writes to the real data. Use the stand-in API instead: [below](#working-on-the-pipeline). The one workflow that is safe to run from a branch is the diagnostic, which only reads.

## Running the tests

```bash
python3 -m unittest discover -s tests -p "test_*.py"
```

```bash
node --test tests/*.test.js
```

Both finish in well under a minute: 127 Python tests and 64 JavaScript tests at the time of writing. They use no network beyond `127.0.0.1`, no secrets and no Siteimprove account. [`tests/README.md`](../tests/README.md) says what each file covers.

To run part of the Python tests, keep `discover` and add `-k`:

```bash
python3 -m unittest discover -s tests -p "test_progress.py" -k PointsTests
```

(Running a test file by its dotted name fails with "No module named 'support'": the tests find their helper through `discover`.)

To run one JavaScript file:

```bash
node --test tests/progress-core.test.js
```

Things to know:

- **The tests do not depend on your settings.** Every Python test that reads settings uses the fixed ones in [`tests/support.py`](../tests/support.py), so the tests pass whatever your `dashboard.config.json` says. One test checks that your own settings file is valid.
- **A few tests look at `data/`.** `ShippedDataTests` checks that the data folder is consistent, and one JavaScript test requires a guidance entry for every check in `data/rules.json`. That one can start failing after a refresh, when Siteimprove reports a check you have no guidance for yet: [guidance.md](guidance.md#the-coverage-test).
- **Three Python tests are skipped without Node.js.** They compare the page's reading of the settings and of tags with the Python one.
- The generator tests build small sample accounts in temporary folders. They never write to `data/`.

## Working on the page

There is no build step. Edit a file, reload the browser.

- **Reload without the cache** after editing a script or a style: Cmd+Shift+R on a Mac, Ctrl+Shift+R elsewhere. A normal reload can keep an old copy. The data files are always fetched fresh.
- **The order of the `<script>` tags in `index.html` and `progress.html` matters.** Each file uses only the ones above it. The last one starts the page: `dashboard.js` on the live snapshot, `progress-page.js` on Progress over time.
- **Rules go in the "core" files.** `progress-core.js` and `problems-core.js` touch neither the page nor the network, so the same code runs in the browser and in Node. If you are deciding *what a number is*, it belongs there, with a test. `dashboard.js` and `progress-page.js` decide how it is shown.
- **Everything is redrawn from the state.** A click changes the state and calls `renderAll()` (`render()` on Progress over time). There is nothing to keep in step by hand.
- **A redraw must not lose the keyboard.** Most of a redraw replaces the buttons it draws, and a replaced button no longer has focus. On the live snapshot `renderAll()` notes the control that had focus and, when the redraw replaced it, focuses its replacement (`keepFocus()`). It finds the replacement by its `id`, or by its `data-` attributes inside the nearest parent that has an `id`. Give a new control one or the other. Progress over time has no such catch-all: each handler that redraws says where focus goes. A control inside the report that starts a new comparison sets `focusAfterLoad`, because the report is hidden while the snapshots load. A button that disappears once used, such as "Clear filters" or "Show all", moves focus on itself (`focusRow()` for the first row it revealed). After a change, try it with the keyboard: if focus lands on the page itself, the next Tab starts from the top.
- **Site addresses become links only through `ProgressCore.webAddress()`,** which lets through http and https only. An address in the site export can hold any text.
- **Data is read in one way.** `ProgressClient.load(name)` returns a data file, decrypted on the published page and plain on your computer. The password screen is `ProgressClient.gate()`. A page never calls `fetch` for data itself.
- **Text that reaches the page as HTML goes through `escapeHtml()`.** Site names, addresses and tags come from Siteimprove and are not to be trusted as markup. Cells of a downloaded CSV go through `ProgressCore.csvCell()`, which also stops a spreadsheet from running a cell as a formula.
- **The browser console** shows errors from the page. It also prints one line of credits; leave it.

To look at the page with other data, do not touch `data/`. Build a scratch copy:

```bash
python3 scripts/make_sample_data.py --out .try/site/data --sites 40 --weeks 12 --seed 7
```

```bash
cp -R index.html progress.html favicon.svg dashboard.config.json assets .try/site/
```

```bash
python3 -m http.server 8001 --bind 127.0.0.1 --directory .try/site
```

`.try/` is ignored by Git. [sample-data.md](sample-data.md#a-scratch-copy-with-other-data) says what the options do. The scratch copy has its own copy of the pages, so copy `assets/` again after you edit them, or serve the repository itself and point it at other data only when you need to.

### Checking the page as its users will meet it

The dashboard is about accessibility, so its own page has to hold up. After a change to the interface:

- Go through it with the keyboard alone, on both pages: Tab, Shift+Tab, Enter, Space, Escape, and Ctrl+K for the search. Focus must always be visible. It must stay on a control after the control was used, and return to the control that opened a panel when the panel closes.
- Check that every new control has a name a screen reader can say, and that a figure shown only by colour or bar length is also there as text.
- Narrow the window to a phone's width. Wide tables scroll inside their own box.
- Check contrast when you add a colour. The colours are custom properties at the top of `assets/site-shell.css`.

## Working on the pipeline

`scripts/stand_in_api.py` answers every request the fetch makes, from a made-up account, on your own computer. With it you can run the real pipeline end to end.

In one terminal:

```bash
python3 scripts/stand_in_api.py
```

It prints the command for the other terminal:

```bash
SITEIMPROVE_API_ROOT=http://127.0.0.1:8765/v2 SITEIMPROVE_EMAIL=you@example.edu SITEIMPROVE_API_KEY=sample-key SITEIMPROVE_OUTPUT_DIR=.try/data python3 scripts/fetch_siteimprove.py
```

Then archive what was collected, exactly as the workflow does:

```bash
python3 scripts/progress_history.py --data-dir .try/data
```

`--flaky` makes the stand-in refuse some requests the first time, so that you can watch the retries. `--date` serves the account as it stood on an earlier day. [sample-data.md](sample-data.md#running-the-pipeline-against-the-stand-in-api) has all of it.

Anything collected from an address on your own computer is marked as sample data, and the fetch refuses to write it over real data. You cannot damage a real `data/` folder this way.

**When you change what the fetch asks Siteimprove for,** change the stand-in too (`answer()` in `scripts/stand_in_api.py`, and the account in `scripts/sample_portfolio.py`). Otherwise the sample data and half the tests no longer exercise your change. To see what the real API returns for a request, use the [diagnostic](points.md#checking-it-against-your-own-account); it prints raw answers and writes nothing.

**Running against the real API from your computer** is possible and rarely needed. `python3 scripts/fetch_siteimprove.py --check` only signs in and counts the sites. A full collection writes to `data/` unless you set `SITEIMPROVE_OUTPUT_DIR`; always set it, and never commit what it wrote. Never put the API key in a file in the repository. `.env` files are ignored by Git, but nothing here reads them.

`publish_progress.py` is the one script you should not run by hand: it commits and pushes to `main`. Its logic is covered by `PublicationTests`, which run it against throwaway repositories.

## Trying the password screen

On your own computer the pages skip the password, so to see the screen you need an encrypted build like the one the deploy makes:

```bash
mkdir -p .try/pages/data
```

```bash
cp -R index.html progress.html favicon.svg humans.txt dashboard.config.json assets .try/pages/
```

```bash
DASHBOARD_PASSWORD='a test password' python3 scripts/encrypt_data.py .try/pages/data
```

```bash
python3 -m http.server 8002 --bind 127.0.0.1 --directory .try/pages
```

The third command prints "Encrypted 21 data resources" for the shipped sample data: four files and seventeen observations. Open <http://localhost:8002/> and the page asks for the password, because this folder has a `data/sites.enc.json`.

Things to try:

- No password ("Enter the password.") and a wrong one ("Incorrect password. Try again."). The address in the browser must not change: the password never goes into it.
- The right one, then a reload and the link to the other page. Neither asks again until the tab is closed.
- **A deploy while a page is open.** Run the third command again. It encrypts everything afresh, with a new salt, exactly as a deploy does. A password screen that was already open still unlocks, and an unlocked page still loads what it needs: on Progress over time, choose **Since tracking began**.
- **A changed password.** Run the third command with another password. A page that is open says "The password no longer opens this data. Reload the page and enter the dashboard's current password" when it next reads a file. After a reload the old password is refused and the new one opens the page.

`encrypt_data.py` always reads from the repository's `data/`. Always give it an output folder: without one it writes the encrypted copies into `data/` itself, and the local page then starts asking for a password. (Git ignores those files. Delete `data/*.enc.json` and `data/history/*.enc.json` to undo it.)

## Rebuilding the sample data

The sample data in `data/` is made by running the real pipeline against the made-up account:

```bash
python3 scripts/make_sample_data.py --end-date 2026-12-15
```

Rebuild it when you change what the fetch writes, the format of an observation, or the made-up account, so that the shipped files show the change. With the same options the result is the same, byte for byte, so the diff of a rebuild contains only what your change did. Leave out `--end-date` to end the sample history today.

A rebuild that changes the data also renames the observation files, because each name carries a digest of its content. No code or test depends on the names. [data-format.md](data-format.md#history-observations) and [architecture.md](architecture.md#the-saved-history) quote the newest one as an example, and the screenshots in `docs/images/` show the sample data, so bring those up to date in the same change.

The three screenshots are the pages as headless Chrome draws them at a width of 1280 pixels, taken from the local server. On a Mac:

```bash
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless=new --disable-gpu --hide-scrollbars --no-first-run --user-data-dir=/tmp/dashboard-screenshots --window-size=1280,1290 --virtual-time-budget=9000 --screenshot=docs/images/overview.png http://127.0.0.1:8000/
```

`--user-data-dir` gives this Chrome a profile of its own, so a Chrome that is already open is left alone.

| Image | Address | Height |
| --- | --- | --- |
| `overview.png` | `/` | 1290 |
| `common-problems.png` | `/#problems` | 1518 |
| `progress.png` | `/progress.html` | 1690 |

Retake them when the header, a tab that is shown, or the sample data changes.

The generator refuses to run where `data/` holds real data. That is deliberate: in a repository that is in use, there is nothing to rebuild. [sample-data.md](sample-data.md#rebuilding-the-sample-data) describes the options.

## How to add things

**A setting.** Four places, and the tests will tell you if you miss one:

1. `scripts/dashboard_config.py`: add it to `DEFAULTS` (or `REQUIRED`) and check its value in `validate()`, with a message that says what a correct value looks like.
2. `assets/config.js`: the same default, and the same tidying in `normalize()`. `tests/test_config.py` compares the two readers on the same files.
3. [configuration.md](configuration.md): the table, a section, and the "when a change takes effect" table.
4. `dashboard.config.json`, if the template should set it.

**A number from Siteimprove.** Ask for it in `fetch_one()` in the fetch, deciding what "not available" means for it (it is never zero). Put it on the site row. Serve it from the stand-in. Describe it in [data-format.md](data-format.md). If comparisons between dates need it, add it to `normalize()` in `progress_history.py` as well. Then rebuild the sample data.

**A column in the All sites table.** Add it to `KEY_COLUMNS` or `EXTRA_COLUMNS` in `assets/dashboard.js`, add its cell in `renderTable()` in the same position, and add it to `exportCSV()`.

**A reason on the Missing data tab.** Add it to `MISSING` and to `missingReasons()`, and add a line of advice to the "What to do about each reason" list in `index.html`.

**A platform, a hidden tag, another ready line.** These are settings, not code: [configuration.md](configuration.md).

**Guidance for a Siteimprove check.** [guidance.md](guidance.md).

**A tab.** Add the button and the panel to `index.html`, the name to `TABS`, a render function, and a call to it in `renderAll()`. On Progress over time the same four places are in `progress.html` and `assets/progress-page.js`, where the redraw is `render()`.

**A page.** Start from `progress.html`: keep its `<head>`, the password form, the header with the page links, and the scripts `config.js`, `progress-core.js` and `progress-client.js` in that order, followed by your own. Your script calls `ProgressClient.gate(start)` and reads data only through `ProgressClient.load()`. Then:

1. Link the new page in the `page-nav` list of the other pages.
2. Add it to the `cp` line of the deploy, `.github/workflows/pages.yml`. A test fails while a page at the top of the repository is missing from that line.
3. Add its name to the list of pages in `tests/progress-client.test.js`. That test keeps every password form free of field names.
4. Add it to the `cp` commands on this page, and describe it in the README.

## Habits of this code

- **Missing is `null`, never `0`.** In Python that is `None`; on the page it is shown as "—". Every place that adds numbers up first decides which sites have the number at all.
- **Nothing is written until it is complete.** Files are written under a temporary name and renamed. A run that fails halfway leaves the previous file.
- **No new dependencies without a strong reason.** The pipeline has one, the page has none. Someone has to keep this running in five years.
- **Messages say what to do.** An error names the file, the value and, where it can, the fix. Follow the ones that are there.
- **Plain words on the page.** "Last check", not "crawl". "Problem", not "rule violation". The page is read by people who do not work with Siteimprove every day.
- **Python:** type hints on new functions, a docstring that says what the function is for, standard library first. The scripts import each other by plain name, so run them as `python3 scripts/<name>.py`.
- **JavaScript:** classic scripts, no modules and no transpiling. Each file is one function that hangs a single object on `window` (and exports it for Node where tests need it). `const` and arrow functions are fine; anything that needs a build is not.
- **Tests come with the change.** A rule about data gets a test with a small hand-made example that shows the rule, not a snapshot of a large output.
- **Comments say why.** What the code does is in the code.
- **Sample data is invented.** Names under `example.edu`, IDs far outside Siteimprove's range. Never copy a real site into a test, a fixture or a document.

## Taking later changes from the template

Your repository started as a copy of the template. To bring in improvements made to the template since:

```bash
git remote add template <address of the template repository>
```

```bash
git fetch template
```

```bash
git merge template/main --allow-unrelated-histories
```

`--allow-unrelated-histories` is needed only if your repository was created with **Use this template**, which starts a new history. Expect conflicts in the files you made your own:

| File | Keep |
| --- | --- |
| Everything in `data/` | Yours: `git checkout --ours -- data` |
| `dashboard.config.json` | Yours. Then read the template's [configuration.md](configuration.md) for settings that are new. |
| `assets/rule-guidance.js` | Yours, if you edited the guidance. Compare for checks the template has added. |
| `.github/workflows/*.yml` | The template's, with your schedule and time zone put back. |

Run the settings check and the tests after the merge, before you push.

## Before you merge

- [ ] `python3 scripts/dashboard_config.py` passes.
- [ ] Both test commands pass.
- [ ] The changed page was opened and the changed part used, with the keyboard too.
- [ ] No data file changed, unless the change is a rebuild of the sample data.
- [ ] No real site name, address, ID, user name, key or password is in the diff.
- [ ] The documentation says what the code now does: [configuration.md](configuration.md) for settings, [data-format.md](data-format.md) for fields, the folder's README for a new file.
