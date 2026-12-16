// Checks for assets/siteimprove-links.js: the links from the dashboard into
// the Siteimprove app, and that there are none until the app's address is known.
const { test, beforeEach } = require("node:test");
const assert = require("node:assert/strict");
const L = require("../assets/siteimprove-links.js");

const APP = "https://my2.us.siteimprove.com";
const SITE = 99900100123;   // made up, like every site ID in the sample data
// The two link formats of the Siteimprove app's accessibility pages.
const SITE_ISSUES = `${APP}/Accessibility/${SITE}/NextGen/IssuesOverview/1?conformance=0,1,3&siteTargetIssueKinds=1&wcagVersion=21&pageSegments=&issueKind=1&difficulty=&elementType=&responsibility=&siteTarget.wcagVersion=21&siteTarget.conformanceLevels=0,1,3&siteTarget.issueKinds=1&siteTarget.scoreType=1&exceptTags=&includingTags=&tagFilterType=2`;
const ISSUE_53 = `${APP}/Accessibility/${SITE}/NextGen/Issue/1?ruleId=53&pageSegments=&issueKind=1&tagFilterType=2&conformance=&siteTargetIssueKinds=1&wcagVersion=21&siteTarget.wcagVersion=21&siteTarget.conformanceLevels=0,1,3&siteTarget.issueKinds=1&siteTarget.scoreType=1`;

beforeEach(() => { L.use(APP); });

test("site issue list matches Siteimprove's format and defaults to the site target", () => {
  assert.equal(L.siteIssues({ id: SITE }), SITE_ISSUES);
  assert.equal(L.siteIssues(String(SITE), []), SITE_ISSUES);
  assert.equal(L.siteIssues({ id: SITE }, new Set()), SITE_ISSUES);
});

test("issue page matches Siteimprove's format for each site and rule", () => {
  assert.equal(L.issue({ id: SITE }, 53), ISSUE_53);
  assert.equal(L.issue({ id: 99900100456 }, "57"), ISSUE_53.replace(`/${SITE}/`, "/99900100456/").replace("ruleId=53", "ruleId=57"));
});

test("issue types become Siteimprove's conformance filter", () => {
  assert.equal(L.conformance([]), "0,1,3");
  assert.equal(L.conformance(undefined), "0,1,3");
  assert.equal(L.conformance(["A"]), "0");
  assert.equal(L.conformance(new Set(["ARIA", "A"])), "0,3");
  assert.equal(L.conformance(["BP", "AA", "AA"]), "1,4");
  assert.equal(L.conformance(["A", "AA", "ARIA", "BP"]), "0,1,3,4");
  assert.equal(L.conformance(["unknown"]), "0,1,3", "unknown types fall back to the site target");
  const filtered = L.siteIssues({ id: SITE }, ["BP"]);
  assert.ok(filtered.includes("?conformance=4&"));
  assert.ok(filtered.includes("&siteTarget.conformanceLevels=0,1,3&"), "the site target itself never changes");
});

test("no link without a usable site ID or rule ID", () => {
  assert.equal(L.siteIssues({}), null);
  assert.equal(L.siteIssues({ id: null }), null);
  assert.equal(L.siteIssues({ id: "abc" }), null);
  assert.equal(L.siteIssues(null), null);
  assert.equal(L.issue({ id: SITE }, undefined), null);
  assert.equal(L.issue({ id: SITE }, "53&x=1"), null);
  assert.equal(L.issue({}, 53), null);
});

test("no links at all while the app's address is unknown or switched off", () => {
  // null is what the page passes for sample data and for "siteimproveAppUrl": null.
  for (const address of [null, undefined, "", "   ", 5, {}]) {
    assert.equal(L.use(address), false, JSON.stringify(address));
    assert.equal(L.enabled(), false);
    assert.equal(L.siteIssues({ id: SITE }), null);
    assert.equal(L.issue({ id: SITE }, 53), null);
  }
  assert.equal(L.use(APP), true);
  assert.equal(L.enabled(), true);
  assert.equal(L.issue({ id: SITE }, 53), ISSUE_53, "and back on");
});

test("the app's address is an https address without a path", () => {
  assert.equal(L.use("https://my2.eu.siteimprove.com/"), true, "a trailing slash is ignored");
  assert.ok(L.siteIssues({ id: SITE }).startsWith(`https://my2.eu.siteimprove.com/Accessibility/${SITE}/NextGen/`));
  for (const address of ["http://my2.us.siteimprove.com", "my2.us.siteimprove.com", "https://my2.us.siteimprove.com/Accessibility",
    "https://my2.us.siteimprove.com?x=1", "https://my2.us.siteimprove.com#top", "javascript:alert(1)", "https://two words.example"]) {
    assert.equal(L.use(address), false, address);
    assert.equal(L.siteIssues({ id: SITE }), null, address);
  }
});
