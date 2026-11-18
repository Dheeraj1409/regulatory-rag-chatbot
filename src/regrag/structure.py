"""Structure: a document's pages to the sequence a reader sees (headings, paragraphs and tables),
each element with its page, its clause number and the headings above it; and the document's
dates. Chunking reads the elements; citations and test-set labels use their page and clause.

Clauses. Regulations number their text in levels: regulation 5, sub-regulation (3), clause (b),
sub-clause (iv), cited "5(3)(b)(iv)". FPSFA numbers by section, "2.4.1", with numbered items
under it, cited "2.4.1(3)(1)". The levels aren't fixed: the Act puts (a) under (1), FPSFA puts a
numbered list inside a numbered item. So a stack of open levels is kept, and a line that starts
with a label opens a new clause when the label is
  - the next of an open level of its kind: (b) after (a), 5 after 4, (2A) after (2). A gap of
    up to 3 is allowed (omitted clauses, labels the parser lost), up to 20 for numbered items
    (FPSFA prints items 4-14 of 2.4.6 as table rows); or
  - the first of a new level: (1), (a), (i), (A), 1. At most two open levels of one kind: a
    third is a new list inside the second, not a deeper one.
Anything else isn't a label but text that starts like one: a year at the start of a wrapped
line ("2019. The ..."). A label is also only looked for after a line that can end a clause;
"specified in sub-section" goes on with "(2) of section 92". (i), (v) and (x) are letters or
Roman numerals, whichever continues an open level; after a line ending in ":" or "-" (a list
follows), a new level first: "(h) ... namely:-" is followed by "(i)", its first sub-clause.
Section numbers ("2.4.1") move forward, within a chapter or into the next; a decimal at the
start of a wrapped line ("15.0 per cent", "7.5 - 12.5") or an item numbered like a section
("10.01" under 2.2.1) isn't one.

Headings. CHAPTER and PART lines head the text below them, and numbering may carry on across
them. SCHEDULE, APPENDIX, ANNEXURE and FORM number their own text, so their clauses are cited
"Schedule II, 2.2(1)". A lettered or Roman group in capitals ("A. SANITARY AND HYGIENIC
REQUIREMENTS ...", "II. GOOD FOOD HYGIENE PRACTICES") numbers its items from 1 again. A
regulation's title ("4. General Requirements.- (1) Every ...", "2.4.1 ATTA") heads its clauses.
An element's heading is the path: "Chapter 2: LABELLING OF PREPACKAGED FOODS > General
Requirements".

Compendiums mark amended text with the amendment's number, "4[2.2 Coffee-Chicory Mixture ...]";
the marker is kept in the text (Topic 12 reads it) and skipped when looking for a label. They
end with a note of the amendments they include, which isn't a clause of the last schedule.

Amendments quote the text they insert: 'for sub-regulation (1), the following shall be
substituted, namely:- “(1) Every packaged food ...”'. Labels inside the quotes number the
regulation being amended, not the amendment, so they're skipped: the quoted text is cited by
the amendment's own clause, "2(c)(i)".

Dates. A notification is dated where it's signed ("New Delhi, the 8th August, 2025"), published
in a Gazette issue of a later date (its masthead: "NEW DELHI, TUESDAY, AUGUST 12, 2025", in a
block set aside with its Hindi), and comes into force on a date it states ("They shall come
into force on 01 July, 2026"), or on publication. A compendium is as current as the last
amendment its closing note lists.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date

from regrag.parse import Block

MAX_GAP = 3  # a label may skip this many numbers and still continue its level
# ... and a numbered item ("15.") this many: FPSFA prints items 4-14 of 2.4.6 as table rows.
MAX_ITEM_GAP = 20
MAX_DOTTED = 20  # a section number's first part is at most this: "55.6" is a value
MAX_SAME_KIND = 2  # open levels of one kind: (a) inside (zf) in the Act, but no deeper
TITLE_WORDS = 12  # a heading or a regulation's title is at most this many words

# A compendium's amendment marker before a label: "4[2.2 ...", "1[(2A) ...".
MARKER = re.compile(r"\d{1,3}\[")
LABEL = re.compile(
    r"(?P<dotted>\d{1,2}(?:\.\d{1,3})+)\.?(?=[\s:]|$)"  # 2.4.1  1.0  1.1.2:
    r"|(?P<num>\d{1,3}[A-Z]?)(?P<close>[.)])(?=\s|$)"  # 4.  12A.  1)
    r"|\((?P<paren>\d{1,3}[A-Z]{0,2}|[a-z]{1,4}|[A-Z]{1,4})\)"  # (1) (1A) (a) (za) (iv) (A) (II)
    r"|(?P<half>[a-z]{1,4})\)(?=\s)"  # a)  ii)
)
# A section number is followed by its title or text, not by a lowercase word or another number:
# "15.0 per cent", "7.5 - 12.5" are values.
AFTER_DOTTED = re.compile(r"$|:|\s+[A-Z“\"‘'(\[]")
# "Short Title and Commencement. -(1) These ...", "Definitions.- (1)", "General Requirements —".
TITLE_THEN_TEXT = re.compile(r"(?P<title>[A-Z][^.;:?]{1,100}?)\s*(?:[.:]\s*[-–—]+|\s[-–—]+\s)\s*")
STRUCTURE = re.compile(
    r"(?P<kind>CHAPTER|Chapter|PART|Part|SCHEDULE|Schedule|APPENDIX|Appendix|ANNEXURE|Annexure"
    r"|ANNEX|Annex|FORM|Form)"
    r"\s*[-–—:.]?\s*['‘’\"“”]?(?P<id>[IVXLC]{1,5}|\d{1,2}[A-Z]?|[A-Z]{1,2})['‘’\"“”]?"
    r"(?![\w'‘’])\s*(?P<rest>.*)"
)
OWN_NUMBERING = {"schedule", "appendix", "annexure", "annex", "form"}  # the rest: chapter, part
# A lettered or Roman group inside a part, its title in capitals: "A. SANITARY AND HYGIENIC
# REQUIREMENTS FOR STREET FOOD VENDORS", "II. GOOD FOOD HYGIENE PRACTICES". Its items number
# from 1 again.
GROUP = re.compile(r"(?:[A-H]|[IVX]{1,4})\.\s*(?P<title>[A-Z][A-Z0-9 ,&/()'’-]{3,})")
GROUP_LABEL = re.compile(r"(?:[A-H]|[IVX]{1,4})\.")  # "A." alone, its title on the next line
# A line ending in a cross-reference word goes on into the next: "specified in sub-section" /
# "(2) of section 92", "clauses (a) and" / "(b) of". Measured on the corpus, ending in any
# lowercase word or a number rejected far more labels than it saved: titles and list items end
# without a full stop ("10. Functions of the Chief Executive Officer", "(iv) Buckwheat"), and
# lists follow "of" ("(ii) the amounts of" / "(A) Protein (g);").
RUNS_ON = re.compile(
    r"\b(?:(?:sub-? ?)?(?:sections?|regulations?|clauses?|rules?|paragraphs?|items?)|entry|entries"
    r"|columns?|categories)$|[\d)]\s*(?:and|or)$"
)
# How an amendment's instructions start: "In the said regulations, ...", "In regulation 2, ...".
INSTRUCTION = re.compile(r"In\s+(?:the\s+said|the\s+Food|regulation|Schedule|sub-regulation)")
# A title is a name, not a sentence.
VERB = re.compile(r"\b(?:shall|means|may|must|is|are|should|will|has|have)\b")
TITLED = ("dotted", "num")  # the labels that can carry a title
# "2.4.5 (43) of Food Safety and Standards (Packaging and Labeling) Regulations" at the start of a
# wrapped line is a cross-reference.
DOTTED_REFERENCE = re.compile(r"(?:\s*\(\w{1,4}\))+\s*(?:of|and|or|,)")
# A label followed by more labels or a list is a cross-reference: "(3), (4) and 1.9 of".
CROSS_REFERENCE = re.compile(r"^(?:[,;)]|and\b|or\b)")
LIST_FOLLOWS = re.compile(r"[:\-–—]$")
# A heading follows a line that ends a sentence, a heading or a title; a wrapped line ending in
# "specified in" goes on with "Schedule III."
CLOSED = re.compile(r"[.;:!?)\]”\"’'—–-]$")
ROMAN = {"i": 1, "v": 5, "x": 10, "l": 50}

MONTHS = {
    m: i
    for i, names in enumerate(
        [
            "jan january",
            "feb february",
            "mar march",
            "apr april",
            "may",
            "jun june",
            "jul july",
            "aug august",
            "sep sept september",
            "oct october",
            "nov november",
            "dec december",
        ],
        1,
    )
    for m in names.split()
}
MONTH = r"(?P<month>" + "|".join(sorted(MONTHS, key=len, reverse=True)) + r")"
# "17th November, 2020", "01 July, 2026", "1st July,2027", "1st December , 2026".
DAY_MONTH_YEAR = re.compile(
    rf"(?P<day>\d{{1,2}})(?:st|nd|rd|th)?\s*(?:day\s+of\s+)?{MONTH}\.?\s*,?\s*(?P<year>\d{{4}})",
    re.IGNORECASE,
)
# "New Delhi, the 8th August, 2025", "New Delhi, the10th June, 2022", "New Delhi, dated the 1st".
SIGNED = re.compile(r"New\s+Delhi,?\s*(?:dated\s+)?(?:the\s*)?(?P<date>.{6,40})", re.IGNORECASE)
MASTHEAD = re.compile(
    rf"NEW DELHI,?\s*[A-Z]+DAY,\s*{MONTH}\s+(?P<day>\d{{1,2}}),\s*(?P<year>\d{{4}})", re.IGNORECASE
)
# "F. No. 1-94/FSSAI/SP(Labelling)/2014(Pt-2).—Whereas", "No. RCD-01002/...-Part(1).—Whereas",
# "F. No. Std/SP-08/A-1.2019/N-02.- Whereas", "F.No. 2-15015/30/2010 Whereas".
NOTIFICATION_NO = re.compile(
    r"\bNo\.\s*(?P<no>\S.{2,80}?)(?:\.?\s*[—–-]+\s*|\s+)(?:Whereas|In\s+exercise)"
)
IN_FORCE = re.compile(r"(?:shall|will)\s+come\s+into\s+(?:force|effect)", re.IGNORECASE)
ON_PUBLICATION = re.compile(r"^\s*on\s+the\s+date\s+of\s+(?:their|its)\s+publication", re.I)
# A compendium ends with a note of the notification it consolidates and the amendments it
# includes ("Note. - The principal regulations were published ... and subsequently amended vide
# notification numbers: 1. F. No. ..., dated 25th January 2022; ..."); an amendment ends with
# one too. It's not a clause of the schedule it follows, and its list isn't numbered clauses.
CLOSING_NOTE = re.compile(
    r"Note\s*[.:]?\s*[-–—]?\s*The\s+(?:principal\s+regulations|Food\s+Safety\s+and\s+Standards)"
)


@dataclass
class Element:
    page: int
    kind: str  # heading | text | table
    clause: str | None  # e.g. 5(3)(b), "Schedule II, 2.2(1)"; None before the first label
    heading: str | None  # e.g. "CHAPTER 2: LABELLING OF PREPACKAGED FOODS > General Requirements"
    text: str  # a table's is Markdown
    continued: bool = False  # a table that carries on from the page before


@dataclass
class Dates:
    notification_no: str | None = None  # how compendiums and later amendments refer to it
    notified_on: date | None = None  # signed: "New Delhi, the 8th August, 2025"
    published_on: date | None = None  # the Gazette issue, from its masthead
    in_force_on: date | None = None  # None when the text names no date
    in_force_text: str | None = None  # the clause that says when: exceptions, compliance dates
    consolidated_to: date | None = None  # compendiums: the last amendment they include


@dataclass
class Structure:
    elements: list[Element] = field(default_factory=list)
    dates: Dates = field(default_factory=Dates)
    # Lines that start like a label but don't continue the numbering, (page, line): where the
    # clause numbers may be wrong, or a label was printed wrong. The report counts them.
    skipped: list[tuple[int, str]] = field(default_factory=list)


@dataclass
class _Level:
    kind: str  # dotted | num | (num) | alpha | roman | upper | uroman
    value: tuple  # (number, suffix): (2, "A") for (2A); a dotted label's parts
    text: str  # as cited: "5", "(3)", "(b)", "2.4.1"


def build(doc_type: str, pages: Sequence[tuple[int, Sequence[Block]]]) -> Structure:
    """The elements and dates of one document, from its pages' blocks (page number, blocks)."""
    builder = _Builder(quotes=doc_type == "amendment")
    for number, blocks in pages:
        for block in blocks:
            if block.furniture or block.kind == "image" or block.lang != "en":
                continue
            if block.kind == "table":
                builder.table(number, block)
            else:
                for line in block.text.split("\n"):
                    if line.strip():
                        builder.line(number, line.strip())
    builder.flush()
    dates = find_dates(doc_type, pages, builder.elements)
    return Structure(builder.elements, dates, builder.skipped)


