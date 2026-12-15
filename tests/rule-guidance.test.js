// Checks for assets/rule-guidance.js: every entry is complete, and every
// Siteimprove check in data/rules.json has one. docs/guidance.md explains the
// fields and how to add an entry.
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const RuleGuidance = require("../assets/rule-guidance.js");

const AUDIENCES = Object.keys(RuleGuidance.audiences);
const FIXED_IN = ["Page content", "Site theme", "Uploaded documents"];
const RULES_FILE = path.join(__dirname, "..", "data", "rules.json");

test("audiences have a name each", () => {
  assert.ok(AUDIENCES.length > 0);
  for (const [key, name] of Object.entries(RuleGuidance.audiences)) {
    assert.match(key, /^[a-z]+$/, `audience key ${key}`);
    assert.ok(typeof name === "string" && name.trim(), `audience ${key} needs a name`);
  }
});

test("every guidance entry is complete", () => {
  const entries = Object.entries(RuleGuidance.rules);
  assert.ok(entries.length > 0);
  for (const [id, g] of entries) {
    assert.match(id, /^\d+$/, `"${id}" is not a Siteimprove rule id`);
    assert.ok(AUDIENCES.includes(g.audience), `rule ${id}: audience "${g.audience}" is not one of ${AUDIENCES.join(", ")}`);
    assert.ok(FIXED_IN.includes(g.fixedIn), `rule ${id}: fixedIn "${g.fixedIn}" is not one of ${FIXED_IN.join(", ")}`);
    assert.ok(typeof g.plain === "string" && g.plain.trim() && g.plain.length <= 60, `rule ${id}: plain must be 1 to 60 characters`);
    assert.ok(typeof g.why === "string" && g.why.trim(), `rule ${id}: why is empty`);
    assert.ok(Array.isArray(g.fix) && g.fix.length >= 1 && g.fix.length <= 3, `rule ${id}: fix needs 1 to 3 steps`);
    for (const step of g.fix) assert.ok(typeof step === "string" && step.trim(), `rule ${id}: empty fix step`);
    // The page writes these as text, so tags would show up as typed.
    for (const text of [g.plain, g.why, ...g.fix]) assert.ok(!/<[a-z]/i.test(text), `rule ${id}: contains HTML`);
  }
});

test("every check in data/rules.json has guidance", { skip: !fs.existsSync(RULES_FILE) && "there is no data/rules.json yet" }, () => {
  const { rules } = JSON.parse(fs.readFileSync(RULES_FILE, "utf8"));
  assert.ok(rules.length > 0);
  const missing = rules.filter(rule => !RuleGuidance.rules[String(rule.rule_id)])
    .map(rule => `${rule.rule_id} (${rule.title || "no title"}, Level ${rule.level || "?"})`);
  assert.deepEqual(missing, [],
    "These checks are in data/rules.json without an entry in assets/rule-guidance.js. The dashboard lists them under " +
    '"Not yet categorised" until they have one; docs/guidance.md shows how to add it.');
});
