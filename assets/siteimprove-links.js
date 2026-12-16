// Links into the Siteimprove app: a site's issue list, and one issue
// (Siteimprove check) on one site, in the address format of Siteimprove's
// "NextGen" accessibility pages. Works in the browser
// (window.SiteimproveLinks) and in Node tests (module.exports).
//
// Where the app lives comes from "siteimproveAppUrl" in
// dashboard.config.json (https://my2.us.siteimprove.com for an account on
// Siteimprove's US service). The page hands it to use() once the data has
// loaded, and hands over null for sample data, whose made-up site numbers
// would open nothing. Until use() is given an address, and whenever it is
// given none, siteIssues() and issue() return null and the page shows no
// links.
//
// The site number in the links is the dashboard's site ID, the ID the
// Siteimprove API returns. appSiteId() is the one place to change if the app
// needs a different number.
(function (root) {
  "use strict";

  // Siteimprove's conformance codes. The site target (Level A, AA and ARIA)
  // is 0,1,3. Best practices are taken to be 4, after A, AA, AAA and ARIA,
  // the order Siteimprove lists them in (not yet confirmed).
  const CONFORMANCE = { A: 0, AA: 1, AAA: 2, ARIA: 3, BP: 4 };
  const TARGET_CONFORMANCE = "0,1,3";

  let app = null; // "https://my2.us.siteimprove.com/Accessibility/", or null for no links

  // Set where the Siteimprove app lives ("https://my2.us.siteimprove.com"),
  // or pass null to turn the links off. Returns whether links are on.
  function use(address) {
    const cleaned = typeof address === "string" ? address.trim().replace(/\/+$/, "") : "";
    app = /^https:\/\/[^\s/?#]+$/i.test(cleaned) ? `${cleaned}/Accessibility/` : null;
    return app !== null;
  }
  const enabled = () => app !== null;

  const digits = value => {
    const text = String(value ?? "").trim();
    return /^\d+$/.test(text) ? text : null;
  };

  // The number Siteimprove uses for the site: a site object or a bare ID.
  function appSiteId(site) {
    return digits(site && typeof site === "object" ? site.id : site);
  }

  // Issue types to Siteimprove's conformance filter, e.g. ["BP"] -> "4".
  // No types (or none Siteimprove knows) gives the site target, "0,1,3".
  function conformance(levels) {
    const codes = [...new Set([...(levels || [])].map(level => CONFORMANCE[level]))]
      .filter(code => code !== undefined).sort((a, b) => a - b);
    return codes.length ? codes.join(",") : TARGET_CONFORMANCE;
  }

  // The site's issues in Siteimprove, filtered to `levels` (default: the site target).
  function siteIssues(site, levels) {
    const id = appSiteId(site);
    if (!app || !id) return null;
    return `${app}${id}/NextGen/IssuesOverview/1?conformance=${conformance(levels)}&siteTargetIssueKinds=1&wcagVersion=21` +
      "&pageSegments=&issueKind=1&difficulty=&elementType=&responsibility=&siteTarget.wcagVersion=21" +
      "&siteTarget.conformanceLevels=0,1,3&siteTarget.issueKinds=1&siteTarget.scoreType=1&exceptTags=&includingTags=&tagFilterType=2";
  }

  // One issue (Siteimprove rule ID) on one site.
  function issue(site, ruleId) {
    const id = appSiteId(site), rule = digits(ruleId);
    if (!app || !id || !rule) return null;
    return `${app}${id}/NextGen/Issue/1?ruleId=${rule}&pageSegments=&issueKind=1&tagFilterType=2&conformance=` +
      "&siteTargetIssueKinds=1&wcagVersion=21&siteTarget.wcagVersion=21&siteTarget.conformanceLevels=0,1,3" +
      "&siteTarget.issueKinds=1&siteTarget.scoreType=1";
  }

  const api = { use, enabled, siteIssues, issue, conformance, appSiteId, CONFORMANCE };
  root.SiteimproveLinks = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})(typeof window !== "undefined" ? window : globalThis);
