"""A made-up Siteimprove account: where the template's sample data comes from.

Nothing in this file describes a real website. The sites, addresses and
numbers are invented, and every address is on example.edu. What is real is
the shape: the account behaves the way a Siteimprove account does, including
the awkward cases the pipeline has to cope with.

    Kind of site                       What the pipeline should do with it
    ---------------------------------  ------------------------------------
    scanned, with a score              the normal case
    never scanned (400 everywhere)     "Never scanned", no numbers, not zero
    last scan found 0 pages            "Last check failed"
    scan running right now             "Check in progress"
    not scanned for weeks              "Not checked recently"
    score but no target yet (0, 0)     target estimated from similar sites
    PDF list answers 404               PDF counts unavailable, not zero
    spelling module not licensed       spelling counts unavailable
    in the export without tags         shown under the uncategorized platform
    created after the last export      in the API only: untagged for now
    in the export, not in the API      listed from the export, no numbers
    a sign-in page listed as a site    dropped everywhere
    tagged as a test or dev site       hidden everywhere

The account also changes over time. Over the weeks before `end`, some sites
are repaired a little every week, some in one release, some get worse, a few
are added and one is retired, so a history built from it has something to
compare. Ask for the account as it stood at any moment:

    portfolio = Portfolio(end=date(2027, 1, 12))
    portfolio.listing(when)            # what GET /sites returns
    portfolio.issues(site, when)       # one site's confirmed issues
    portfolio.passed(site, when)       # how often each check passed on it
    portfolio.export_bytes(when)       # the site export, as Siteimprove writes it

Scores follow the arithmetic the dashboard relies on for "points you can
gain" (docs/points.md). Every check a site fails takes points off its score,
more the larger the share of its elements that fail; the site's target score
is what it would score with every Level A, AA and ARIA problem fixed. So the
points the fetch works out for a sample site add up to the gap between its
score and its target score, except on the few sites given a mismatch on
purpose, because real accounts have those too.

scripts/stand_in_api.py serves this account over HTTP and
scripts/make_sample_data.py turns it into the files in data/. The same seed,
size and end date always give the same account. docs/sample-data.md has the
full description.
"""

from __future__ import annotations

import math
import random
import re
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone
from typing import Any, NamedTuple

DEFAULT_SEED = 1817
DEFAULT_SITES = 120
DEFAULT_WEEKS = 16
# Room for one of each special kind plus a few ordinary sites, and no more
# sites than there are invented names.
MINIMUM_SITES = 30
MAXIMUM_SITES = 300

# Tags the sample sites carry. They match the platforms, excluded tags and
# non-area tags in the dashboard.config.json the template ships with.
UNIT_TAG = "Example Unit"
PLATFORM_TAGS = {
    # platform: (share of ordinary sites, [(tag, share of that platform's sites)])
    "WordPress": (0.48, [("WordPress", 0.70), ("WP", 0.12), ("WP-Courses", 0.10), ("WP-Labs", 0.08)]),
    "Drupal": (0.22, [("Drupal", 1.0)]),
    "Google Sites": (0.16, [("Google Sites", 0.8), ("Google-Sites", 0.2)]),
    "Custom apps": (0.14, [("Custom Apps", 1.0)]),
}
HOSTING_TAGS = ("Cloud Hosting", "On-Premises")
HIDDEN_TAGS = ("Test Sites", "Test Sites", "Test Sites", "Development", "Development")

# The site export leaves this text in "Users with access" when it covers
# many sites. The sample export never holds a person's name.
USERS_PLACEHOLDER = "Too many sites selected, narrow your selection to get access detail"
EXPORT_COLUMNS = (
    "Site ID", "Site name", "Site URL", "Has Content site", "Has Analytics site", "Number of tags", "Tags",
    "Number of users with access", "Users with access", "Pages crawled in last scan",
    "Pages stored in content site", "Page visits last month", "Site creation date",
)
# A site is exported some days before a collection runs, so the newest site
# is in the API before it is in the export.
EXPORT_LAG = timedelta(days=9)
# A new site has no scan results for its first days.
FIRST_SCAN_AFTER = timedelta(days=6)