class _Builder:
    def __init__(self, quotes: bool) -> None:
        self.elements: list[Element] = []
        self.stack: list[_Level] = []
        self.prefix: str | None = None  # "Schedule II": a numbering of its own
        self.sections: dict[str, str] = {}  # schedule / part / chapter -> its heading
        self.titles: dict[str, str] = {}  # clause -> its title
        self.restart = False  # a heading was just passed: numbering may start again at 1
        self.ended = True  # the last line can end a clause: a label may follow
        self.closed = True  # the last line ends a sentence or a heading: a heading may follow
        self.list_follows = False  # the last line ended in ":" or "-"
        self.pending: str | None = None  # "title", "section", "group": a title may follow
        self.quotes = quotes  # skip labels inside quoted text (amendments)
        self.quoted = 0  # quotes open
        self.note = False  # in the closing note: no clauses from here on
        self.section_kind = "chapter"  # the kind of the last CHAPTER / PART / SCHEDULE line
        self.group_label: tuple[int, str] = (0, "")  # "A." alone, waiting for its title
        self.last_dotted: tuple[int, ...] | None = None
        # The headings and last section number before a schedule or appendix began.
        self.main: tuple[dict[str, str], tuple[int, ...] | None] | None = None
        self.own_dotted = False  # the schedule or appendix has section numbers of its own
        self.current: Element | None = None
        self.body = False  # the current element has more than a title
        self.skipped: list[tuple[int, str]] = []

    # The element being built.

    def flush(self) -> None:
        if self.current is not None and self.current.text:
            if not self.body and self.current.kind == "text":
                self.current.kind = "heading"
            self.elements.append(self.current)
        self.current = None

    def start(self, page: int, kind: str = "text") -> None:
        self.flush()
        self.current = Element(page, kind, self.clause(), self.heading(), "")
        self.body = False

    def add(self, page: int, line: str, body: bool = True) -> None:
        if self.current is None or self.current.page != page or self.current.kind == "table":
            self.start(page)
            if self.note:
                self.current.heading = "Note"  # pyright: ignore[reportOptionalMemberAccess]
        assert self.current is not None
        self.current.text = f"{self.current.text}\n{line}" if self.current.text else line
        self.body = self.body or body

    def clause(self) -> str | None:
        paths = self._paths()
        return paths[-1] if paths else self.prefix

    def heading(self) -> str | None:
        order = ("schedule", "part", "chapter", "group")
        parts = [self.sections[k] for k in order if k in self.sections]
        for key in self._paths():
            if key in self.titles:
                parts.append(self.titles[key])
        return " > ".join(parts) or None

    def _paths(self) -> list[str]:
        """The clause at each open level, outermost first; a dotted label's ancestors too (2,
        2.4 for 2.4.1), as their titles head it."""
        paths: list[str] = []
        prefix = f"{self.prefix}, " if self.prefix else ""
        path = ""
        for i, level in enumerate(self.stack):
            if level.kind == "dotted":
                parts = level.text.split(".")
                paths += [prefix + ".".join(parts[: n + 1]) for n in range(len(parts) - 1)]
            # Below the first level a numbered item is cited in brackets: 2.4.1(3), not 2.4.13.
            path += f"({level.text})" if i and level.kind == "num" else level.text
            paths.append(prefix + path)
        return paths

    # Input.

    def table(self, page: int, block: Block) -> None:
        self.flush()
        self.elements.append(
            Element(page, "table", self.clause(), self.heading(), block.text, block.continued)
        )
        self.ended, self.closed, self.list_follows, self.pending = True, True, False, None

    def line(self, page: int, line: str) -> None:
        before = self.pending
        self._read(page, line)
        if before in ("section", "group") and self.pending == before:
            self.pending = None  # no title under the heading
        self.ended = not RUNS_ON.search(line)
        self.closed = bool(CLOSED.search(line)) or line.isupper() or self.current is None
        self.list_follows = bool(LIST_FOLLOWS.search(line))

    def _read(self, page: int, line: str) -> None:
        if self.note:
            self.add(page, line)
            return
        if CLOSING_NOTE.match(line):
            self.note = True
            self.stack, self.prefix, self.sections, self.pending = [], None, {}, None
            self.start(page)
            assert self.current is not None
            self.current.heading = "Note"
            self.add(page, line)
            return
        if self.quoted and self._instruction(line):
            self.quoted = 0  # a quote left open: the next instruction ends it
        if self.quoted:
            self._count_quotes(line)
            self.add(page, line)
            return
        if self.pending == "section" and self._section_title(line):
            self.pending = None
            return
        if self._group(page, line) or self._structure(page, line):
            return
        text = line[MARKER.match(line).end() :] if MARKER.match(line) else line
        inline = False
        if self.pending == "title":  # the line after "1." alone
            self.pending = None
            if (m := TITLE_THEN_TEXT.match(text)) and not VERB.search(m["title"]):
                self._set_title(m["title"])
                text, inline = text[m.end() :], True
            elif self._is_title(text) and not LABEL.match(text):
                self._set_title(text)
                self.add(page, line, body=False)
                return
        rest = self._labels(page, line, text, inline)
        if rest is None:
            if self.ended and (m := LABEL.match(text)) and not m["dotted"]:
                self.skipped.append((page, line))
            self.add(page, line)
            rest = line
        self._count_quotes(rest)

    def _instruction(self, line: str) -> bool:
        """'18. In the said regulations, for “Schedule VI”, ...': the amendment's next numbered
        instruction, which no quoted text starts with. nutra-amd-1 leaves a quote open on page 66
        and would otherwise cite its next 40 pages as "7(iv)"."""
        m = LABEL.match(line)
        if not (m and m["num"] and m["close"] == "." and self.stack):
            return False
        root = self.stack[0]
        rest = line[m.end() :].lstrip()
        return (
            root.kind == "num"
            and _follows(root.value, _number(m["num"]), MAX_ITEM_GAP)
            and INSTRUCTION.match(rest) is not None
        )

    def _count_quotes(self, text: str) -> None:
        if self.quotes:
            self.quoted = max(0, self.quoted + text.count("“") - text.count("”"))

    # Headings.

    def _structure(self, page: int, line: str) -> bool:
        """CHAPTER 2, SCHEDULE – II, FORM 'A', with or without a title on the same line."""
        m = STRUCTURE.fullmatch(MARKER.sub("", line, count=1) if MARKER.match(line) else line)
        if not m or len(line.split()) > TITLE_WORDS + 3:
            return False
        if not (self.closed or m["kind"].isupper()):
            return False  # "... specified in" / "Schedule III of these regulations"
        rest = m["rest"].strip()
        if rest == ".":
            return False  # "Schedule III." ends a sentence
        title = re.sub(r"^[-–—:.]\s*", "", rest)
        if rest and not (rest[0] in "-–—:." or rest.isupper()) or VERB.search(title):
            return False  # "Schedule VIII or enzymes", "Appendix B. It shall conform"
        kind = m["kind"].lower()
        name = f"{kind.title()} {m['id']}"
        self.sections.pop("group", None)
        if kind in OWN_NUMBERING:
            if self.prefix is None:
                self.main = (self.sections, self.last_dotted)
            self.own_dotted = False
            self.sections = {"schedule": name}
            self.prefix = name
            self.stack = []
        elif kind == "part":
            self.sections = {k: v for k, v in self.sections.items() if k == "schedule"}
            self.sections["part"] = name
        else:
            self.sections.pop("chapter", None)
            if "schedule" in self.sections and "part" not in self.sections:
                # A chapter after a schedule is back in the main text.
                self.sections, self.prefix, self.stack = {}, None, []
            self.sections["chapter"] = name
        self.section_kind = "schedule" if kind in OWN_NUMBERING else kind
        if title:
            self.sections[self.section_kind] = f"{name}: {title}"
        self.restart = True
        self.start(page, "heading")
        assert self.current is not None
        self.current.clause = self.prefix  # not the clause before the heading
        self.add(page, line, body=False)
        self.flush()
        self.pending = None if title else "section"
        return True

    def _group(self, page: int, line: str) -> bool:
        """A group heading: "II. GOOD FOOD HYGIENE PRACTICES", or "A." alone with its title in
        capitals on the next line. The capitals are signal enough, without the line before
        ending a sentence (page 91 of the licensing compendium starts with one)."""
        if self.pending == "group":
            self.pending = None
            label_page, label = self.group_label
            if line.isupper() and len(line.split()) <= TITLE_WORDS + 3:
                self._open_group(label_page, f"{label}\n{line}", f"{label} {line}")
                return True
            self.add(label_page, label)  # "I." was text after all
            return False
        if GROUP_LABEL.fullmatch(line) and self.closed:
            self.pending, self.group_label = "group", (page, line)
            return True
        if GROUP.fullmatch(line) and len(line.split()) <= TITLE_WORDS + 3:
            self._open_group(page, line, line)
            return True
        return False

    def _open_group(self, page: int, text: str, name: str) -> None:
        """The group numbers its items from 1: what was open before it is closed."""
        self.stack, self.restart = [], True
        self.sections["group"] = name
        self.start(page, "heading")
        self.add(page, text, body=False)
        self.flush()

    def _section_title(self, line: str) -> bool:
        """The line under "CHAPTER 2": "LABELLING OF PREPACKAGED FOODS"."""
        words = line.split()
        if len(words) > TITLE_WORDS or LABEL.match(line) or line[-1] in ",;":
            return False
        if not (line.isupper() or (len(words) <= 8 and line[0].isupper())):
            return False
        kind = self.section_kind
        self.sections[kind] = f"{self.sections[kind]}: {line.rstrip(' .:-–—')}"
        # The heading element just emitted gets its title as text.
        last = self.elements[-1]
        last.text = f"{last.text}\n{line}"
        last.heading = self.heading()
        self.current = None
        return True

    def _is_title(self, text: str) -> bool:
        """A regulation's title on its own: "General Requirements", "ATTA", "MAIDA:"; not a
        sentence ("It shall conform to the following standards, namely:-")."""
        words = text.split()
        if not 0 < len(words) <= TITLE_WORDS or not text[0].isupper():
            return False
        if text.isupper():
            return True
        return text[-1] not in ",;:?-–—" and not RUNS_ON.search(text) and not VERB.search(text)

    def _set_title(self, title: str) -> None:
        """The title of the innermost open clause."""
        if self.stack:
            self.titles[self._paths()[-1]] = title.strip().rstrip(" .:-–—")
            if self.current is not None:
                self.current.heading = self.heading()

    # Labels.

    def _labels(self, page: int, line: str, text: str, inline: bool) -> str | None:
        """Takes the labels at the start of the text ("(1) (a) The ...", "1. (1) These ...",
        "2. Definitions.- (1) In ..."), opens their clauses and starts an element with the line;
        returns the text after them. None when the text doesn't start with a label."""
        if not (self.ended or inline):
            return None
        taken = self._take(text, inline)
        if taken is None:
            return None
        self.start(page)
        level, rest = taken
        separated = False  # a title ended by ".-": the text after it is text
        while True:
            titled = self._titled(level)
            if titled:
                self.titles.pop(self._paths()[-1], None)  # a title of a clause numbered alike
                if (m := TITLE_THEN_TEXT.match(rest)) and not VERB.search(m["title"]):
                    self._set_title(m["title"])  # "Definitions.- (1) In ..."
                    rest, separated = rest[m.end() :], True
            taken = self._take(rest, inline=True) if rest else None
            if taken is None:
                break
            level, rest = taken
        assert self.current is not None
        self.current.clause, self.current.heading = self.clause(), self.heading()
        body = True
        if titled and not rest:
            self.pending = "title"  # "1." alone: the title is on the next line
            body = False
        elif titled and not separated and self._is_title(rest) and not text.endswith("?"):
            self._set_title(rest)  # "2.4.1 ATTA"
            body = False
        self.add(page, line, body=body)
        return rest

    def _take(self, text: str, inline: bool = False) -> tuple[_Level, str] | None:
        """The label at the start of the text, if it opens a clause: pushed on the stack, with
        the text after it."""
        m = LABEL.match(text)
        if not m:
            return None
        rest = text[m.end() :]
        if m["dotted"]:
            parts = tuple(int(p) for p in m["dotted"].split("."))
            if inline or not self._dotted(parts, rest):
                return None
            level = _Level("dotted", parts, m["dotted"])
            main = self.main[1] if self.prefix and self.main and not self.own_dotted else None
            if main and parts[0] == main[0] and parts > main:
                # FPSFA chapter 3 prints "Appendix 1: Chemical Information of Some Steviol
                # Glycoside" between 3.2.8 and "3.2.9 Preservatives": the chapter carries on.
                # (Not in a schedule with section numbers of its own: licensing's Schedule 4
                # numbers 1.1 to 10.05 while its regulations run 1.1 to 3.x.)
                self.sections, self.prefix = self.main[0], None
            self.own_dotted = self.prefix is not None
            self.stack = [level]
            self.last_dotted = parts
            self.restart = False
            return level, rest.lstrip(" :")
        if m["num"] and inline:
            return None  # "1. (1) These" yes; "(1) 2. ..." isn't a nesting anyone prints
        choices = _readings(m)
        if not choices or CROSS_REFERENCE.match(rest.strip()):
            return None
        level = self._place(choices)
        if level is None and m["paren"] == "l":  # the Act prints "(l)" for "(1)" in places
            level = self._place([_Level("(num)", (1, ""), "(1)")])
        if level is None:
            return None
        return level, rest.strip()

    def _titled(self, level: _Level) -> bool:
        """Sections and numbered regulations or items have titles; the items of a numbered
        list inside a numbered item don't ("2. Phosphorous (P) - Calcium phosphate tribasic")."""
        if level.kind not in TITLED:
            return False
        i = self.stack.index(level)
        return i == 0 or self.stack[i - 1].kind == "dotted"

    def _dotted(self, parts: tuple[int, ...], rest: str) -> bool:
        """Whether "2.4.1" at the start of a line is a section number, not a value that a
        wrapped line starts with ("0.5", "55.6", "3.0") or an item numbered like a section.
        Section numbers move forward, except after a heading (Schedule 4's parts each start
        again). Amendments cite sections of the regulation they amend, so theirs are never
        labels."""
        if self.quotes or not AFTER_DOTTED.match(rest) or parts[0] == 0:
            return False
        if DOTTED_REFERENCE.match(rest):
            return False
        if parts[0] > MAX_DOTTED:
            return False
        last = self.last_dotted
        if last is None or self.restart:
            return True
        if parts[0] == last[0]:
            return parts > last
        # Into the next chapter, or a new top category ("1.0 Dairy products" after "16.0":
        # Appendix A lists its categories again with descriptions). "10.01" under 2.2.1 and
        # "1.3" among 2.3.x are items numbered like sections, not sections.
        return parts[0] == last[0] + 1 or (bool(rest.strip(" :")) and not any(parts[1:]))

    def _place(self, choices: list[_Level]) -> _Level | None:
        """Puts the label where it continues an open level or opens a new one."""
        siblings = []
        for choice in choices:
            for i in range(len(self.stack) - 1, -1, -1):
                open_ = self.stack[i]
                gap = MAX_ITEM_GAP if choice.kind == "num" else MAX_GAP
                if open_.kind == choice.kind and _follows(open_.value, choice.value, gap):
                    siblings.append((i, choice))
                    break
        firsts = [c for c in choices if c.value[0] == 1 and not c.value[1]]
        if not firsts and not self.stack:
            # Nothing open: a numbering may start past 1 (a schedule's list, a document whose
            # first page is a scan).
            firsts = [c for c in choices if c.kind == "num" and c.value[0] <= MAX_ITEM_GAP]
        if not firsts and self.stack and self.stack[-1].kind == "dotted":
            # A numbered list under a section whose first items are table rows: FPSFA's 3.2.1
            # lists colours in a table, then "2. SUNSET YELLOW" as text.
            firsts = [c for c in choices if c.kind == "num" and c.value[0] <= MAX_ITEM_GAP]
        if self.restart and firsts:
            # Numbering starts again after a heading; 4 after "CHAPTER 2" carries on instead.
            root = self.stack[0].kind if self.stack else None
            for choice in firsts:
                if choice.kind == root or root is None:
                    self.stack = [choice]
                    self.restart = False
                    return choice
        new_level = firsts[0] if firsts else None
        if siblings and not (new_level and self.list_follows):
            i, choice = max(siblings, key=lambda s: s[0])  # the deepest
            self.stack = self.stack[:i] + [choice]
        elif new_level is not None:
            choice = new_level
            same = [i for i, level in enumerate(self.stack) if level.kind == choice.kind]
            if choice.kind == "num" and not any(
                level.kind in ("num", "dotted") for level in self.stack
            ):
                self.stack = [choice]  # "1." after a preamble's "(i)", "(ii)": the first regulation
            elif len(same) < MAX_SAME_KIND:
                # A new level, even of an open kind: the Act's (zf) has its own (a), (b); FPSFA
                # numbers a list inside "3. Protein rich wheat flour". Later labels close it:
                # (zg) continues the outer level.
                self.stack.append(choice)
            else:
                # A third level of one kind is a new list in the inner one, not deeper: nesting
                # without a limit ran away to "10.05(h)(3)(2)(2)(5)(5)(11)(1)".
                self.stack = self.stack[: same[-1]] + [choice]
        else:
            return None
        self.restart = False
        return choice


