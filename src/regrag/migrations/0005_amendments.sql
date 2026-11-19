-- Amendments (Topic 12): what each amendment notification changes, and the clauses of the
-- regulation as first published and of its compendiums that each change touched. Built from the
-- elements table and rebuilt whole by `regrag amendments` (a few seconds).

CREATE TABLE changes (
    change_id  serial PRIMARY KEY,
    amendment  text NOT NULL REFERENCES documents ON DELETE CASCADE,
    clause     text NOT NULL,     -- the instruction's label in the amendment: "3(c)"
    page       integer NOT NULL,  -- where the instruction is printed
    action     text NOT NULL CHECK (action IN ('substitute', 'insert', 'omit', 'renumber')),
    targets    text[] NOT NULL,   -- the clauses it changes: "2.1.7", "Schedule II, 1(3)"
    location   text NOT NULL,     -- as printed: "in regulation 2.1, for sub-regulation 2.1.7"
    new_text   text NOT NULL,     -- what it puts in ('' for an omission)
    serial     text,              -- a table row it names: "serial number 4"
    about      text[] NOT NULL    -- names it gives: "relating to ‘Lead’"
);

-- A change, found in a document of its regulation. In the original the clause is `amended`;
-- a compendium has `included` it (it prints the new text, or is consolidated past the
-- amendment), or not, or there's no telling (`unknown`).
CREATE TABLE change_links (
    change_id  integer NOT NULL REFERENCES changes ON DELETE CASCADE,
    doc_id     text NOT NULL REFERENCES documents ON DELETE CASCADE,
    clause     text NOT NULL,     -- the clause found: the target, or an ancestor (exact false)
    exact      boolean NOT NULL,
    page_start integer NOT NULL,
    page_end   integer NOT NULL CHECK (page_end >= page_start),
    status     text NOT NULL CHECK (status IN ('amended', 'included', 'not_included', 'unknown')),
    overlap    real,              -- share of the new text's 4-word runs the compendium prints
    anchor     text NOT NULL,     -- the clause's first words, normalized: a broader passage that
                                  -- holds them holds the clause
    PRIMARY KEY (change_id, doc_id, clause)
);
CREATE INDEX change_links_doc ON change_links (doc_id);