AREAS = {
    # area tag: (share of sites, names)
    "Humanities": (0.22, None),
    "Natural Sciences": (0.22, None),
    "Social Sciences": (0.20, None),
    "Research": (0.16, (
        "Soil Ecology Lab", "River Systems Lab", "Language Acquisition Lab", "Tidal Energy Group",
        "Center for Survey Methods", "Polar Ice Archive", "Urban Heat Study", "Bird Migration Project",
        "Digital Manuscripts Project", "Coastal Erosion Lab", "Early Music Archive", "Pollinator Census",
        "Quantum Materials Group", "Oral History Collection", "Memory and Aging Lab", "Seed Bank Catalog",
        "Volcano Monitoring Group", "Election Data Archive", "Night Sky Survey", "Glacier Mapping Project",
        "Wetland Restoration Study", "Dialect Atlas", "Fossil Pollen Database", "Machine Translation Lab",
        "Household Finance Panel", "Lake Sediment Core Lab", "Museum of Scientific Instruments", "Lichen Collection",
        "Insect Collection", "Planetarium",
    )),
    "Student Services": (0.10, (
        "Academic Advising", "Transfer Student Center", "Study Abroad Office", "Peer Tutoring", "Honors Program",
        "First-Year Seminars", "Writing Help Desk", "Career Exploration", "Scholarships and Aid",
        "Student Organizations", "Internship Program", "Language Tutoring Room", "Math Help Room",
        "Welcome Week", "Graduation Day", "Undergraduate Research Opportunities", "Graduate Student Handbook",
        "Course Guide", "Degree Requirements", "Science Study Hall",
    )),
    "Administration": (0.10, (
        "Dean's Office", "Facilities Requests", "Budget Office", "Faculty Affairs", "Events Calendar",
        "Staff Handbook", "Room Scheduling", "Human Resources", "Communications Office", "Building Services",
        "Research Administration", "Information Technology", "Safety and Compliance", "Purchasing",
        "Space Planning", "Faculty Search", "Annual Report", "Strategic Plan", "Newsroom", "Giving",
    )),
}
SUBJECTS = {
    "Humanities": ("History", "Philosophy", "Classics", "Linguistics", "Comparative Literature", "Art History",
                   "Musicology", "Religious Studies", "Medieval Studies", "Film Studies", "Creative Writing",
                   "Folklore"),
    "Natural Sciences": ("Chemistry", "Physics", "Astronomy", "Geology", "Marine Biology", "Botany", "Mathematics",
                         "Statistics", "Ecology", "Atmospheric Science", "Microbiology", "Paleontology"),
    "Social Sciences": ("Economics", "Sociology", "Anthropology", "Political Science", "Psychology", "Geography",
                        "Urban Studies", "Demography", "Communication", "Public Policy", "Archaeology",
                        "Cognitive Science"),
}
SUBJECT_SITES = ("Department of {}", "{} Graduate Program", "{} Undergraduate Advising", "{} Alumni Network",
                 "{} Seminar Series", "{} Summer Institute", "{} Student Association", "{} Colloquium")
PDF_TITLES = ("Annual report", "Course syllabus", "Meeting minutes", "Travel reimbursement form", "Newsletter",
              "Safety manual", "Program handbook", "Event flyer", "Field trip waiver", "Budget summary")


class Rule(NamedTuple):
    """One Siteimprove accessibility check, with how it tends to show up."""

    id: int
    level: str          # A, AA, AAA, ARIA or BP (best practice)
    difficulty: int     # Siteimprove's 1 (easy) to 4 (hard)
    where: str          # "theme": on nearly every page of a site; "content": on some pages
    share: float        # how common it is across sites, 0 to 1
    density: float      # typical occurrences on a page that has it
    title: str
    description: str