def _readings(m: re.Match) -> list[_Level]:
    """What the label can be: (i) is a letter or a Roman numeral."""
    if m["num"] and m["close"] == ".":
        return [_Level("num", _number(m["num"]), m["num"])]
    # "5)" and "a)" are misprints of "(5)" and "(a)" (fpsfa-2011 has "5) Use of Lake Colours"
    # between "(4)" and "(6)"), so they continue the same levels.
    label = m["num"] or m["paren"] or m["half"]
    shown = f"({label})"
    if label[0].isdigit():
        return [_Level("(num)", _number(label), shown)]
    readings = []
    if label.islower():
        if (n := _letters(label)) is not None:
            readings.append(_Level("alpha", (n, ""), shown))
        if (n := _roman(label)) is not None:
            readings.append(_Level("roman", (n, ""), shown))

    elif m["paren"]:
        if len(label) == 1:
            readings.append(_Level("upper", (ord(label) - 64, ""), shown))
        if (n := _roman(label.lower())) is not None:
            readings.append(_Level("uroman", (n, ""), shown))
    return readings


def _number(label: str) -> tuple[int, str]:
    m = re.fullmatch(r"(\d+)([A-Z]*)", label)
    assert m
    return int(m[1]), m[2]


def _letters(label: str) -> int | None:
    """a-z 1-26; then za, zb ... (the Act) or aa, bb ... both count on from 27."""
    if len(label) == 1:
        return ord(label) - 96
    if label[:-1] == "z" * (len(label) - 1):
        return 26 * (len(label) - 1) + ord(label[-1]) - 96
    if len(set(label)) == 1:
        return 26 * (len(label) - 1) + ord(label[0]) - 96
    return None


