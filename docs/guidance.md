# The guidance text

Back to the [README](../README.md) · [All documentation](README.md)

Siteimprove names its checks in its own terms: "Container element is empty", "Role not inside the required context". The Common problems tab turns each one into something a unit can act on: a plain name, who can fix it, where it is fixed, why it matters and what to do.

That text is not data from Siteimprove. It lives in one file, [`assets/rule-guidance.js`](../assets/rule-guidance.js), and it is yours to edit.

**The text that ships with the template is a draft.** It was written as a first pass from Siteimprove's titles and descriptions of the checks. Read it with your accessibility lead before people plan training from it. Who fixes what depends on your platforms and your teams, and the steps should name your tools.

- [Where the text appears](#where-the-text-appears)
- [The file](#the-file)
- [The fields](#the-fields)
- [Audiences](#audiences)
- [Changing an entry](#changing-an-entry)
- [Adding a check](#adding-a-check)
- [A check without an entry](#a-check-without-an-entry)
- [The coverage test](#the-coverage-test)
- [Writing good guidance](#writing-good-guidance)
- [When you have reviewed it](#when-you-have-reviewed-it)

## Where the text appears

| On the page | Field |
| --- | --- |
| The name of a problem, in every list and in the site panel, and on the Issues tab of Progress over time | `plain` |
| The "Who needs training?" cards, the "Who fixes it" label | `audience` |
| The "Fixed in" label, and the training tip (one fix in the theme, or page by page) | `fixedIn` |
| "Why it matters" | `why` |
| "How to fix it" | `fix` |
| The training brief you can copy for a problem | All of them |

Siteimprove's own title is always shown next to the plain name ("Siteimprove check: …"), so nobody loses the link to what Siteimprove calls it.

## The file

A JavaScript file that defines one object. Each check has an entry under its Siteimprove rule ID:

```js
"2": {
  audience: "editors", fixedIn: "Page content",
  plain: "Image has no alt text",
  why: "People who are blind or use screen readers miss whatever information the image carries.",
  fix: [
    "Open the image in the media library or block settings and fill in the Alt text field.",
    "Describe what the image shows or does in a short phrase; skip \"image of\".",
    "If the image is purely decorative, mark it as decorative instead of leaving alt text blank by accident."
  ]
},
```

The template has 59 entries. The sample data uses 57 checks, all of them covered.

The file is loaded by the page as it is: no build, no conversion. After an edit, reload the page without the cache (Cmd+Shift+R or Ctrl+Shift+R).

## The fields

| Field | Allowed | What it is |
| --- | --- | --- |
| The key | A Siteimprove rule ID, in quotes: `"2"` | Which check the entry is for. |
| `audience` | One of the keys of `audiences` at the top of the file | Who can fix it. |
| `fixedIn` | `"Page content"`, `"Site theme"` or `"Uploaded documents"` | Where the fix is made. `"Site theme"` makes the training tip read "one developer or designer fix covers every page"; anything else reads "fixed page by page". |
| `plain` | 1 to 60 characters | The problem in everyday words. It is a label in lists, so keep it short. |
| `why` | A sentence or two | Who is affected, and how. |
| `fix` | 1 to 3 steps | What to do, the most useful step first. |

No HTML in any of them. The page shows the text exactly as typed, so `<strong>` would appear as `<strong>`.

Quotation marks inside a text need a backslash, as in the example: `\"image of\"`.

## Audiences

```js
audiences: {
  editors: "Content editors",
  designers: "Designers",
  developers: "Web developers",
  pdf: "PDF authors"
},
```

The key (lowercase letters only) is what entries use. The name is what the page shows. The cards on the Common problems tab appear in this order, and only for audiences that have at least one problem in view.

The shipped entries use three of the four: 23 for content editors, 29 for web developers and 7 for designers. `pdf` and `"Uploaded documents"` are there for units that add entries for document checks; until an entry uses them they do not show.

To rename an audience, change its name. To add one, for example a vendor who maintains your theme, add a key and a name, then use the key in entries:

```js
vendor: "Theme vendor"
```

To remove one, first move its entries to another audience. The tests stop an entry that names an audience that does not exist.

## Changing an entry

Edit the text, run the check, reload the page:

```bash
node --test tests/rule-guidance.test.js
```

Then open a pull request like any other change. The text is live after the deploy that follows the merge. No refresh is needed, because the guidance is part of the page, not of the data.

## Adding a check

You need the check's rule ID. Three places have it:

- the message of the failing [coverage test](#the-coverage-test), which lists each missing check as `ID (title, Level)`;
- `data/rules.json`: each row has `rule_id`, `title` and `level`;
- the Common problems tab, where a check without an entry is filed under "Not yet categorised" with Siteimprove's title. Find that title in `data/rules.json`.

Then:

1. Add an entry under that ID. The entries are in numeric order; keep it that way.
2. Decide the audience by asking who can actually change the thing. An editor can add alt text. Only someone who works on the theme can fix a heading that the template writes on every page.
3. Write `plain`, `why` and `fix`. Siteimprove's own explanation of the check is the `description` field in `data/rules.json`, and it is a good source.
4. Run `node --test tests/rule-guidance.test.js`.
5. Open the Common problems tab and find the problem under its new name.

An entry for a check that none of your sites fails does no harm. It waits until one does.

## A check without an entry

The dashboard never hides a problem because nobody has written about it. A check without an entry:

- is listed under its Siteimprove title;
- belongs to the audience "Not yet categorised", which gets its own card;
- says "Guidance for this check has not been written yet." and "No steps written yet."

Its counts, sites and points are all there.

If the guidance file fails to load at all, every check is shown this way and the rest of the page works.

## The coverage test

[`tests/rule-guidance.test.js`](../tests/rule-guidance.test.js) runs with the other tests, in the Tests workflow and on your computer. It checks three things:

1. Every audience has a key of lowercase letters and a name.
2. Every entry is complete: a numeric ID, an audience that exists, one of the three `fixedIn` values, a `plain` of 1 to 60 characters, a `why`, 1 to 3 `fix` steps, and no HTML.
3. **Every check in `data/rules.json` has an entry.**

The third can start failing without anyone touching the code. Siteimprove adds checks from time to time, and a check also appears in the data the first night one of your sites fails it. The nightly refresh commits the new data; the next pull request then fails the test with a message like:

```
AssertionError [ERR_ASSERTION]: These checks are in data/rules.json without an entry in assets/rule-guidance.js.
The dashboard lists them under "Not yet categorised" until they have one; docs/guidance.md shows how to add it.

+ [
+   '119 (Some new check, Level A)'
+ ]
- []
```

That failure is the reminder to write the entry. The dashboard itself is fine in the meantime. Add the entry in the pull request that failed, or in one of its own.

If you would rather not have unrelated pull requests stopped by this, delete the third test from the file. You then have to look for the "Not yet categorised" card yourself.

## Writing good guidance

- **Say who is shut out, and how.** "Screen reader users can't tell what to type into the field" persuades. "Fails WCAG 1.3.1" does not.
- **Name the place in the tool.** "Fill in the Alt text field in the media library" is a step. "Provide a text alternative" is a restatement of the problem. Use the names your editors see in your CMS.
- **One action per step, the most effective first.** Most people read only the first.
- **Send theme problems to the people who can change the theme.** Asking two hundred editors to fix what one template writes on every page wastes their time and fixes nothing.
- **Keep `plain` to what is wrong**, in the words someone would use to describe the page: "Image has no alt text", "Link has no text".
- **Do not promise compliance.** The checks are automated. Passing them is progress, not proof.

## When you have reviewed it

Two small edits record that the text is no longer a draft:

- In `assets/rule-guidance.js`, change `draft: true` to `draft: false` and reword the comment at the top of the file. The page does not read this flag; it is a note for the next person.
- In `index.html`, the line under "Who needs training?" says "Guidance is a draft." Remove that sentence.
