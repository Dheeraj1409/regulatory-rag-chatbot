-- The data model. Offline jobs (parse, chunk, embed) write it; the online service only reads.
-- Test-set labels name a document, page and clause, never a chunk id, and every chunk carries
-- those fields: labels stay valid however the documents are re-chunked.

CREATE EXTENSION IF NOT EXISTS vector;

-- One row per source PDF, from corpus/manifest.csv.
CREATE TABLE documents (
    doc_id      text PRIMARY KEY,  -- e.g. labelling-2020; citations and test labels use it
    doc_type    text NOT NULL
                CHECK (doc_type IN ('act', 'regulation', 'compendium', 'amendment', 'notice', 'faq')),
    regulation  text NOT NULL,     -- the regulation it belongs to, e.g. labelling, claims
    title       text NOT NULL,
    site_date   date,              -- as fssai.gov.in lists it; dates from the text come later
    url         text NOT NULL,
    sha256      text NOT NULL,     -- of the PDF: an unchanged file is skipped on the next run
    pages       integer NOT NULL CHECK (pages > 0)
);

-- The documents chunked one way and embedded with one model. Experiments build several side by
-- side and compare them on the test set; the API answers from the active one.
CREATE TABLE search_indexes (
    index_id     integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name         text NOT NULL UNIQUE,  -- e.g. clause-nomic
    chunker      jsonb NOT NULL,        -- the chunking settings it was built with
    embed_model  text NOT NULL,         -- questions are embedded with the same model
    dims         integer NOT NULL CHECK (dims > 0),
    status       text NOT NULL DEFAULT 'building' CHECK (status IN ('building', 'ready', 'failed')),
    active       boolean NOT NULL DEFAULT false,
    created_at   timestamptz NOT NULL DEFAULT now(),
    CHECK (NOT active OR status = 'ready')
);
CREATE UNIQUE INDEX search_indexes_one_active ON search_indexes (active) WHERE active;

-- A passage, with everything a citation needs.
CREATE TABLE chunks (
    chunk_id    bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    index_id    integer NOT NULL REFERENCES search_indexes ON DELETE CASCADE,
    doc_id      text NOT NULL REFERENCES documents,
    seq         integer NOT NULL,  -- its place in the document
    page_start  integer NOT NULL,
    page_end    integer NOT NULL,
    clause      text,              -- e.g. 2.4.5(3); null where the text has none
    heading     text,              -- the headings above it, e.g. "Chapter 2 > Nutrition information"
    content     text NOT NULL,     -- the passage as a citation shows it
    -- No fixed size, so indexes built with different models share the table. Searched exactly:
    -- a few thousand rows per index take milliseconds. An HNSW index needs a fixed size; it
    -- would be a partial index per index_id, added only if search gets slow.
    embedding   vector NOT NULL,
    UNIQUE (index_id, doc_id, seq),  -- also serves "WHERE index_id = $1"
    CHECK (page_start >= 1 AND page_end >= page_start)
);
