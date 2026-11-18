"""Cleaning a parsed document: which blocks are page furniture (running headers and footers,
page numbers), which are Hindi, tables that run on from the page before, and the English text
that later steps read. This needs the whole document, so it runs once all its pages are parsed.

Gazette notifications print the Hindi version first and the English one after it. v1 answers in
English, so Hindi is set aside: kept in the page's blocks, left out of its text. Unicode Hindi is
easy to spot (Devanagari letters). Older Gazettes (2011-2018) use legacy Hindi fonts that put
Devanagari glyphs on Latin letters, so their Hindi extracts as Latin gibberish ("vkSj" is और).
That is caught by the font name where the font says what it is (Chanakya, Kruti Dev, ...), and
otherwise by the words: legacy Hindi is full of short function words that aren't English ("ds",
"dh", "esa") and of words no English word looks like ("fofu;e", "[kk|"). Measured on the corpus:
no block of the English-only documents is taken for Hindi, and about 95% of the blocks on the
Hindi pages of nutra-2016 are caught before short blocks are settled.

A block too short to judge takes the language of its nearest judged block on the page, once page
furniture is out of the way (the legacy-Hindi running header at the top of an English page would
otherwise pull the page's first short blocks into Hindi).

Long tables run over many pages, and a merged cell runs with them: the additive tables' food
category ("1.2.1.1 Fermented milks") is printed once, on the page where its rows start, so on the
next page "Gellan gum | 418 | GMP" says nothing about which food it's for. A table that carries
on from the previous page gets those row labels back.
"""

import math
import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import replace

from regrag.parse import DEVANAGARI, Block, Page, table_markdown

# और का की के को में से है हैं या कि पर ने इस उस जो वह यह लिए किसी भी तथा एवं अथवा होगा ... ग्राम
LEGACY_WORDS = frozenset(
    "ds dh dk dks esa ls vkSj gS gSa ;k fd ij us bl ml tks og ;g fy, fy;s fdlh Hkh rFkk ,oa "
    "vFkok gksxk gksxh gksaxs fd;k fd, x;k xbZ dj djsxk ugha xzke".split()
)
# A capital after a small letter (fnYyh), punctuation inside a word (fofu;e, [kk|, c<+ksRrjh), or
# & between digits (legacy fonts put the dash on &: "10&20 xzke").
LEGACY_SHAPE = re.compile(r"[a-z][A-Z]|[A-Za-z][\[;|ª¼½~<{]+[A-Za-z]|[A-Za-z]\||[a-z]\+|\d&\d")
MIN_WORDS = 10  # fewer words than this: too short to judge
LEGACY_SHARE = 0.2  # share of a block's words that look like legacy Hindi

# Running headers and footers start or end in these bands, as shares of the page height. Gazette
# headers end at about 6%; compendium footers start at 85% (landscape appendix pages) to 89%.
TOP_BAND = 0.10
BOTTOM_BAND = 0.84
EDGE_LINES = 3  # lines looked at, at the top of a block in the top band and the bottom of one below
REPEAT_SHARE = 0.15  # an edge line on at least this share of the pages (and on 2+) is furniture
PAGE_NUMBER = re.compile(r"(page\s*)?\d{1,4}(\s*(of|/)\s*\d{1,4})?|[-–]\s*\d{1,4}\s*[-–]", re.I)
# Every Gazette of India prints the same running header (English, Hindi, legacy-font Hindi), the
# same masthead on page 1 (codes, "PART III—Section 4", "5361 GI/2025" at the foot) and the same
# printer's colophon on its last page. Written out, because a 3-page notification's header isn't
# on enough pages to repeat (odd and even pages differ). Matched on _furniture_key: no spaces,
# digits as #.
GAZETTE = re.compile(
    r"#?(thegazetteofindia:extraordinary|\[?partiii[—-]sec(\.|tion)?#\]?|\[?भागiii[—-]खण्?ड#\]?"
    r"|#gi/#"
    r"|भारतकारा\S{0,3}पत्र:असाधारण|¹hkkxiiiµ\[k\.m#º|hkkjrdkjkti=k%vlk/kj\.k"
    r"|xxxgid[eh]xxx|regd\.no\.d\.l\.-#/#|cg-dl-e-#-#"
    r"|uploadedbydte\.ofprintingatgovernmentofindiapress,ringroad,mayapuri,newdelhi-#?"
    r"|andpublishedbythecontrollerofpublications,delhi-#\.)+#?"
)