# Siteimprove's check ids and titles, so the guidance in assets/rule-guidance.js
# lines up with the sample data. The descriptions are written for this file.
RULES = (
    Rule(1, "A", 1, "content", .06, 1, "Page missing a title",
         "The page has no title element, so browser tabs and screen readers have nothing to announce."),
    Rule(2, "A", 1, "content", .42, 2.5, "Image missing a text alternative",
         "An image has no alt attribute, so its content is lost to people who cannot see it."),
    Rule(4, "A", 3, "theme", .05, 1, "Page language has not been identified",
         "The html element has no lang attribute, so screen readers may pick the wrong pronunciation."),
    Rule(7, "AA", 3, "content", .03, 1, "Content language not recognized",
         "A lang attribute on part of the page holds a value that is not a known language code."),
    Rule(8, "A", 3, "theme", .22, 1.5, "Form field missing a label",
         "A form control has no label that assistive technology can read out."),
    Rule(9, "A", 3, "theme", .02, 1, "Page refreshes or redirects without warning (within 20 hours)",
         "The page reloads or moves the visitor elsewhere on a timer they cannot stop."),
    Rule(10, "AA", 4, "theme", .08, 1.2, "Autocomplete does not work as intended",
         "A form field's autocomplete attribute holds a value browsers do not recognise."),
    Rule(11, "A", 3, "content", .30, 2, "Link missing a text alternative",
         "A link has no text, so a screen reader announces only that there is a link."),
    Rule(12, "A", 3, "theme", .20, 1.5, "Button missing a text alternative",
         "A button has no text or label saying what it does."),
    Rule(13, "A", 2, "content", .22, 1.2, "Inline frame missing a text alternative",
         "An embedded frame has no title describing what it contains."),
    Rule(14, "A", 3, "theme", .12, 1.5, "Visible label and accessible name do not match",
         "The name assistive technology reads for a control differs from the text shown on it."),
    Rule(16, "A", 3, "theme", .08, 1.5, "Required ARIA attribute is missing",
         "An element has a role that needs a further ARIA attribute, and the attribute is absent."),
    Rule(17, "A", 4, "theme", .14, 2, "Hidden element has focusable content",
         "Content hidden from assistive technology can still be reached with the Tab key."),
    Rule(18, "ARIA", 4, "theme", .18, 2, "ARIA attribute unsupported or prohibited",
         "An ARIA attribute is used on an element whose role does not allow it."),
    Rule(19, "ARIA", 3, "theme", .10, 1.5, "Invalid state or property",
         "An ARIA state or property holds a value outside the ones it may take."),
    Rule(20, "ARIA", 3, "theme", .03, 1, "ARIA attribute does not exist",
         "An attribute starts with aria- but is not part of the ARIA specification."),
    Rule(21, "BP", 4, "theme", .04, 1, "Some roles are invalid",
         "A role attribute lists several roles and at least one of them is not a real role."),
    Rule(28, "A", 3, "theme", .04, 1, "Image button missing a text alternative",
         "An image used as a button has no alt text saying what the button does."),
    Rule(40, "ARIA", 3, "theme", .30, 2, "Page region missing an accessible name",
         "A region or repeated landmark has no name to tell it apart from the others."),
    Rule(41, "AAA", 3, "content", .55, 3, "Links on the same page with the same text alternative",
         "Several links on a page read the same but lead to different places."),
    Rule(42, "A", 3, "theme", .09, 3, "Role not inside the required context",
         "An element's role only makes sense inside a parent role that is missing."),
    Rule(43, "A", 3, "content", .10, 2, "Vector image missing a text alternative",
         "An SVG image has no accessible name describing it."),
    Rule(45, "A", 2, "content", .04, 3, "Table headers aren't referenced correctly",
         "A table cell's headers attribute points to cells that are not in the same table."),
    Rule(46, "A", 2, "content", .07, 2, "No data cells assigned to table header",
         "A table header cell has no data cells that belong to it."),
    Rule(47, "AA", 3, "theme", .04, 1, "Page zoom is restricted",
         "The viewport setting stops visitors from zooming in on a phone or tablet."),
    Rule(53, "BP", 2, "content", .35, 1.5, "Headings are not structured",
         "Heading levels are skipped, so the outline of the page is hard to follow."),
    Rule(57, "ARIA", 4, "theme", .40, 6, "Text not included in an ARIA landmark",
         "Text sits outside every landmark, so landmark navigation passes over it."),
    Rule(59, "BP", 1, "content", .10, 1, "Page missing headings",
         "The page has no headings to navigate by."),
    Rule(60, "BP", 3, "theme", .06, 1.2, "Grouped form controls missing an accessible name",
         "A group of related form controls has no name describing the group."),
    Rule(61, "BP", 2, "content", .28, 1, "Page does not start with a level 1 heading",
         "The first heading on the page is not a level 1 heading."),
    Rule(62, "A", 2, "theme", .55, 6, "Links are not clearly identifiable",
         "Links inside text are set apart from it by colour alone."),
    Rule(63, "A", 2, "content", .03, 1, "Object missing a text alternative",
         "An embedded object has no text alternative."),
    Rule(64, "A", 2, "content", .20, 1.3, "Empty headings",
         "A heading element holds no text."),
    Rule(66, "AAA", 2, "theme", .92, 14, "Color contrast does not meet enhanced requirement",
         "Text and its background differ by less than the enhanced contrast ratio."),
    Rule(67, "A", 1, "content", .08, 1.5, "Decorative image is exposed to assistive technologies",
         "An image marked as decoration is still announced by screen readers."),
    Rule(68, "A", 3, "theme", .26, 1.5, "Container element is empty",
         "A list, menu or similar container holds none of the items its role requires."),
    Rule(69, "AA", 2, "theme", .50, 5, "Color contrast does not meet minimum requirement",
         "Text and its background differ by less than the minimum contrast ratio."),
    Rule(70, "BP", 2, "theme", .18, 2.5, "HTML element is deprecated or obsolete",
         "The page uses an element that is no longer part of HTML."),
    Rule(71, "AAA", 2, "content", .10, 2, "Uneven spacing in text",
         "Justified text leaves gaps between words that make lines hard to read."),
    Rule(72, "BP", 2, "content", .14, 1.5, "Text in all caps",
         "A long run of text is typed entirely in capital letters."),
    Rule(73, "AAA", 2, "theme", .55, 10, "Line height is below minimum value",
         "Lines of text are set closer together than one and a half times the font size."),
    Rule(74, "AAA", 3, "theme", .45, 9, "Font size is fixed",
         "Text is sized in units that may not follow the visitor's font-size setting."),
    Rule(75, "BP", 2, "theme", .22, 4, "Font size is too small",
         "Text is set smaller than is comfortable to read."),
    Rule(76, "A", 3, "content", .05, 2, "Table header cell is missing a header role",
         "A cell that acts as a table header is not marked up as one."),
    Rule(77, "A", 3, "content", .10, 8, "Table cell missing context",
         "A data cell has no header cell that tells readers what it means."),
    Rule(78, "BP", 2, "content", .12, 1.2, "Content missing after heading",
         "A heading is followed directly by another heading or by nothing."),
    Rule(79, "BP", 3, "content", .03, 1, "Improper use of preformatted text element",
         "Preformatted text is used to lay out content rather than to show code or fixed text."),
    Rule(80, "AAA", 3, "theme", .40, 8, "Line height is fixed",
         "Line spacing is set in units that do not grow when text is enlarged."),
    Rule(81, "A", 2, "content", .16, 2, "Links in the same context with the same text alternative",
         "Neighbouring links read the same but lead to different places."),
    Rule(84, "A", 2, "theme", .12, 1.2, "Scrollable element is not keyboard accessible",
         "A scrolling area cannot be scrolled with the keyboard."),
    Rule(85, "BP", 2, "content", .06, 1.3, "Overuse of italics",
         "A long run of text is set in italics."),
    Rule(86, "BP", 1, "theme", .08, 2, "Presentational element is exposed to assistive technologies",
         "An element marked as presentation only is still announced."),
    Rule(87, "BP", 4, "theme", .16, 1, "Skip to main content link is missing",
         "The page has no link for jumping past the repeated navigation."),
    Rule(90, "A", 2, "theme", .04, 1.5, "Role with implied hidden content has keyboard focus",
         "A focusable element sits inside a control whose contents are hidden from assistive technology."),
    Rule(96, "AAA", 3, "theme", .02, 1, "Page refreshes or redirects without warning",
         "The page reloads or redirects on a timer."),
    Rule(110, "A", 4, "theme", .02, 1, "All roles are invalid",
         "None of the values in an element's role attribute is a real role."),
    Rule(111, "AAA", 2, "theme", .80, 12, "Interactive element does not meet enhanced size",
         "A link or button is smaller than the enhanced target size."),
    Rule(113, "AA", 4, "theme", .22, 4, "Interactive element does not meet minimum size nor spacing",
         "A link or button is small and too close to its neighbours to hit reliably."),
    Rule(116, "A", 2, "theme", .03, 1.5, "Summary element missing an accessible name",
         "The toggle of an expandable section has no text."),
)
# The value the API's "conformance" field carries for each level.
CONFORMANCE = {"A": "a", "AA": "aa", "AAA": "aaa", "ARIA": "aria", "BP": "si"}
# The levels a site's Siteimprove target is made of.
TARGET_LEVELS = ("A", "AA", "ARIA")

