-- What an index was built from (Topic 14): a hash of every chunk's text, pages and clause, and
-- the chunker and model. `regrag refresh` builds a new index only when the documents would give
-- a different one: a run that parsed nothing new (or re-tried pages that still fail) is a no-op.
-- NULL for indexes built before this: the first refresh builds once.
ALTER TABLE search_indexes ADD COLUMN input_sha256 text;
