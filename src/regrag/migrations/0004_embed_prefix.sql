-- Whether an index's passages (and so its questions) were embedded with the model's task
-- prefixes, e.g. nomic's "search_document: " / "search_query: ". Topic 7 measures both ways.
ALTER TABLE search_indexes ADD COLUMN embed_prefix boolean NOT NULL DEFAULT true;
