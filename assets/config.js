// The page's copy of the settings in dashboard.config.json: the dashboard's
// name, the deadline, which Siteimprove tags mean which platform, the ready
// line and so on. docs/configuration.md describes every key.
//
// Works in the browser (window.DashboardConfig) and in Node tests
// (module.exports). The Python scripts read the same file through
// scripts/dashboard_config.py, which is also the checker: it reports every
// mistake in the file. This reader never complains. It fills gaps with the
// same defaults, so for a file the checker accepts both give the same
// settings (tests/test_config.py compares them).
(function (root) {
  "use strict";

  const DEFAULTS = Object.freeze({
    deadline: null,
    refreshLabel: "",
    timezone: "UTC",
    uncategorizedPlatform: "Uncategorized",
    readyLine: Object.freeze({ default: 98 }),
    scanStaleDays: 14,
    trackingStart: null,
    siteimproveAppUrl: "https://my2.us.siteimprove.com",
  });

  const text = value => typeof value === "string" ? value.trim() : "";
  // Tags are compared without regard to case or surrounding spaces.
  const tagList = value => Array.isArray(value)
    ? [...new Set(value.filter(item => text(item)).map(item => item.trim().toLowerCase()))] : [];
  const percent = value => typeof value === "number" && Number.isFinite(value) && value >= 0 && value <= 100;
  function isoDate(value) {
    if (typeof value !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return null;
    const [year, month, day] = value.split("-").map(Number);
    const date = new Date(Date.UTC(year, month - 1, day));
    return date.getUTCFullYear() === year && date.getUTCMonth() === month - 1 && date.getUTCDate() === day ? value : null;
  }

  // Where "Open in Siteimprove" links go: an https address without a path.
  // null turns the links off; anything unusable falls back to the default.
  function appUrl(value) {
    if (value === null) return null;
    const cleaned = text(value).replace(/\/+$/, "").toLowerCase();
    return /^https:\/\/[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?$/.test(cleaned) ? cleaned : DEFAULTS.siteimproveAppUrl;
  }

  // Settings with defaults applied and tags lowercased, whatever was given.
  function normalize(raw) {
    const given = raw && typeof raw === "object" && !Array.isArray(raw) ? raw : {};
    const uncategorizedPlatform = text(given.uncategorizedPlatform) || DEFAULTS.uncategorizedPlatform;
    const platforms = [];
    for (const entry of Array.isArray(given.platforms) ? given.platforms : []) {
      const name = text(entry && entry.name);
      if (!name || platforms.some(platform => platform.name === name)) continue;
      platforms.push({ name, tags: tagList(entry.tags), tagPrefixes: tagList(entry.tagPrefixes) });
    }
    const ready = given.readyLine && typeof given.readyLine === "object" ? given.readyLine : {};
    const overrides = ready.byPlatform && typeof ready.byPlatform === "object" ? ready.byPlatform : {};
    const known = new Set([...platforms.map(platform => platform.name), uncategorizedPlatform]);
    const byPlatform = {};
    for (const [name, value] of Object.entries(overrides)) if (known.has(name) && percent(value)) byPlatform[name] = value;
    return {
      unit: text(given.unit),
      title: text(given.title),
      slug: typeof given.slug === "string" ? given.slug : "",
      deadline: isoDate(given.deadline),
      trackingStart: isoDate(given.trackingStart),
      refreshLabel: text(given.refreshLabel),
      timezone: text(given.timezone) || DEFAULTS.timezone,
      uncategorizedPlatform,
      platforms,
      excludedTags: tagList(given.excludedTags),
      nonAreaTags: tagList(given.nonAreaTags),
      readyLine: { default: percent(ready.default) ? ready.default : DEFAULTS.readyLine.default, byPlatform },
      scanStaleDays: Number.isInteger(given.scanStaleDays) && given.scanStaleDays >= 1 ? given.scanStaleDays : DEFAULTS.scanStaleDays,
      ignoredHosts: tagList(given.ignoredHosts),
      siteimproveAppUrl: appUrl(given.siteimproveAppUrl),
    };
  }

  let current = normalize({});
  const api = {
    DEFAULTS,
    normalize,
    // The settings in use. A new object after every set(), so callers can
    // tell cheaply when they changed.
    get: () => current,
    set(raw) { current = normalize(raw); return current; },
    // Fetch the settings file and start using it.
    async load(url = "dashboard.config.json") {
      const response = await fetch(url, { cache: "no-cache" });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      return api.set(await response.json());
    },
  };
  root.DashboardConfig = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})(typeof window !== "undefined" ? window : globalThis);
