# assets/

Everything the dashboard's two pages load: twelve scripts and three style sheets. There is no build step, no framework and no package to install. The files in this folder are what the browser runs, exactly as they are here.

The pages load nothing from any other server: no fonts, no libraries, no analytics.

Back to the [README](../README.md) · [All documentation](../docs/README.md)

(This README is the one file in the folder that is not published with the page.)

## The scripts, in the order the pages load them

Each page lists its scripts at the bottom, and the order matters: each file uses only the ones above it. `index.html`, the live snapshot, loads eleven of them. `progress.html`, Progress over time, loads eight. Seven are shared.

| File | Loaded by | Gives the page | What it does | Tested in |
| --- | --- | --- | --- | --- |
| [`config.js`](config.js) | Both | `DashboardConfig` | Fetches `dashboard.config.json` and fills in defaults. It never complains: the Python checker does that. | `tests/config.test.js`, `tests/test_config.py` |
| [`progress-core.js`](progress-core.js) | Both | `ProgressCore` | The rules. Which sites are visible, which platform a site has, its areas, its ready line, whether its score is confirmed, which observation is "a month ago". How two saved observations compare: `compare()` for the change strip, `compareDates()` and `issueChanges()` for Progress over time. A sum that stays unknown when no site has the number (`sumKnown()`). Also the safe CSV cell, and which site addresses may become links (`webAddress()`: http and https only). | `tests/progress-core.test.js` |
| [`progress-client.js`](progress-client.js) | Both | `ProgressClient` | The password screen (`gate()`), and the one way to read a data file, encrypted on the published pages and plain on your computer (`load()`). Unpacks a compressed observation, and words the "refresh failed" and "data is overdue" warnings. | `tests/progress-client.test.js` |
| [`progress-widget.js`](progress-widget.js) | Live snapshot | `ProgressWidget` | Draws the "Change since …" strip on the Overview. | |
| [`problems-core.js`](problems-core.js) | Live snapshot | `ProblemsCore` | The figures behind the Common problems tab: totals for the sites in view, shares, audiences, sort orders, points, the training brief. | `tests/problems-core.test.js` |
| [`siteimprove-links.js`](siteimprove-links.js) | Live snapshot | `SiteimproveLinks` | Builds links into the Siteimprove app for a site and for one problem on a site. Off until it is given the app's address. | `tests/siteimprove-links.test.js` |
| [`rule-guidance.js`](rule-guidance.js) | Both | `RuleGuidance` | Text, not code: who fixes each Siteimprove check, where, why and how. Progress over time takes the plain names of the checks from it. Yours to edit: [docs/guidance.md](../docs/guidance.md). | `tests/rule-guidance.test.js` |
| [`site-panel.js`](site-panel.js) | Both | `SitePanel` | The side panel: a site's details on the live snapshot, "Share or export" on Progress over time. Keeps keyboard focus inside and returns it on closing. | |
| [`site-search.js`](site-search.js) | Both | `SiteSearch` | The search that opens with Ctrl+K or Cmd+K: sites and quick actions, driven by the arrow keys. It opens on top of an open side panel. It closes, and gives focus back to where it was, before it runs the chosen action. | |
| [`credits.js`](credits.js) | Both | `Credits` | Credits for the work the dashboard is built on. Not part of the normal interface; the comment at the top of the file says where they appear. Please keep them. | |
| [`dashboard.js`](dashboard.js) | Live snapshot | | The live snapshot itself: filters, the five tabs, the tables and the downloads. Starts the page, at the bottom of the file. | By hand, in the browser |
| [`progress-page.js`](progress-page.js) | Progress | | Progress over time itself: the two dates and their calendar, the four tabs, the trend and the exports. Starts the page, at the bottom of the file. [docs/progress.md](../docs/progress.md) | By hand, in the browser |

Five of these touch neither the page nor the network: `config.js` (apart from its `load()`), `progress-core.js`, `problems-core.js`, `siteimprove-links.js` and `rule-guidance.js`. They run unchanged in Node, which is how the tests reach them. **A rule about what a number means belongs in one of them, with a test.** `dashboard.js` and `progress-page.js` decide only how things are shown.

`progress-client.js` does touch the page and the network. Its test gives it a made-up page and real encryption, because the password screen is the one place where a mistake exposes something.

## The style sheets

| File | Holds |
| --- | --- |
| [`site-shell.css`](site-shell.css) | Both pages. The colours and sizes, as custom properties at the top (`:root`). Then everything shared: the password screen, the header with the links between the pages, tabs, cards, buttons, pills, tables, bars, the side panel and the search. |
| [`dashboard.css`](dashboard.css) | Both pages. What the tabs' content needs: notices, filters, the goal band on the Overview, the change strip, the problem lists and detail, the site table. |
| [`progress.css`](progress.css) | Progress over time only: the date buttons and the calendar, the trend chart, the summary strip and cards, the Areas and Issues tables. |

The colours are University of Michigan maize and blue. The pairs were chosen for contrast: body text reaches 7:1 and the borders and markers of controls 3:1. If you change a colour, check the pairs it is used in. A few chart colours are written out in the scripts: in `dashboard.js`, `GROUPS`, the bars in `renderLevels()` and `renderFar()`, and the small charts of a problem; in `progress-page.js`, the trend line and the "How sites are counted" bar.