def judge_language(text: str, legacy_font_share: float = 0.0) -> str | None:
    """'hi', 'hi-legacy' or 'en'; None when the block is too short to tell."""
    letters = sum(c.isalpha() for c in text)
    if letters == 0:
        return None
    if len(DEVANAGARI.findall(text)) * 3 >= letters:
        return "hi"
    if legacy_font_share >= 0.5:
        return "hi-legacy"
    words = [w for w in text.split() if any(c.isalpha() for c in w)]
    if len(words) < MIN_WORDS:
        return None
    legacy = sum(w in LEGACY_WORDS or bool(LEGACY_SHAPE.search(w)) for w in words)
    return "hi-legacy" if legacy >= LEGACY_SHARE * len(words) else "en"


def finish(pages: Sequence[Page]) -> None:
    """Marks a whole document's furniture, carries table rows over page breaks, decides each
    block's language, and sets page.text."""
    mark_furniture(pages)
    carry_over_tables(pages)
    for page in pages:
        body = _body(page)
        for block in body:
            block.lang = judge_language(block.text, block.legacy_font)
        settle_languages(body)
        page.text = page_text(page.blocks)


def mark_furniture(pages: Sequence[Page]) -> None:
    """Peels page furniture off the top lines of blocks that start in the top band and the
    bottom lines of blocks that end in the bottom band, into blocks of their own marked as
    furniture. A line is furniture when it's a page number, a Gazette header, or the same line
    (digits aside: page numbers change) at the edge of enough pages of the document. Line by
    line, because PyMuPDF sometimes puts a header and the first line of the page in one block."""
    pages_with: Counter[str] = Counter()
    for page in pages:
        keys = set()
        for block, top, bottom in _edge_blocks(page):
            lines = block.text.split("\n")
            ends = (lines[:EDGE_LINES] if top else []) + (lines[-EDGE_LINES:] if bottom else [])
            keys.update(_furniture_key(line) for line in ends)
        pages_with.update(keys)
    needed = max(2, math.ceil(REPEAT_SHARE * len(pages)))

    def furniture(line: str) -> bool:
        key = _furniture_key(line)
        return bool(
            PAGE_NUMBER.fullmatch(line.strip())
            or GAZETTE.fullmatch(key)
            or pages_with[key] >= needed
        )

    for page in pages:
        # A Gazette numbers its first page "(1)" at the foot; elsewhere "(3)" is a clause number.
        own_number = f"({page.number})"

        def on_page(line: str, own_number=own_number) -> bool:
            return furniture(line) or line.strip() == own_number

        edges = {id(block): (top, bottom) for block, top, bottom in _edge_blocks(page)}
        blocks = []
        for block in page.blocks:
            top, bottom = edges.get(id(block), (False, False))
            lines = block.text.split("\n")
            if block.kind == "table":
                _drop_header_rows(block, on_page)
            elif block.kind == "text" and all(GAZETTE.fullmatch(_furniture_key(x)) for x in lines):
                block.furniture = True  # the masthead sits mid-page on page 1
            elif top or bottom:
                blocks += _peel(block, top, bottom, on_page)
                continue
            blocks.append(block)
        page.blocks = blocks


