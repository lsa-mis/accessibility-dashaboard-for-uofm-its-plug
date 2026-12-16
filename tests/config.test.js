// Checks for assets/config.js, the page's reader of dashboard.config.json.
// That it arrives at the same settings as the checker
// (scripts/dashboard_config.py) is compared in tests/test_config.py.
const { test, beforeEach, afterEach } = require("node:test");
const assert = require("node:assert/strict");
const Config = require("../assets/config.js");

const MINIMAL = { unit: "Unit", title: "Title", slug: "unit", platforms: [{ name: "WordPress", tags: ["WP"] }] };
const realFetch = globalThis.fetch;

beforeEach(() => { Config.set({}); });
afterEach(() => { globalThis.fetch = realFetch; });

test("before any file is loaded the settings are empty but usable", () => {
  assert.deepEqual(Config.get(), {
    unit: "", title: "", slug: "", deadline: null, trackingStart: null, refreshLabel: "", timezone: "UTC",
    uncategorizedPlatform: "Uncategorized", platforms: [], excludedTags: [], nonAreaTags: [],
    readyLine: { default: 98, byPlatform: {} }, scanStaleDays: 14, ignoredHosts: [],
    siteimproveAppUrl: "https://my2.us.siteimprove.com",
  });
});

test("set() starts using new settings, and get() tells callers when they changed", () => {
  const first = Config.get();
  assert.equal(Config.get(), first, "the same object until the settings change");
  const second = Config.set(MINIMAL);
  assert.equal(Config.get(), second);
  assert.notEqual(second, first);
  assert.equal(second.title, "Title");
  assert.notEqual(Config.set(MINIMAL), second, "a new object after every set(), even with the same file");
});

test("values are tidied the way the checker tidies them", () => {
  const settings = Config.normalize({
    ...MINIMAL, unit: "  History Department ", refreshLabel: " every night ",
    platforms: [
      { name: "WordPress", tags: ["WordPress", " WP ", "wp"], tagPrefixes: ["WP-"] },
      { name: " Drupal ", tags: ["Drupal"], _note: "notes are ignored" },
      { name: "WordPress", tags: ["again"] },
    ],
    excludedTags: ["Test Sites", "test sites", "Development"],
    readyLine: { default: 97.5, byPlatform: { Drupal: 93, Joomla: 90 } },
    ignoredHosts: ["Login.Example.edu"],
  });
  assert.equal(settings.unit, "History Department");
  assert.equal(settings.refreshLabel, "every night");
  assert.deepEqual(settings.platforms, [
    { name: "WordPress", tags: ["wordpress", "wp"], tagPrefixes: ["wp-"] },
    { name: "Drupal", tags: ["drupal"], tagPrefixes: [] },
  ], "tags lowercased without repeats; a platform listed twice is taken once");
  assert.deepEqual(settings.excludedTags, ["test sites", "development"]);
  assert.deepEqual(settings.readyLine, { default: 97.5, byPlatform: { Drupal: 93 } }, "a line for an unknown platform is dropped");
  assert.deepEqual(settings.ignoredHosts, ["login.example.edu"]);
});

test("whatever the file holds, the page gets usable settings", () => {
  const empty = Config.normalize({});
  for (const junk of [null, undefined, 5, "text", [], [MINIMAL]]) {
    assert.deepEqual(Config.normalize(junk), empty, JSON.stringify(junk));
  }
  const settings = Config.normalize({
    unit: 5, title: null, slug: ["x"], deadline: "2027-02-30", trackingStart: 20261105, timezone: "",
    uncategorizedPlatform: "  ", platforms: [null, 5, {}, { name: "" }, { name: "Drupal", tags: "Drupal", tagPrefixes: [7, "", "D-"] }],
    excludedTags: "Test Sites", nonAreaTags: [null, " Unit "], readyLine: [], scanStaleDays: 0, ignoredHosts: {},
  });
  assert.deepEqual(settings, {
    ...empty, platforms: [{ name: "Drupal", tags: [], tagPrefixes: ["d-"] }], nonAreaTags: ["unit"],
  });
  for (const [given, expected] of [[{ default: 101 }, 98], [{ default: -1 }, 98], [{ default: "98" }, 98], [{ default: 0 }, 0], [{ default: 100 }, 100]]) {
    assert.equal(Config.normalize({ readyLine: given }).readyLine.default, expected, JSON.stringify(given));
  }
  for (const [given, expected] of [[1, 1], [30, 30], [20.5, 14], ["21", 14], [-3, 14]]) {
    assert.equal(Config.normalize({ scanStaleDays: given }).scanStaleDays, expected, JSON.stringify(given));
  }
});

test("dates must be real calendar days", () => {
  assert.equal(Config.normalize({ deadline: "2027-04-24" }).deadline, "2027-04-24");
  assert.equal(Config.normalize({ trackingStart: "2028-02-29" }).trackingStart, "2028-02-29", "a leap day");
  for (const value of ["2027-02-29", "2027-13-01", "2027-4-24", "April 24, 2027", "", null, 20270424]) {
    assert.equal(Config.normalize({ deadline: value }).deadline, null, JSON.stringify(value));
  }
});

test("Siteimprove app address: tidied, null kept, anything unusable replaced by the default", () => {
  const app = value => Config.normalize({ siteimproveAppUrl: value }).siteimproveAppUrl;
  assert.equal(app("https://my2.EU.siteimprove.com/"), "https://my2.eu.siteimprove.com");
  assert.equal(app(null), null, "null means no links into Siteimprove");
  for (const value of [undefined, "", "my2.us.siteimprove.com", "http://my2.us.siteimprove.com", "https://my2.us.siteimprove.com/Accessibility", 5]) {
    assert.equal(app(value), Config.DEFAULTS.siteimproveAppUrl, JSON.stringify(value));
  }
});

test("load() fetches the settings file and starts using it", async () => {
  const asked = [];
  globalThis.fetch = async (url, options) => { asked.push([url, options]); return { ok: true, json: async () => MINIMAL }; };
  const loaded = await Config.load();
  assert.deepEqual(asked, [["dashboard.config.json", { cache: "no-cache" }]], "never a stale copy");
  assert.equal(loaded.title, "Title");
  assert.equal(Config.get(), loaded);
  await Config.load("other/settings.json");
  assert.equal(asked[1][0], "other/settings.json");
});

test("load() keeps the settings in use when the file cannot be fetched", async () => {
  const before = Config.set(MINIMAL);
  globalThis.fetch = async () => ({ ok: false, status: 404 });
  await assert.rejects(Config.load(), /HTTP 404/);
  assert.equal(Config.get(), before);
});