## How the pages start

The live snapshot, at the bottom of `dashboard.js`:

1. `start()` loads the settings through `DashboardConfig.load()` and writes the name, the ready line and the footer into the page (`applySettings()`).
2. `wire()` attaches every event handler, once.
3. `ProgressClient.gate(load)` asks for `data/sites.enc.json`.
   - If it is there, the password screen stays up until a password decrypts it. A password already in the session is tried first.
   - If it is not there and the page runs on `localhost`, `127.0.0.1` or `[::1]`, the page switches to the plain files in `data/` and skips the password.
   - If it is not there on any other host, the page stops with an error. It never reads plain data from a public address.
4. `load()` fetches `sites` and `rules`, drops hidden sites, gives each site its platform (`decorate()`), and calls `renderAll()`.

From then on the page works like this: a click changes the `state` object at the top of the file and calls `renderAll()`, which redraws every tab from `state.sites` and the filters. Nothing else is kept in step by hand. Because a redraw replaces most buttons, `renderAll()` first notes which control has keyboard focus and afterwards focuses its replacement (`keepFocus()`).

Progress over time does the same at the bottom of `progress-page.js`: `boot()` loads the settings and attaches the handlers, `ProgressClient.gate(start)` handles the password, and `start()` reads the history index and draws the comparison of the last month. Its redraw is `render()`.

`ProgressClient.load(name)` is the one way either page reads data. It hides the difference between the encrypted files of the published pages and the plain files of a local copy.

### The password screen

`progress-client.js` holds it for both pages, and three rules in it must survive any change:

- **The browser never submits the password form.** The script takes over the form as soon as it is loaded, before the settings or the data have arrived, and always cancels the browser's own submission. The password field has no `name`, so even a submission that slipped through would carry nothing into the address.
- **A password is checked against a file asked for at that moment,** never against one the page kept from when it opened. A deploy may have happened in between. The password is read from the box once, and that same password is the one kept for the session: the box stays editable while the key is made.
- **Each file is opened with a key made from the salt that the file itself states.** Every deploy uses a new salt, and a page can stay open across a deploy. One key is made for each deploy the page meets, however many files ask for it.

## Where to change common things

| To change | Edit |
| --- | --- |
| The name, deadline, platforms, ready line, hidden tags | Not here: `dashboard.config.json` ([docs/configuration.md](../docs/configuration.md)) |
| Who fixes a problem, and the advice | `rule-guidance.js` ([docs/guidance.md](../docs/guidance.md)) |
| Colours, corner radius | The custom properties at the top of `site-shell.css` |
| The help texts and the glossary | `index.html`, `progress.html` |
| What the live snapshot shows when it opens | `DEFAULT_LEVELS` and `DEFAULT_SCAN` at the top of `dashboard.js` |
| What Progress over time opens on, and its shortcuts | `start()` and `periodStart()` in `progress-page.js` |
| The filters of the Sites and Issues tabs of Progress over time | `SITE_FILTERS` and `ISSUE_FILTERS` in `progress-page.js` |
| How two dates are compared | `compare()`, `compareDates()` and `issueChanges()` in `progress-core.js`, and its tests |
| The score groups (100%, 95%) | `targetGroupOf()` and `GROUPS` in `dashboard.js` |
| The columns of the All sites table and of its download | `KEY_COLUMNS`, `EXTRA_COLUMNS`, `renderTable()` and `exportCSV()` in `dashboard.js` |
| The reasons on the Missing data tab | `MISSING` and `missingReasons()` in `dashboard.js`, and the advice list in `index.html` |
| What counts as ready, visible or confirmed | `progress-core.js`, and its tests |
| The format of links into Siteimprove | `siteimprove-links.js`, and its tests |
| The "Title II" wording | [docs/configuration.md](../docs/configuration.md#wording-that-is-not-a-setting) lists the places |

## When you edit these files

- **Escape what comes from the data.** Site names, addresses and tags are written into the page through `escapeHtml()`. Cells of a download go through `ProgressCore.csvCell()`, which also keeps a spreadsheet from running a cell as a formula. A site's address becomes a link only through `ProgressCore.webAddress()`, which lets through http and https and nothing else.
- **A missing number is `null` and is shown as "—".** Do not let `|| 0` turn it into a zero that reaches the screen. To add a number up over sites, use `ProgressCore.sumKnown()`: it gives `null` when no site has the number.
- **Keep the pages usable without a mouse and with a screen reader.** Real buttons, visible focus, a text for everything a colour or a bar says. Focus stays on a control after it was used, moves to the heading of what a click opened further down the page, and returns to where it was when a panel closes. A button that disappears once used ("Clear filters", "Show all") hands focus on before it goes: [docs/development.md](../docs/development.md#working-on-the-page) says how each page does it.
- **Read data through `ProgressClient.load()` only,** and leave the password to `ProgressClient.gate()`.
- **No build, no dependencies.** Classic scripts that work as they are in a browser from 2023 or later.
- **Reload without the cache** to see an edit: Cmd+Shift+R or Ctrl+Shift+R. On GitHub Pages, browsers may keep the old scripts for about ten minutes after a deploy.

[docs/development.md](../docs/development.md) has the rest: running the page locally, looking at it with other data, trying the password screen, and the tests.