def _roman(label: str) -> int | None:
    if not label or any(c not in ROMAN for c in label):
        return None
    total = 0
    for a, b in zip(label, label[1:] + " ", strict=True):
        value = ROMAN[a]
        total += -value if b != " " and ROMAN[b] > value else value
    return total if 0 < total < 40 else None


def _follows(before: tuple, label: tuple, gap: int) -> bool:
    (n0, s0), (n, s) = before, label
    if n == n0:
        return s > s0  # (2A) after (2)
    return n0 < n <= n0 + gap and s in ("", "A")


# Dates.


def find_dates(
    doc_type: str, pages: Sequence[tuple[int, Sequence[Block]]], elements: Sequence[Element]
) -> Dates:
    dates = Dates()
    english = "\n".join(e.text for e in elements if e.kind != "table")
    flat = " ".join(english.split())
    if doc_type in ("act", "regulation", "amendment"):
        if m := SIGNED.search(flat):
            dates.notified_on = _date(m["date"])
        if m := NOTIFICATION_NO.search(flat):
            dates.notification_no = m["no"].strip()
        for _, blocks in pages[:2]:  # the masthead is on page 1, in any language's block
            for block in blocks:
                if dates.published_on is None and (m := MASTHEAD.search(block.text)):
                    dates.published_on = _ymd(m)
        for element in elements:
            if element.kind == "text" and (m := IN_FORCE.search(element.text)):
                text = " ".join(element.text.split())
                dates.in_force_text = text[:500]
                after = " ".join(element.text[m.end() :].split())
                if ON_PUBLICATION.match(after):
                    dates.in_force_on = dates.published_on
                elif (d := DAY_MONTH_YEAR.search(after[:40])) is not None:
                    dates.in_force_on = _ymd(d)
                break
    elif doc_type == "compendium":
        notes = [e for e in elements if e.heading == "Note" and e.kind == "text"]
        note = " ".join(" ".join(e.text.split()) for e in notes)
        found = [_ymd(d) for d in DAY_MONTH_YEAR.finditer(note)]
        dates.consolidated_to = max((d for d in found if d), default=None)
    return dates


def _date(text: str) -> date | None:
    m = DAY_MONTH_YEAR.match(text)
    return _ymd(m) if m else None


def _ymd(m: re.Match) -> date | None:
    try:
        return date(int(m["year"]), MONTHS[m["month"].lower()], int(m["day"]))
    except ValueError:
        return None
