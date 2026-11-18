-- Parsing (Topic 3). A document's row is written when it is parsed. sha256 is of the file that
-- was parsed: with parser_version, it tells the next run whether the document can be skipped.
-- (Chunks of a document that has changed since an index was built are stale: Topic 7 checks.)

ALTER TABLE documents
    ADD COLUMN parser_version text,
    ADD COLUMN parsed_at      timestamptz;

-- Every page of every document, failed ones included: nothing is dropped without a trace.
CREATE TABLE pages (
    doc_id   text NOT NULL REFERENCES documents ON DELETE CASCADE,
    page     integer NOT NULL CHECK (page >= 1),
    method   text NOT NULL CHECK (method IN ('text', 'ocr')),
    status   text NOT NULL CHECK (status IN ('ok', 'low_quality', 'empty', 'failed')),
    quality  real CHECK (quality BETWEEN 0 AND 1),  -- OCR pages: mean word confidence
    -- The English text and tables (as Markdown) in reading order: what chunking reads.
    text     text NOT NULL,
    -- Everything found on the page, each with its box, kind and language: the Hindi and the page
    -- furniture that were set aside, and the large images, are here too.
    blocks   jsonb NOT NULL,
    error    text,  -- why a failed page failed
    PRIMARY KEY (doc_id, page),
    CHECK ((status = 'failed') = (error IS NOT NULL)),
    CHECK (method = 'ocr' OR quality IS NULL)
);
