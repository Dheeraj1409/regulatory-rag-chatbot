-- Structure (Topic 4): each document as the sequence a reader sees, every element with its page,
-- clause and headings; and the dates a citation needs. Built from the pages table, so it can be
-- rebuilt without parsing again (`regrag structure`).

-- A Gazette notification is signed on one date, published in an issue of a later date, and comes
-- into force on a third. Only the one that matters for "does this apply yet?" is in_force_on;
-- the others identify the document, as compendiums and later amendments cite it.
ALTER TABLE documents
    ADD COLUMN notification_no  text,  -- "SS-T017/1/2023-Standard-FSSAI", from "F. No. ..."
    ADD COLUMN notified_on      date,  -- signed: "New Delhi, the 8th August, 2025"
    ADD COLUMN published_on     date,  -- the Gazette issue's date, from its masthead
    ADD COLUMN in_force_on      date,  -- null when the text names no date ("as the Central
                                       -- Government may appoint")
    ADD COLUMN in_force_text    text,  -- the clause that says when, with its exceptions and
                                       -- compliance dates ("FBOs shall comply by 1st January, 2022")
    ADD COLUMN consolidated_to  date;  -- compendiums: the last amendment they include

-- Headings, paragraphs and tables in reading order. An element is on one page and under one
-- clause: a clause that runs over a page break is two elements, so chunks get exact page ranges.
CREATE TABLE elements (
    doc_id     text NOT NULL,
    seq        integer NOT NULL,  -- reading order in the document
    page       integer NOT NULL,
    kind       text NOT NULL CHECK (kind IN ('heading', 'text', 'table')),
    clause     text,  -- "5(3)(b)", "2.4.1(3)(1)", "Schedule II, 2.2(1)"; null before the first
    heading    text,  -- "CHAPTER 2: LABELLING OF PREPACKAGED FOODS > General Requirements"
    text       text NOT NULL,  -- a table's is Markdown
    continued  boolean NOT NULL DEFAULT false,  -- a table that carries on from the page before
    PRIMARY KEY (doc_id, seq),
    FOREIGN KEY (doc_id, page) REFERENCES pages ON DELETE CASCADE
);
CREATE INDEX elements_page ON elements (doc_id, page);