# How the sample account scores a site: 100 points, shared equally among the
# checks. Level A, AA and AAA checks share 90 of them, ARIA and best-practice
# checks the other 10. A failing check costs its share times
# ln(1 + failed) / ln(1 + checked). These are the same figures
# scripts/fetch_siteimprove.py uses to work out "points you can gain", kept
# here as a second copy on purpose: the sample account stands in for
# Siteimprove, so it should not borrow its arithmetic from the code it feeds.
POINTS_PER_WCAG_CHECK = 90 / 57
POINTS_PER_OTHER_CHECK = 10 / 19
# Colour contrast is scored by how far off the colours are, not by counts.
CONTRAST_RULES = (66, 69)
# A WCAG 2.2 check that the WCAG 2.1 score leaves out: failing it costs nothing.
UNSCORED_RULES = (113,)

# How many of the target's checks a typical site fails when the story starts,
# how much that varies from site to site, and the share of sites that start
# with none. Together these set how the scores are spread.
TYPICAL_FAILING_CHECKS = 3.9
FAILING_CHECKS_SPREAD = 0.52
MOST_FAILING_CHECKS = 20
STARTS_AT_GOAL = 0.04
# The share of sites whose score the checks on record do not fully explain.
MISMATCHED = 0.09


class Dice:
    """Repeatable random draws, named by what they are for.

    Only random() is used underneath: it is the one method Python promises
    to keep unchanged for a given seed from one version to the next.
    """

    def __init__(self, *name: Any) -> None:
        self._random = random.Random(":".join(str(part) for part in name))

    def unit(self) -> float:
        return self._random.random()

    def between(self, low: float, high: float) -> float:
        return low + (high - low) * self.unit()

    def whole(self, low: int, high: int) -> int:
        """A whole number from low to high, both included."""
        return low + int(self.unit() * (high - low + 1))

    def chance(self, probability: float) -> bool:
        return self.unit() < probability

    def pick(self, items):
        return items[int(self.unit() * len(items))]

    def weighted(self, choices):
        """Pick the first item of one (item, weight) pair, by weight."""
        choices = list(choices)
        mark = self.unit() * sum(weight for _, weight in choices)
        for item, weight in choices:
            mark -= weight
            if mark < 0:
                return item
        return choices[-1][0]

    def normal(self, mean: float, spread: float) -> float:
        first, second = max(self.unit(), 1e-12), self.unit()
        return mean + spread * math.sqrt(-2 * math.log(first)) * math.cos(2 * math.pi * second)

    def lognormal(self, median: float, spread: float) -> float:
        return median * math.exp(self.normal(0, spread))

    def shuffled(self, items) -> list:
        items = list(items)
        for index in range(len(items) - 1, 0, -1):
            other = int(self.unit() * (index + 1))
            items[index], items[other] = items[other], items[index]
        return items


@dataclass
class Finding:
    """One check failing on one site, as it stood when the story begins."""

    rule: Rule
    pages: int          # pages affected
    occurrences: int    # how many times the check fails
    checked: int        # how many times it ran: the failures plus the passes
    order: int          # position in the queue of things the site's team fixes
    appears: float = 0  # story time at which it first shows up (0: from the start)
    severity: float = 0  # contrast checks only: how far off the colours are, 0 to 1


@dataclass
class Site:
    id: int
    name: str
    url: str
    area: str | None
    platform: str | None
    tags: list[str]
    kind: str                       # "ordinary" or one of the special kinds in the module docstring
    created: datetime
    retired: datetime | None = None
    pages: int = 0
    analytics: bool = False
    visits: int | None = None
    users: int = 3
    mismatch: float = 0.0           # points its score is off by, for no reason the checks show
    pace: str = "idle"              # how the site's issues change: idle, steady, release, finish or worse
    rate: float = 0.0
    turning_point: float = 1.0
    findings: list[Finding] = field(default_factory=list)
    pdfs: list[tuple[str, int]] = field(default_factory=list)   # (title, issues)
    misspellings: int = 0
    potential_misspellings: int = 0
    crawl_every: int = 7            # days between scans
    crawl_anchor: datetime | None = None
    last_scan: datetime | None = None   # set when scanning stopped for good
    fails_from: float | None = None     # story time from which scans find no pages

    @property
    def scored(self) -> bool:
        return self.kind not in ("never", "junk")


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower().replace("'", "")).strip("-")


def stamp(moment: datetime) -> str:
    """A time the way the crawl endpoint writes it: 2026-11-29 05:36:48Z."""
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%SZ")


