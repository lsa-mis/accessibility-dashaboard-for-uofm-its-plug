// Pure rules shared by the page and the tests: which sites count, which
// platform a site belongs to, when a site is ready for manual testing, how
// two saved observations are compared, and which site addresses may become
// links. No DOM, no network. Works in the browser (window.ProgressCore) and
// in Node tests (module.exports).
//
// Everything unit-specific comes from dashboard.config.json through
// DashboardConfig (config.js), which must be loaded first.
//
// The snapshot page uses compare() for its "Change since" strip. The
// Progress over time page (progress-page.js) uses compareDates() for its
// totals and issueChanges() for its Issues tab: the same rules, applied date
// by date and check by check.
(function (root) {
  "use strict";
  const Config = root.DashboardConfig || (typeof require === "function" ? require("./config.js") : null);

  // Lookups built from the settings, rebuilt only when the settings change.
  let built = { settings: null };
  function rules() {
    const settings = Config.get();
    if (built.settings !== settings) {
      built = {
        settings,
        excluded: new Set(settings.excludedTags),
        nonArea: new Set(settings.nonAreaTags),
        platforms: settings.platforms.map(p => ({ name: p.name, tags: new Set(p.tags), prefixes: p.tagPrefixes })),
      };
    }
    return built;
  }
  const claims = (platform, tag) => platform.tags.has(tag) || platform.prefixes.some(prefix => tag.startsWith(prefix));

  const numeric = v => typeof v === "number" && Number.isFinite(v) && v >= 0;
  // The sum of one count over some sites, from the sites that have it. Null
  // when there are sites and not one of them has the count: "nobody knows" is
  // not 0. For no sites at all the sum is 0.
  function sumKnown(sites, valueOf) {
    const known = sites.map(valueOf).filter(numeric);
    return known.length || !sites.length ? known.reduce((total, value) => total + value, 0) : null;
  }
  // A site's tags as plain lowercase names: "tag:WordPress" -> "wordpress".
  const labels = s => (s.tags || []).map(t => t.replace(/^tag:/, "").trim().toLowerCase());
  // Sites carrying one of the "excludedTags" are left out of every view.
  const visible = s => { const { excluded } = rules(); return !labels(s).some(t => excluded.has(t)); };
  // A score that can be trusted: confirmed by Siteimprove, from a scan that worked.
  function reliable(s) {
    return visible(s) && numeric(s.target_percentage) && !s.target_estimated &&
      !(s.errors || []).length && ["ok", "stale"].includes(s.scan_status);
  }
  // The first platform in "platforms" with a tag (or tag prefix) on the site.
  function platform(s) {
    const tags = labels(s), { platforms, settings } = rules();
    for (const candidate of platforms) if (tags.some(t => claims(candidate, t))) return candidate.name;
    return settings.uncategorizedPlatform;
  }
  // Tags that say which part of the unit a site belongs to: whatever is left
  // after platform tags, hidden tags and the "nonAreaTags". Original spelling.
  function areaTags(s) {
    const { platforms, nonArea, excluded } = rules();
    return (s.tags || []).map(t => t.replace(/^tag:/, "").trim()).filter(t => {
      const key = t.toLowerCase();
      return key && !nonArea.has(key) && !excluded.has(key) && !platforms.some(p => claims(p, key));
    });
  }
  // Manual-testing handoff line (a program threshold, not a compliance claim):
  // "readyLine" in the settings, one default with optional per-platform values.
  function readyThreshold(s) {
    const line = rules().settings.readyLine;
    return line.byPlatform[platform(s)] ?? line.default;
  }
  const ready = s => reliable(s) && s.target_percentage >= readyThreshold(s);
  function sum(sites, levels, metric) {
    return sites.reduce((total, s) => total + levels.reduce((n, l) => n + s.by_level[l][metric], 0), 0);
  }
  function pair(before, after, count) {
    return { before, after, change: before === null || after === null ? null : after - before, count };
  }
  // Whether a site belongs to an area: one of its area tags, compared without
  // regard to case. The empty name "" stands for sites with no area tag.
  function inArea(s, area) {
    const names = areaTags(s).map(t => t.toLowerCase());
    return area === "" ? names.length === 0 : names.includes(area.toLowerCase());
  }
  // filter: { platform, platforms: [], tags: ["tag:..."], area, search }
  // area: an area tag, "" for sites without one; leave it out for every area.
  function accepts(s, filter) {
    return visible(s) &&
      (!filter.platform || platform(s) === filter.platform) &&
      (!(filter.platforms || []).length || filter.platforms.includes(platform(s))) &&
      (!(filter.tags || []).length || filter.tags.some(t => (s.tags || []).includes(t))) &&
      (typeof filter.area !== "string" || inArea(s, filter.area)) &&
      (!filter.search || `${s.site_name} ${s.url}`.toLowerCase().includes(filter.search.toLowerCase()));
  }
  const selectedSites = (snapshot, filter = {}) => snapshot.sites.filter(s => accepts(s, filter));
  // Site-by-site comparison of two observations. Only sites that are eligible
  // on both dates ("matched") count towards the changes.
  function compare(before, after, filter = {}) {
    const b = new Map(before.sites.filter(visible).map(s => [s.key, s]));
    const a = new Map(after.sites.filter(visible).map(s => [s.key, s]));
    const rows = [...new Set([...b.keys(), ...a.keys()])].map(key => {
      const old = b.get(key), current = a.get(key), site = current || old;
      return {
        key, before: old, after: current, site, platform: platform(site), areas: areaTags(site),
        matched: !!(old?.eligible && current?.eligible),
        reason: !old ? "Added / first observed" : !current ? "No longer observed" :
          !old.eligible || !current.eligible ? [...new Set([...(old.reasons || []), ...(current.reasons || [])])].join("; ") : "",
      };
    }).filter(row => accepts(row.site, filter));
    const matched = rows.filter(r => r.matched);
    const issueRows = matched.filter(r => r.before.issues_reliable && r.after.issues_reliable);
    const pdfRows = matched.filter(r => r.before.pdfs_reliable && r.after.pdfs_reliable);
    const mean = side => matched.length ? matched.reduce((n, r) => n + r[side].target_percentage, 0) / matched.length : null;
    const result = {
      rows, matched: matched.length, total_before: rows.filter(r => r.before).length,
      total_after: rows.filter(r => r.after).length,
      added: rows.filter(r => !r.before).length, removed: rows.filter(r => !r.after).length,
      gaps: rows.filter(r => r.before && r.after && !r.matched).length,
      target: pair(mean("before"), mean("after"), matched.length),
      // Crossings of each site's own ready line, using confirmed targets on
      // both dates; a first observation is never a crossing.
      ready_matched: matched.length,
      newly_ready: matched.length ? matched.filter(r => r.before.target_percentage < readyThreshold(r.before) && r.after.target_percentage >= readyThreshold(r.after)).length : null,
      regressed: matched.length ? matched.filter(r => r.before.target_percentage >= readyThreshold(r.before) && r.after.target_percentage < readyThreshold(r.after)).length : null,
    };
    for (const [name, levels] of [["headline", ["A", "AA", "ARIA"]], ["aaa", ["AAA"]], ["bp", ["BP"]]]) {
      for (const metric of ["issues", "occurrences"]) {
        result[`${name}_${metric}`] = pair(
          issueRows.length ? sum(issueRows.map(r => r.before), levels, metric) : null,
          issueRows.length ? sum(issueRows.map(r => r.after), levels, metric) : null, issueRows.length
        );
      }
    }
    for (const metric of ["pdf_count", "pdfs_with_issues", "pdf_total_issues"]) {
      const eligible = pdfRows.filter(r => numeric(r.before[metric]) && numeric(r.after[metric]));
      result[metric] = pair(
        eligible.length ? eligible.reduce((n, r) => n + r.before[metric], 0) : null,
        eligible.length ? eligible.reduce((n, r) => n + r.after[metric], 0) : null, eligible.length
      );
    }
    return result;
  }
  function datedPair(before, after, value) {
    const oldKeys = new Set(before.map(s => s.key));
    const matched = after.filter(s => oldKeys.has(s.key)).length;
    return {
      ...pair(before.length ? value(before) : null, after.length ? value(after) : null, matched),
      before_count: before.length, after_count: after.length,
      same_sites: before.length > 0 && matched === before.length && matched === after.length,
    };
  }
  // Totals for each date on its own: every eligible site on that date counts,
  // whether or not it was there on the other date.
  function compareDates(before, after, filter = {}) {
    const old = selectedSites(before, filter), current = selectedSites(after, filter);
    const result = compare({ sites: old }, { sites: current });
    const oldKeys = new Set(before.sites.map(s => s.key)), currentKeys = new Set(after.sites.map(s => s.key));
    for (const row of result.rows) {
      if (!row.before && oldKeys.has(row.key)) row.reason = "Outside the start-date filters";
      if (!row.after && currentKeys.has(row.key)) row.reason = "Outside the end-date filters";
    }
    const oldEligible = old.filter(s => s.eligible), currentEligible = current.filter(s => s.eligible);
    const mean = sites => sites.reduce((n, s) => n + s.target_percentage, 0) / sites.length;
    result.target = datedPair(oldEligible, currentEligible, mean);
    result.ready = datedPair(oldEligible, currentEligible, sites => sites.filter(s => s.target_percentage >= readyThreshold(s)).length);
    const oldIssues = oldEligible.filter(s => s.issues_reliable), currentIssues = currentEligible.filter(s => s.issues_reliable);
    for (const [name, levels] of [["headline", ["A", "AA", "ARIA"]], ["aaa", ["AAA"]], ["bp", ["BP"]]]) {
      for (const metric of ["issues", "occurrences"]) {
        result[`${name}_${metric}`] = datedPair(oldIssues, currentIssues, sites => sum(sites, levels, metric));
      }
    }
    for (const metric of ["pdf_count", "pdfs_with_issues", "pdf_total_issues"]) {
      result[metric] = datedPair(
        oldEligible.filter(s => s.pdfs_reliable && numeric(s[metric])),
        currentEligible.filter(s => s.pdfs_reliable && numeric(s[metric])),
        sites => sites.reduce((n, s) => n + s[metric], 0)
      );
    }
    return result;
  }
  // Occurrences per Siteimprove rule on each date. Each date keeps its own
  // verified totals and filters, independent of the other date.
  function issueChanges(before, after, filter = {}) {
    const available = snapshot => {
      const sites = selectedSites(snapshot, filter);
      return { total: sites.length, sites: sites.filter(s => s.eligible && s.issues_reliable && s.rule_occurrences) };
    };
    const old = available(before), current = available(after);
    const oldKeys = new Set(old.sites.map(s => s.key));
    const matched = current.sites.filter(s => oldKeys.has(s.key)).length;
    const totals = new Map();
    for (const [side, data] of [["before", old], ["after", current]]) for (const site of data.sites) {
      for (const [id, n] of Object.entries(site.rule_occurrences)) {
        if (!totals.has(id)) totals.set(id, { before: 0, after: 0, sites_before: 0, sites_after: 0 });
        totals.get(id)[side] += n;
        if (n > 0) totals.get(id)[`sites_${side}`] += 1;
      }
    }
    const info = id => (after.rules || {})[id] || (before.rules || {})[id] || {};
    return {
      before_count: old.sites.length, after_count: current.sites.length,
      before_total: old.total, after_total: current.total,
      matched, same_sites: old.sites.length > 0 && matched === old.sites.length && matched === current.sites.length,
      rules: [...totals].map(([id, t]) => ({
        id, title: info(id).title || `Rule ${id}`, level: info(id).level || "", ...t,
        before: old.sites.length ? t.before : null, after: current.sites.length ? t.after : null,
        sites_before: old.sites.length ? t.sites_before : null, sites_after: current.sites.length ? t.sites_after : null,
        change: old.sites.length && current.sites.length ? t.after - t.before : null,
      })),
    };
  }
  // One entry per reporting date: the last observation collected that day.
  function daily(entries) {
    const dates = new Map();
    for (const e of [...entries].sort((a, b) => a.generated_at.localeCompare(b.generated_at))) dates.set(e.date, e);
    return [...dates.values()].sort((a, b) => a.date.localeCompare(b.date));
  }
  // Entries from a date on: "trackingStart" in the settings unless a date is
  // given. With neither, every entry. Earlier files stay in the archive.
  function since(entries, date = rules().settings.trackingStart) {
    return date ? entries.filter(e => e.date >= date) : [...entries];
  }
  // The newest entry on or before the day that lies one period ("day", "week"
  // or "month") before `latest`; null when the history does not go back that far.
  function baseline(entries, latest, period) {
    const d = new Date(latest.date + "T12:00:00Z");
    if (period === "month") {
      const day = d.getUTCDate();
      d.setUTCDate(1);
      d.setUTCMonth(d.getUTCMonth() - 1);
      const end = new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth() + 1, 0)).getUTCDate();
      d.setUTCDate(Math.min(day, end));
    } else d.setUTCDate(d.getUTCDate() - (period === "week" ? 7 : 1));
    const requested = d.toISOString().slice(0, 10);
    return daily(entries).filter(e => e.date <= requested).at(-1) || null;
  }
  // A CSV cell that a spreadsheet will not run as a formula.
  function csvCell(value) {
    let text = String(value ?? "");
    if (typeof value === "string" && /^[\s]*[=+\-@]/.test(text)) text = "'" + text;
    return `"${text.replace(/"/g, '""')}"`;
  }
  // A site's address when the pages may link to it: an http or https address,
  // trimmed. "" for anything else, such as javascript: or data: in a row of
  // the site export, which the pages then show as text and never as a link.
  function webAddress(url) {
    const text = String(url ?? "").trim();
    try {
      const { protocol } = new URL(text);
      return protocol === "http:" || protocol === "https:" ? text : "";
    } catch (_) {
      return "";
    }
  }
  const api = { numeric, sumKnown, labels, visible, reliable, platform, areaTags, inArea, readyThreshold, ready, compare, compareDates, issueChanges, daily, since, baseline, csvCell, webAddress, pair };
  root.ProgressCore = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})(globalThis);