def _peel(block: Block, top: bool, bottom: bool, furniture) -> list[Block]:
    """The block's furniture lines at its top and bottom as blocks of their own, and the rest."""
    lines = block.text.split("\n")
    head = tail = 0
    while top and head < min(EDGE_LINES, len(lines)) and furniture(lines[head]):
        head += 1
    while bottom and tail < min(EDGE_LINES, len(lines) - head) and furniture(lines[-1 - tail]):
        tail += 1
    blocks = []
    if head:
        blocks.append(replace(block, text="\n".join(lines[:head]), furniture=True))
    if head + tail < len(lines):
        block.text = "\n".join(lines[head : len(lines) - tail])
        blocks.append(block)
    if tail:
        blocks.append(replace(block, text="\n".join(lines[-tail:]), furniture=True))
    return blocks


def _drop_header_rows(table: Block, furniture) -> None:
    """The layout model sometimes takes the running header in as a table's first row: a row
    with a Gazette header and nothing but furniture besides is dropped."""
    rows = [
        row
        for row in table.rows or []
        if not (
            any(GAZETTE.fullmatch(_furniture_key(c)) for c in row if c)
            and all(furniture(c) for c in row if c)
        )
    ]
    if rows != table.rows:
        table.rows = rows
        table.text = table_markdown(rows) if rows else ""


def _edge_blocks(page: Page) -> list[tuple[Block, bool, bool]]:
    """Text blocks that start in the top band or end in the bottom band: (block, top, bottom)."""
    edges = []
    for block in page.blocks:
        top = block.bbox[1] <= TOP_BAND * page.height
        bottom = block.bbox[3] >= BOTTOM_BAND * page.height
        if block.kind == "text" and (top or bottom):
            edges.append((block, top, bottom))
    return edges


def carry_over_tables(pages: Sequence[Page]) -> None:
    """A page that starts with a table of the same width as the table the page before ends with
    continues it. Header rows repeated at its top are skipped; then each column left of the first
    filled cell is empty because a row label from the page before runs on: it gets that label,
    down to the row with a label of its own. Columns further right (notes, values) are never
    filled: an empty one there is really empty."""
    for before, page in zip(pages, pages[1:], strict=False):
        last, first = _body(before)[-1:], _body(page)[:1]
        if not (last and first and last[0].kind == first[0].kind == "table"):
            continue
        above, table = last[0].rows or [], first[0].rows or []
        if not above or not table or len(above[0]) != len(table[0]):
            continue
        first[0].continued = True
        top = 0
        while top < min(len(table), len(above)) and table[top] == above[top]:
            top += 1
        if top == len(table):
            continue
        labels = next((j for j, cell in enumerate(table[top]) if cell), 0)
        for j in range(labels):
            for row in table[top:]:
                if row[j]:
                    break
                row[j] = above[-1][j]
        first[0].text = table_markdown(table)


def _body(page: Page) -> list[Block]:
    return [b for b in page.blocks if not b.furniture and b.kind != "image"]


def _furniture_key(text: str) -> str:
    # Spacing varies ("THE   GAZETTE", "V e r s i o n"), so it's dropped along with the digits.
    return re.sub(r"\d+", "#", re.sub(r"\s+", "", text.lower()))


def settle_languages(blocks: Sequence[Block]) -> None:
    """Blocks too short to judge take the language of the nearest judged block in Latin letters
    (the earlier one on a tie); with none on the page, English. Unicode Hindi is recognised at
    any length, so a block left unjudged is in Latin letters: English or legacy Hindi, never
    Unicode Hindi. (Taking the nearest block of any kind lost the English heading "NOTIFICATION"
    under the Hindi signature above it.)"""
    judged = [i for i, b in enumerate(blocks) if b.lang in ("en", "hi-legacy")]
    for i, block in enumerate(blocks):
        if block.lang is None:
            nearest = min(judged, key=lambda j: abs(j - i), default=None)
            block.lang = blocks[nearest].lang if nearest is not None else "en"


def page_text(blocks: Sequence[Block]) -> str:
    """The English text and tables in reading order; what chunking reads."""
    kept = (b.text for b in blocks if b.kind != "image" and not b.furniture and b.lang == "en")
    return "\n\n".join(t for t in kept if t.strip())
