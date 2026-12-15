# assets/

Everything the dashboard page loads: eleven scripts and two style sheets. There is no build step, no framework and no package to install. The files in this folder are what the browser runs, exactly as they are here.

The page loads nothing from any other server: no fonts, no libraries, no analytics.

Back to the [README](../README.md) · [All documentation](../docs/README.md)

(This README is the one file in the folder that is not published with the page.)

## The scripts, in the order the page loads them

`index.html` lists them at the bottom, and the order matters: each file uses only the ones above it.

| File | Gives the page | What it does | Tested in |
| --- | --- | --- | --- |
| [`config.js`](config.js) | `DashboardConfig` | Fetches `dashboard.config.json` and fills in defaults. It never complains: the Python checker does that. | `tests/config.test.js`, `tests/test_config.py` |
| [`progress-core.js`](progress-core.js) | `ProgressCore` | The rules. Which sites are visible, which platform a site has, its areas, its ready line, whether its score is confirmed, how two saved observations compare, which observation is "a month ago". Also the safe CSV cell. | `tests/progress-core.test.js` |
| [`progress-client.js`](progress-client.js) | `ProgressClient` | Decrypts a published data file, unpacks a compressed observation, and words the "refresh failed" and "data is overdue" warnings. | |
| [`progress-widget.js`](progress-widget.js) | `ProgressWidget` | Draws the "Change since …" strip on the Overview. | |
| [`problems-core.js`](problems-core.js) | `ProblemsCore` | The figures behind the Common problems tab: totals for the sites in view, shares, audiences, sort orders, points, the training brief. | `tests/problems-core.test.js` |
| [`siteimprove-links.js`](siteimprove-links.js) | `SiteimproveLinks` | Builds links into the Siteimprove app for a site and for one problem on a site. Off until it is given the app's address. | `tests/siteimprove-links.test.js` |
| [`rule-guidance.js`](rule-guidance.js) | `RuleGuidance` | Text, not code: who fixes each Siteimprove check, where, why and how. Yours to edit: [docs/guidance.md](../docs/guidance.md). | `tests/rule-guidance.test.js` |
| [`site-panel.js`](site-panel.js) | `SitePanel` | The side panel that opens with a site's details. Keeps keyboard focus inside and returns it on closing. | |
| [`site-search.js`](site-search.js) | `SiteSearch` | The search that opens with Ctrl+K or Cmd+K: sites and quick actions, driven by the arrow keys. | |
| [`credits.js`](credits.js) | `Credits` | Credits for the work the dashboard is built on. Not part of the normal interface; the comment at the top of the file says where they appear. Please keep them. | |
| [`dashboard.js`](dashboard.js) | | The page itself: filters, the five tabs, the tables, the downloads and the password screen. Starts everything, at the bottom of the file. | By hand, in the browser |

Five of these touch neither the page nor the network: `config.js` (apart from its `load()`), `progress-core.js`, `problems-core.js`, `siteimprove-links.js` and `rule-guidance.js`. They run unchanged in Node, which is how the tests reach them. **A rule about what a number means belongs in one of them, with a test.** `dashboard.js` decides only how things are shown.

## The style sheets

| File | Holds |
| --- | --- |
| [`site-shell.css`](site-shell.css) | The colours and sizes, as custom properties at the top (`:root`). Then everything shared: the password screen, header, tabs, cards, buttons, pills, tables, bars, the side panel and the search. |
| [`dashboard.css`](dashboard.css) | What only the tabs' content needs: notices, filters, the goal band on the Overview, the change strip, the problem lists and detail, the site table. |

The colours are University of Michigan maize and blue. The pairs were chosen for contrast: body text reaches 7:1 and the borders and markers of controls 3:1. If you change a colour, check the pairs it is used in. A few chart colours are written out in `dashboard.js`: `GROUPS`, the bars in `renderLevels()` and `renderFar()`, and the small charts of a problem.

## How the page starts

All of this is at the bottom of `dashboard.js`:

1. `start()` loads the settings through `DashboardConfig.load()` and writes the name, the ready line and the footer into the page (`applySettings()`).
2. `wire()` attaches every event handler, once.
3. `startGate()` asks for `data/sites.enc.json`.
   - If it is there, the password screen stays up until a password decrypts it. A password already in the session is tried first.
   - If it is not there and the page runs on `localhost`, `127.0.0.1` or `[::1]`, the page switches to the plain files in `data/` and skips the password.
   - If it is not there on any other host, the page stops with an error. It never reads plain data from a public address.
4. `load()` fetches `sites` and `rules`, drops hidden sites, gives each site its platform (`decorate()`), and calls `renderAll()`.

From then on the page works like this: a click changes the `state` object at the top of the file and calls `renderAll()`, which redraws every tab from `state.sites` and the filters. Nothing else is kept in step by hand.

`fetchData(name)` is the one way data is read. It hides the difference between the encrypted files of the published page and the plain files of a local one.

## Where to change common things

| To change | Edit |
| --- | --- |
| The name, deadline, platforms, ready line, hidden tags | Not here: `dashboard.config.json` ([docs/configuration.md](../docs/configuration.md)) |
| Who fixes a problem, and the advice | `rule-guidance.js` ([docs/guidance.md](../docs/guidance.md)) |
| Colours, corner radius | The custom properties at the top of `site-shell.css` |
| The help texts and the glossary | `index.html` |
| What the page shows when it opens | `DEFAULT_LEVELS` and `DEFAULT_SCAN` at the top of `dashboard.js` |
| The score groups (100%, 95%) | `targetGroupOf()` and `GROUPS` in `dashboard.js` |
| The columns of the All sites table and of its download | `KEY_COLUMNS`, `EXTRA_COLUMNS`, `renderTable()` and `exportCSV()` in `dashboard.js` |
| The reasons on the Missing data tab | `MISSING` and `missingReasons()` in `dashboard.js`, and the advice list in `index.html` |
| What counts as ready, visible or confirmed | `progress-core.js`, and its tests |
| The format of links into Siteimprove | `siteimprove-links.js`, and its tests |
| The "Title II" wording | [docs/configuration.md](../docs/configuration.md#wording-that-is-not-a-setting) lists the places |

## When you edit these files

- **Escape what comes from the data.** Site names, addresses and tags are written into the page through `escapeHtml()`. Cells of a download go through `ProgressCore.csvCell()`, which also keeps a spreadsheet from running a cell as a formula.
- **A missing number is `null` and is shown as "—".** Do not let `|| 0` turn it into a zero that reaches the screen.
- **Keep the page usable without a mouse and with a screen reader.** Real buttons, visible focus, a text for everything a colour or a bar says, focus returned to where it was when a panel closes.
- **No build, no dependencies.** Classic scripts that work as they are in a browser from 2023 or later.
- **Reload without the cache** to see an edit: Cmd+Shift+R or Ctrl+Shift+R. On GitHub Pages, browsers may keep the old scripts for about ten minutes after a deploy.

[docs/development.md](../docs/development.md) has the rest: running the page locally, looking at it with other data, trying the password screen, and the tests.