class Portfolio:
    """The made-up account. Build it once, then ask for any moment in time."""

    def __init__(self, seed: int = DEFAULT_SEED, sites: int = DEFAULT_SITES,
                 end: date | None = None, weeks: int = DEFAULT_WEEKS) -> None:
        if not MINIMUM_SITES <= sites <= MAXIMUM_SITES:
            raise ValueError(f"The sample account needs {MINIMUM_SITES} to {MAXIMUM_SITES} sites; {sites} was asked for.")
        if weeks < 1:
            raise ValueError("The sample account's story must cover at least one week.")
        self.seed, self.size, self.weeks = seed, sites, weeks
        self.end = end or datetime.now(timezone.utc).date()
        self.start = self.end - timedelta(weeks=weeks)
        self.sites: list[Site] = []
        self._build()
        self._by_id = {site.id: site for site in self.sites}
        self._running: dict[tuple[int, int], set[int]] = {}

    # ------------------------------------------------------------------
    # Building the account
    # ------------------------------------------------------------------

    def _dice(self, *name: Any) -> Dice:
        return Dice(self.seed, *name)

    def _moment(self, day: date, dice: Dice) -> datetime:
        return datetime.combine(day, time(dice.whole(0, 23), dice.whole(0, 59), dice.whole(0, 59)), timezone.utc)

    def _names(self, count: int) -> list[tuple[str, str]]:
        """`count` different (site name, area) pairs, in a repeatable order."""
        dice = self._dice("names")
        pools = {}
        for area, (_, names) in AREAS.items():
            if names is None:
                names = [pattern.format(subject) for pattern in SUBJECT_SITES for subject in SUBJECTS[area]]
            pools[area] = dice.shuffled(names)
        chosen = []
        while len(chosen) < count:
            area = dice.weighted((area, share) for area, (share, _) in AREAS.items() if pools[area])
            chosen.append((pools[area].pop(), area))
        return chosen

    def _build(self) -> None:
        dice = self._dice("roles")
        # One extra identity for the site that is in the export but not in the API.
        identities = self._names(self.size + 1)
        # Which positions hold the special kinds. Everything else is ordinary.
        roles = (["junk"] + ["hidden"] * len(HIDDEN_TAGS) + ["never"] * 2 + ["failed"] * 2 + ["stale"] * 2
                 + ["pending"] * 2 + ["no_pdfs"] * 2 + ["no_spelling"] + ["untagged"] * 2 + ["new"] * 3
                 + ["retired"])
        positions = dice.shuffled(range(self.size))
        role_of = dict(zip(positions, roles))
        role_of[self.size] = "export_only"
        counters: dict[str, int] = {}
        site_id = 99_900_100_000
        for position, (name, area) in enumerate(identities):
            site_id += self._dice("id", position).whole(3, 97)
            kind = role_of.get(position, "ordinary")
            nth = counters[kind] = counters.get(kind, 0) + 1
            self.sites.append(self._site(site_id, name, area, kind, nth, position))

    def _site(self, site_id: int, name: str, area: str, kind: str, nth: int, position: int) -> Site:
        dice = self._dice("site", position)
        window = (self.end - self.start).days
        created = self._moment(date(2019, 1, 1) + timedelta(days=dice.whole(0, 2200)), dice)
        if created.date() > self.start - timedelta(days=60):
            created -= timedelta(days=400)

        if kind == "junk":
            # A crawl that followed a link into a sign-in flow leaves a "site" like this behind.
            return Site(site_id, "Sign in", "https://login.example.edu/idp/profile/SAML2/Redirect/SSO?execution=e1s1",
                        None, None, [], kind, created, pages=1)

        platform = dice.weighted((platform, share) for platform, (share, _) in PLATFORM_TAGS.items())
        if area == "Administration" and dice.chance(0.45):
            platform = "Custom apps"
        if area == "Research" and dice.chance(0.3):
            platform = "Google Sites"
        tags = [UNIT_TAG, dice.weighted(PLATFORM_TAGS[platform][1]), area]
        if platform in ("WordPress", "Drupal"):
            tags.append(HOSTING_TAGS[0] if dice.chance(0.7) else HOSTING_TAGS[1])
        elif platform == "Custom apps":
            tags.append(HOSTING_TAGS[1])
        path = slug(name)
        url = {
            "WordPress": f"https://{path}.example.edu" if dice.chance(0.6) else f"https://sites.example.edu/{path}/",
            "Drupal": f"https://www.example.edu/{path}/" if dice.chance(0.5) else f"https://{path}.example.edu",
            "Google Sites": f"https://gsites.example.edu/{path}/",
            "Custom apps": f"https://apps.example.edu/{path}/",
        }[platform]
        # Siteimprove often holds the address as the site's name.
        shown_name = url if dice.chance(0.15) else name

        if kind == "hidden":
            tags = [UNIT_TAG, tags[1], HIDDEN_TAGS[nth - 1]]
            shown_name = f"{name} ({'staging' if HIDDEN_TAGS[nth - 1] == 'Test Sites' else 'dev'})"
            url = url.replace("https://", "https://test-", 1)
        if kind == "untagged":
            tags, platform, area = [], None, None

        site = Site(site_id, shown_name, url, area, platform, tags, kind, created)
        if kind == "new":
            # Added while the story runs; the last one only days before it ends.
            day = (self.start + timedelta(days=round(window * (0.25, 0.6)[nth - 1]))) if nth < 3 \
                else self.end - timedelta(days=5)
            site.created = self._moment(day, dice)
        if kind == "retired":
            site.retired = self._moment(self.start + timedelta(days=round(window * 0.55)), dice)

        median_pages = {"Drupal": 34, "Custom apps": 9, "Google Sites": 8}.get(platform, 16)
        site.pages = max(1, min(3800, round(dice.lognormal(median_pages, 1.5))))
        site.analytics = dice.chance(0.45)
        site.visits = round(site.pages * dice.lognormal(40, 1.1)) if site.analytics else None
        site.users = dice.whole(2, 9)
        if kind == "export_only":
            return site

        site.crawl_every = dice.pick((5, 7, 7, 7))
        site.crawl_anchor = self._moment(date(2024, 1, 1) + timedelta(days=dice.whole(0, 6)), dice)
        if kind == "stale":
            # One stopped being scanned before the story starts, the other near its end.
            day = self.start - timedelta(days=5) if nth == 1 else self.end - timedelta(days=19)
            site.last_scan = self._moment(day, dice)
        if kind == "failed":
            site.fails_from = 0.0 if nth == 1 else 0.6
        self._findings(site, dice)
        self._documents(site, dice)
        return site

    def _findings(self, site: Site, dice: Dice) -> None:
        """Give the site its failing checks and the way they change."""
        # How many of the target's checks fail when the story starts. A few
        # sites start at the goal, most fail a handful, a few fail many.
        count = 0 if dice.chance(STARTS_AT_GOAL) else max(1, min(MOST_FAILING_CHECKS, round(
            dice.lognormal(TYPICAL_FAILING_CHECKS, FAILING_CHECKS_SPREAD))))
        site.pace = dice.weighted((("idle", 0.58), ("steady", 0.22), ("release", 0.07), ("finish", 0.03),
                                   ("worse", 0.10)))
        site.rate = dice.between(0.08, 0.4)
        site.turning_point = dice.between(0.2, 0.9)
        if dice.chance(MISMATCHED):
            site.mismatch = dice.between(0.15, 1.6) * (1 if dice.chance(0.5) else -1)
        # Sites that fail many checks also fail each of them more often, and
        # more of their problems are in the theme, where one mistake repeats
        # on every page.
        heavy = min(12.0, max(0.05, (count / 4.5) ** 1.6))

        def finding(rule: Rule, order: int) -> Finding:
            if rule.where == "theme":
                pages = max(1, round(site.pages * dice.between(0.85, 1.0)))
            else:
                pages = max(1, round(site.pages * min(1.0, dice.between(0.04, 0.5) * min(2.0, max(0.3, heavy)))))
            scale = heavy if rule.level in TARGET_LEVELS else 1.0
            occurrences = max(pages, round(pages * rule.density * scale * dice.lognormal(1.0, 0.45)))
            # The places where the check ran and passed. A theme problem fails
            # in most of the places it could, a content problem in few of them.
            passes = dice.lognormal(1.2, 1.0) if rule.where == "theme" else dice.lognormal(9.0, 0.9)
            checked = occurrences + round(site.pages * rule.density * passes)
            severity = dice.between(0.15, 0.9) if rule.id in CONTRAST_RULES else 0.0
            return Finding(rule, pages, occurrences, checked, order, severity=severity)

        def chosen(rules: list[Rule], count: int, theme: float = 1.0) -> list[Rule]:
            pool, picked = list(rules), []
            while pool and len(picked) < count:
                rule = dice.weighted((rule, rule.share * (theme if rule.where == "theme" else 1.0)) for rule in pool)
                pool.remove(rule)
                picked.append(rule)
            return picked

        target_rules = [rule for rule in RULES if rule.level in TARGET_LEVELS]
        picked = chosen(target_rules, count, theme=min(1.0, 0.3 + count / 6))
        if site.pace == "release":
            # A theme release fixes the theme's problems first.
            picked.sort(key=lambda rule: rule.where != "theme")
        for order, rule in enumerate(picked):
            site.findings.append(finding(rule, order))
        if site.pace == "worse":
            # New content arrives part-way through with a problem the site did not have.
            unused = [rule for rule in target_rules if rule.where == "content"
                      and rule not in [found.rule for found in site.findings]]
            found = finding(chosen(unused, 1)[0], len(site.findings))
            found.appears = site.turning_point
            site.findings.append(found)
        # Checks outside the target: AAA and best practices. Every site fails
        # some, which is why no site's target score is 100.
        others = [rule for rule in RULES if rule.level not in TARGET_LEVELS]
        for order, rule in enumerate(chosen(others, dice.whole(6, 14))):
            site.findings.append(finding(rule, order))

    def _documents(self, site: Site, dice: Dice) -> None:
        if dice.chance(0.45):
            for number in range(1, max(1, min(160, round(dice.lognormal(4, 1.1)))) + 1):
                issues = dice.whole(2, 38) if dice.chance(0.88) else 0
                site.pdfs.append((f"{dice.pick(PDF_TITLES)} {number}", issues))
        if dice.chance(0.4):
            site.misspellings = dice.whole(1, 14)
        site.potential_misspellings = round(site.pages * dice.between(0.0, 1.8))

    # ------------------------------------------------------------------
    # The account at one moment
    # ------------------------------------------------------------------

    def site(self, site_id: int) -> Site | None:
        return self._by_id.get(site_id)

    def story_time(self, when: datetime) -> float:
        """0 at the start of the story, 1 at its end. Whole days, so every
        request made on one day sees the same account."""
        elapsed = (when.astimezone(timezone.utc).date() - self.start).days
        return min(1.0, max(0.0, elapsed / (self.end - self.start).days))

    def exists(self, site: Site, when: datetime) -> bool:
        return site.created <= when and not (site.retired and site.retired <= when)

    def in_api(self, site: Site, when: datetime) -> bool:
        return site.kind != "export_only" and self.exists(site, when)

    def never_scanned(self, site: Site, when: datetime) -> bool:
        return site.kind == "never" or (site.kind == "new" and when < site.created + FIRST_SCAN_AFTER)

    def scan_failed(self, site: Site, when: datetime) -> bool:
        return site.fails_from is not None and self.story_time(when) >= site.fails_from

    def scan_running(self, site: Site, when: datetime) -> bool:
        """Three ordinary sites are being scanned at any moment; which ones changes weekly."""
        week = tuple(when.astimezone(timezone.utc).date().isocalendar()[:2])
        if week not in self._running:
            ordinary = [other for other in self.sites if other.kind == "ordinary" and self.exists(other, when)]
            ranked = sorted(ordinary, key=lambda other: self._dice("running", week, other.id).unit())
            self._running[week] = {other.id for other in ranked[:3]}
        return site.id in self._running[week]

    def progress(self, site: Site, when: datetime) -> float:
        """How much of its queue of fixes the site has worked through, 0 to 1."""
        moment = self.story_time(when)
        if site.pace == "steady":
            return site.rate * moment
        if site.pace == "release":
            return 0.1 * moment + (0.45 + 0.55 * site.rate if moment >= site.turning_point else 0.0)
        if site.pace == "finish":
            return min(1.0, moment / site.turning_point)
        return 0.0

    def remaining(self, site: Site, found: Finding, when: datetime) -> float:
        """The share of one finding that is still there: 1 untouched, 0 fixed."""
        if self.story_time(when) < found.appears:
            return 0.0
        done = self.progress(site, when)
        if found.rule.level not in TARGET_LEVELS:
            return max(0.0, 1.0 - 0.35 * done)   # optional checks get less attention
        queue = [other for other in site.findings if other.rule.level in TARGET_LEVELS and not other.appears]
        if found.appears:
            return 1.0
        ahead = done * len(queue) - found.order
        if found.rule.where == "theme":
            return 0.0 if ahead >= 0.5 else 1.0   # a theme fix lands on every page at once
        return min(1.0, max(0.0, 1.0 - ahead))    # content is fixed page by page

    def failed(self, site: Site, found: Finding, when: datetime) -> int:
        """How many times one finding's check still fails."""
        share = self.remaining(site, found, when)
        return math.ceil(found.occurrences * share) if share > 0 else 0

    def cost(self, site: Site, found: Finding, when: datetime) -> float:
        """The points one finding takes off the site's score at this moment."""
        failed = self.failed(site, found, when)
        if not failed or found.rule.id in UNSCORED_RULES:
            return 0.0
        full = POINTS_PER_WCAG_CHECK if found.rule.level in ("A", "AA", "AAA") else POINTS_PER_OTHER_CHECK
        if found.rule.id in CONTRAST_RULES:
            return full * min(1.0, found.severity * failed / found.checked)
        return full * math.log1p(failed) / math.log1p(found.checked)

    def scores(self, site: Site, when: datetime) -> tuple[float, float]:
        """The site's score and its target score at this moment, unrounded.

        The target score is what the site would score with every Level A, AA
        and ARIA problem fixed: 100 less what its other failing checks cost.
        The score is the target score less what the target's checks cost."""
        in_target = sum(self.cost(site, found, when) for found in site.findings if found.rule.level in TARGET_LEVELS)
        outside = sum(self.cost(site, found, when) for found in site.findings if found.rule.level not in TARGET_LEVELS)
        if in_target:
            in_target = max(0.03, in_target + site.mismatch)
        target_score = 100.0 - outside
        return target_score - in_target, target_score

    def gap(self, site: Site, when: datetime) -> float:
        """Points between the score and the target score at this moment."""
        score, target_score = self.scores(site, when)
        return target_score - score

    def pages(self, site: Site, when: datetime) -> int:
        if self.never_scanned(site, when) or self.scan_failed(site, when):
            return 0
        return site.pages

    # ------------------------------------------------------------------
    # What each API endpoint returns (see scripts/stand_in_api.py)
    # ------------------------------------------------------------------

    def listing(self, when: datetime) -> list[dict[str, Any]]:
        """GET /sites: every site in the account, sign-in page included."""
        return [self.detail(site, when) for site in self.sites if self.in_api(site, when)]

    def detail(self, site: Site, when: datetime) -> dict[str, Any]:
        """GET /sites/{id}."""
        product = ["quality_assurance", "accessibility", "seo", "policy"]
        if site.kind == "no_spelling":
            product.remove("quality_assurance")
        if site.analytics:
            product.insert(-1, "analytics")
        return {"id": site.id, "site_name": site.name, "url": site.url, "pages": self.pages(site, when),
                "policies": 12, "visits": site.visits, "product": product}

    def target(self, site: Site, when: datetime) -> dict[str, Any]:
        """GET /sites/{id}/a11y/overview/site_target/overview."""
        score, target_score = self.scores(site, when)
        if site.kind == "pending":
            # Siteimprove reports zeros until it has worked out a site's target.
            return {"accessibility_dci_score": round(score, 2), "accessibility_dci_target_score": 0,
                    "site_target_percentage": 0}
        return {"accessibility_dci_score": round(score, 2), "accessibility_dci_target_score": round(target_score, 2),
                "site_target_percentage": round(score / target_score * 100, 2)}

    def issues(self, site: Site, when: datetime) -> list[dict[str, Any]]:
        """GET /sites/{id}/a11y/issue_kinds/confirmed/issues: one row per failing check."""
        if self.scan_failed(site, when):
            return []
        rows = []
        for found in site.findings:
            share = self.remaining(site, found, when)
            if share <= 0:
                continue
            rule = found.rule
            rows.append({
                "rule_id": rule.id, "conformance": CONFORMANCE[rule.level], "difficulty": rule.difficulty,
                "occurrences": self.failed(site, found, when),
                # A theme problem stays on every page until the theme is fixed.
                "pages": found.pages if rule.where == "theme" else min(site.pages, math.ceil(found.pages * share)),
                "help": {"title": rule.title, "description": rule.description},
            })
        return sorted(rows, key=lambda row: -row["occurrences"])

    def passed(self, site: Site, when: datetime) -> list[dict[str, Any]]:
        """GET /sites/{id}/a11y/issue_kinds/passed/issues: one row per check
        that passed somewhere on the site, with how many times it passed."""
        if self.scan_failed(site, when):
            return []
        # What a check no longer fails, it now passes.
        counts = {found.rule.id: found.checked - self.failed(site, found, when) for found in site.findings}
        rows = []
        for rule in RULES:
            if rule.id in counts:
                count = counts[rule.id]
            else:
                # Checks the site never fails. Not every check has something to
                # look at on every site: a site without tables has no table checks.
                dice = self._dice("passes", site.id, rule.id)
                count = round(site.pages * rule.density * dice.lognormal(8.0, 0.9)) if dice.chance(0.75) else 0
            if count > 0:
                rows.append({
                    "rule_id": rule.id, "conformance": CONFORMANCE[rule.level], "difficulty": rule.difficulty,
                    "occurrences": count, "pages": min(site.pages, count),
                    "help": {"title": rule.title, "description": rule.description},
                })
        return sorted(rows, key=lambda row: -row["occurrences"])

    def pdfs(self, site: Site, when: datetime) -> list[dict[str, Any]]:
        """GET /sites/{id}/a11y/validation/pdfs: the PDFs found on the site."""
        if self.scan_failed(site, when):
            return []
        # A team that is fixing its pages also repairs some of its documents.
        repaired = int(len(site.pdfs) * 0.3 * self.progress(site, when))
        base = site.url.rstrip("/")
        return [{"id": site.id * 1000 + number, "title": title, "url": f"{base}/files/{slug(title)}.pdf",
                 "issues": 0 if number <= repaired else issues}
                for number, (title, issues) in enumerate(site.pdfs, start=1)]

    def spelling(self, site: Site, when: datetime) -> dict[str, int]:
        """The totals behind the three /quality_assurance/spelling/... lists."""
        if self.scan_failed(site, when):
            return {"misspellings": 0, "potential_misspellings": 0, "pages": 0}
        return {"misspellings": site.misspellings, "potential_misspellings": site.potential_misspellings,
                "pages": min(site.pages, site.misspellings)}

    def crawl(self, site: Site, when: datetime) -> dict[str, Any]:
        """GET /sites/{id}/content/crawl."""
        every = timedelta(days=site.crawl_every)
        if site.last_scan and site.last_scan <= when:
            last = site.last_scan
        else:
            last = site.crawl_anchor + every * ((when - site.crawl_anchor) // every)
            if site.kind == "new":
                last = max(last, site.created + FIRST_SCAN_AFTER)
        return {"last_crawl": stamp(last), "next_crawl": stamp(last + every),
                "is_crawl_running": self.scan_running(site, when), "is_crawl_enabled": True}

    # ------------------------------------------------------------------
    # The site export (Settings -> Sites -> Export in Siteimprove)
    # ------------------------------------------------------------------

    def export_rows(self, when: datetime) -> list[dict[str, Any]]:
        """The export as it was last downloaded before `when`: EXPORT_LAG earlier."""
        exported = when - EXPORT_LAG
        rows = []
        for site in self.sites:
            if not self.exists(site, exported):
                continue
            pages = site.pages if site.kind == "export_only" else self.pages(site, exported)
            rows.append({"id": site.id, "name": site.name, "url": site.url, "analytics": site.analytics,
                         "tags": list(site.tags), "users": site.users, "pages": pages, "visits": site.visits,
                         "created": site.created.isoformat(timespec="seconds")})
        return rows

    def export_bytes(self, when: datetime) -> bytes:
        """The export file itself: UTF-16 with a byte-order mark, tab-separated,
        text in quotes, numbers bare, no line break after the last row."""
        def quoted(value: Any) -> str:
            return '"' + str(value).replace('"', '""') + '"'

        lines = ["\t".join(quoted(column) for column in EXPORT_COLUMNS)]
        for row in self.export_rows(when):
            lines.append("\t".join([
                str(row["id"]), quoted(row["name"]), quoted(row["url"]), quoted("Y"),
                quoted("Y" if row["analytics"] else "N"), quoted(len(row["tags"])), quoted(", ".join(row["tags"])),
                quoted(row["users"]), quoted(USERS_PLACEHOLDER), str(row["pages"]), str(row["pages"]),
                "" if row["visits"] is None else str(row["visits"]), quoted(row["created"]),
            ]))
        return b"\xff\xfe" + "\n".join(lines).encode("utf-16-le")

    def describe(self, when: datetime) -> str:
        """A few lines saying what the account holds at this moment."""
        listed = [site for site in self.sites if self.in_api(site, when)]
        kinds: dict[str, int] = {}
        for site in listed:
            kinds[site.kind] = kinds.get(site.kind, 0) + 1
        special = ", ".join(f"{count} {kind.replace('_', ' ')}" for kind, count in sorted(kinds.items())
                            if kind != "ordinary")
        return (f"Sample account, seed {self.seed}: {len(listed)} sites in the API on "
                f"{when.astimezone(timezone.utc).date()}, {len(self.export_rows(when))} in the export.\n"
                f"  {kinds.get('ordinary', 0)} ordinary sites; special cases: {special}.")
