# RAG Based Chatbot over FSSAI Regulations

A question-answering assistant over Indian food-business regulations (FSSAI rules, labelling
and claims regulations, their amendments and notices). Every answer cites the exact document,
page and clause it came from, or says the documents do not answer the question. Questions can
be in English or Hinglish; answers are in English. It gives information from the regulations,
not legal advice.

The point of the project is measured retrieval quality: a 120-question test set, and a
before/after table for every choice (chunk size, keyword vs vector vs hybrid search, reranking,
question rewriting, number of passages, embedding model).

Spec: `../Projects/Project 2 — Regulatory RAG with Evals.pdf`

## Status

| Step | State |
|---|---|
| Corpus: 56 official FSSAI PDFs downloaded, with a manifest | Done (see [`corpus/README.md`](corpus/README.md)) |
| Foundation: stack, storage, gateway wiring, data model | Done |
| Parsing: text and scanned pages, tables, OCR quality, failed pages | Built (see [Parsing](#parsing)); the 24 scanned pages wait for Tesseract |
| Structure: clauses, headings, dates | Built (see [Structure](#structure)) |
| Test set and retrieval evals | Next |
| Chunking, search, reranking, answers, answer evals, amendments, chat page, production | To do |

## How it fits together

Offline jobs (parse, chunk, embed, index) write to Postgres; the online service (API and chat
page) only reads from it. Every LLM and embedding call goes through the LLM gateway
(`../llm_gateway`), tagged with the pipeline step it belongs to.

## Foundation decisions

| Decision | Choice | Why |
|---|---|---|
| Framework | None: our own pipeline code and focused libraries (no LangChain or LlamaIndex) | The experiments change exactly the steps a framework hides; clause- and table-aware chunking and side-by-side indexes need our own code anyway; a trace is one record we build as we go |
| LLM and embedding calls | The gateway, through the `openai` SDK (`extra_body={"gateway": ...}`) | Budgets, rate limits, fallbacks, traces and cost per step without writing them again; shows the gateway works as a drop-in for OpenAI |
| Feature tags | `embed-index`, `embed-query`, `rewrite`, `answer`, `judge`, `check` | Cost and latency per pipeline step; bulk indexing never counts toward the cost of an answer |
| Gateway app | `regrag`, on the gateway's default rules (exact cache per user, guardrails flag) | Never a semantic cache on answers: questions a number apart embed almost the same (the gateway's sweep: precision 0.86 at similarity 0.96). The load test's stand-in app `regulatory-rag` keeps its own rules |
| Storage | Postgres 18 + pgvector, in its own container | One store for documents, chunks and vectors. Vector search is exact: a few thousand rows per index take milliseconds. HNSW only if search gets slow |
| Keyword search (BM25) | In-process `bm25s`, one per index, built from Postgres (Topic 7) | Postgres's `ts_rank` has no IDF, so it isn't BM25. One BM25 index over the shared chunks table would mix the statistics (IDF, average length) of every chunking in it. Our own tokenizer keeps clause numbers like `2.4.5(3)` whole. Scale-up path: pg_search or OpenSearch behind the same function |
| Side-by-side indexes | `search_indexes`: one chunking with one embedding model; one is active | Experiments compare indexes on the same test set; the API answers from the active one; switching is one update |
| Test-set labels | Document + page + clause, never chunk ids | Labels survive re-chunking: a hit is a passage of the right document that covers the right page |
| Migrations | Plain SQL files, applied in order by `regrag migrate` | There's no ORM here, so Alembic would bring in SQLAlchemy just for migrations |
| Async | psycopg 3 and `AsyncOpenAI` | The API serves many users at once; ingestion embeds in batches |

The answer model is `standard` (the local llama3.2) for now, which is enough for wiring. The
spec's faithfulness target needs a stronger model, which waits on a hosted provider in the
gateway.

## Parsing

`regrag parse` turns every PDF in `corpus/manifest.csv` into one row per page in Postgres: the
English text with tables as Markdown (what chunking reads), and every block found on the page
with its box, kind and language, including what was set aside. It prints a report: documents
added, changed, parsed again or skipped; pages by status; failed pages with the reason;
low-quality OCR pages, worst first (the manual fix list); large images that weren't read.
`regrag page DOC PAGE [--blocks]` shows one page.

### Which library: a bake-off on the eight hardest pages

| Page | PyMuPDF | pdfplumber | Docling |
|---|---|---|---|
| Claims table, merged cells (`claims-compendium` p9) | Rows right; its own cell text broke numbers ("0.12 g" → "012g"), fixed by reading the characters in each cell | "Rich / High" row split into stray columns | Rows shifted: "Free" on the Protein row |
| Additive tables (`fpsfa-comp-app-a` p75) | Right | Right | Right, 14 s |
| Table pasted in as an image (`fpsfa-comp-ch3` p36) | Needs OCR | Needs OCR | A table, with OCR errors ("C38HeoO18") |
| Scanned notice (`notice-100-percent-claim` p1) | Needs OCR | Needs OCR | Two garbled lines |
| Time per page (CPU) | 0.1–2 s | 0.1–0.6 s | 1–114 s, plus 2 GB of torch |

PyMuPDF won on the text-layer pages, which are 98% of the corpus. Docling's one win is four pages
of steviol glycoside chemical names, which isn't worth its weight here. PyMuPDF is AGPL; for a
closed product that means a commercial licence or pdfplumber plus our own table fixes.

### What the parser does, and why

| Problem (measured on this corpus) | What the parser does |
|---|---|
| A table cell's text from PyMuPDF loses spaces and decimal points; one text run crosses two cells ("10.   Sugars") | Each cell takes the characters whose centre is inside it |
| A merged cell ("11. Protein" over the Source and Rich / High rows) | Copied into every row its box spans, so a row stands alone when chunked. Not copied sideways: a cell across all columns is a group heading |
| A table runs over pages, and its merged cells with it: 256 pages of the additive appendix lose their food category | A page that starts with a table as wide as the one the page before ends with continues it: repeated header rows skipped, empty label columns on the left filled from the last row before; never the value or note columns |
| "≥10⁸ CFU" reads "≥108" | A superscript number after a digit gets a caret: "≥10^8" |
| Tables printed without lines (`contaminants-2011`, `fpsfa-2011`) come out as "1 Lecithin GMP GMP GMP GMP" | PyMuPDF's ONNX layout model finds them (`use_layout`). It also rejects boxed paragraphs that ruling lines alone take for tables and cut mid-word ("recommended dail \| y allowance"). 5x the time, measured on every 8th page |
| The layout model's ONNX sessions and numpy start a thread per core in every worker: 16 workers × 62 threads swapped the machine | Each worker runs one thread; half the CPUs as workers. The corpus parses in under 4 minutes |
| Gazettes print Hindi first, then English | Devanagari blocks are set aside: kept in `blocks`, left out of `text` |
| 2011–2018 Gazettes use legacy Hindi fonts: their Hindi extracts as Latin gibberish ("vkSj" is और); `nutra-2016`'s main Hindi font has no name that says so | Font name where it says so (Chanakya, Kruti Dev, Walkman); otherwise words: legacy Hindi's function words ("ds", "dh", "esa") and word shapes ("fofu;e", "[kk\|"). 0 of ~18,900 blocks in the English-only documents misjudged; ~95% of `nutra-2016`'s Hindi blocks caught before short ones are settled |
| Short blocks ("NOTIFICATION", "(2)") are too short to judge | They take the language of the nearest judged block in Latin letters. Devanagari is known at any length, so a short Latin block is English or legacy Hindi, never Unicode Hindi |
| Running headers and footers, page numbers; PyMuPDF sometimes puts the header and the page's first line in one block | Peeled off line by line at the top and bottom of the page: page numbers, lines repeated on 15% of a document's pages, and the Gazette's own header, masthead codes and colophon (a 3-page notification's header can't repeat enough) |
| A page with no text layer: a scan, a table as a picture, a logo drawn in vector shapes | Rendered at 300 dpi and read by Tesseract (`eng+hin`, so Hindi is recognised and set aside); quality = mean word confidence, below 0.80 the page is kept and flagged `low_quality` |
| A Gazette's page 1 masthead: "PART III—Section 4" mid-page, "5361 GI/2025" and the page number "(1)" at the foot (found in Topic 4: structure read "(1)" as a clause) | Furniture: the Gazette's own words, and a bracketed number equal to the page's own number. "(3)" at the foot of page 1 is still a clause |
| A blank page | `empty`, not failed |
| A page that can't be read | `failed`, with the reason, and its document is parsed again on the next run |
| Unchanged files | Skipped when the file's sha256 (of the bytes on disk) and the parser version match the last parse and no page failed; `--force` parses all |

### Results (all 56 documents)

| | |
|---|---|
| Pages | 1,955: 1,928 ok, 3 empty (blank), 24 failed (need OCR; Tesseract isn't installed yet) |
| English text | 3.37 M characters on 1,664 pages; 264 pages are all Hindi (Gazette Hindi halves) |
| Tables | 1,380 English tables kept as tables; 592 carry on from the page before |
| Set aside | 3,505 Hindi blocks, 314 legacy-font Hindi blocks, 2,008 headers, footers and page numbers |
| Time | 227 s on 8 worker processes (16 logical CPUs); 10 MB in Postgres |

Known limits, for later topics:
- Tables without ruling lines: a cell that wraps becomes a row of its own ("0.01 (on whole" then
  "basis)"), and merged cells aren't known. Mostly the 2011 originals, which the compendiums
  supersede.
- Large images on text pages aren't read (10 pages: logos, sample labels, two image tables in
  `fpsfa-comp-ch3`); the report lists them.
- Header rows aren't repeated on a continued table's page (claims p9 has none): chunking (Topic 6)
  repeats them.
- A Gazette's number and date ("No. 501] NEW DELHI, ... NOVEMBER 18, 2020") share a block with
  their Hindi and are set aside with it; structure reads the date from `blocks`.
- Symbol-font characters can be lost ("Gamma (γ) isomer" reads "Gamma ()").

## Structure

`regrag parse` also turns each document's pages into **elements**, in reading order: headings,
paragraphs and tables, each on one page, with its clause number and the headings above it; and
it reads the document's dates. Chunking reads elements, so every chunk knows its document,
pages, clause and section heading; citations and test-set labels use the page and clause.
`regrag structure` builds them again from the stored pages without parsing (5 s instead of 4
minutes); `regrag outline DOC [--page N] [--skipped]` shows one document.

```
$ uv run regrag outline labelling-2020 --page 30
Food Safety and Standards (Labelling and Display) Regulations, 2020
  F. No. 1-94/FSSAI/SP(Labelling)/2014(Pt-2); notified 2020-11-17; published 2020-11-18; in force 2020-11-18
  # Chapter 2: LABELLING OF PREPACKAGED FOODS > Labelling Requirements
p30   text      5                        5. Labelling Requirements. -In addition to general requirements ...
p30   text      5(1)                     (1) The Name of Food: Every package of food shall carry name of ...
p30   text      5(1)(a)                  (a) Where a food is specified by certain essential composition ...
```

### Clause numbers

The documents number their text in levels, and not the same way: regulation 5, sub-regulation
(3), clause (b), sub-clause (iv) is cited "5(3)(b)(iv)"; FPSFA numbers sections "2.4.1" and items
inside them, "2.4.1(3)(1)"; a schedule numbers its own text, "Schedule II, 2.2(1)". The parser
keeps a stack of open levels. A line that starts with a label opens a clause when the label
continues an open level of its kind or starts a new one; anything else is text that happens to
start like a label.

| Problem (measured on this corpus) | What the parser does |
|---|---|
| A wrapped line starts with "(2) of section 92" or "2019. The objections ..." | A label must continue a level ((b) after (a), 5 after 4, (2A) after (2), gaps of up to 3 for omitted clauses) or start one ((1), (a), (i), 1.); and the line before mustn't end in a cross-reference word ("specified in sub-section"). Ending in any lowercase word rejected 1,511 lines, most of them real labels: titles and list items end without a full stop |
| (i), (v), (x) are letters or Roman numerals | Whichever continues an open level; after a line ending in ":" or "-", a new level first: "(h) ... includes:-" / "(i)" |
| The Act nests (a) inside (zf); FPSFA numbers a list inside an item ("3. Protein rich wheat flour" / "1. ... means") | A new level may repeat an open kind, at most twice. Without the limit, lists ran away to "10.05(h)(3)(2)(2)(5)(5)(11)(1)" |
| Decimals start wrapped lines ("15.0 per cent", "7.5 - 12.5") and items are numbered like sections ("10.01" under 2.2.1) | A section number is followed by a capital, moves forward within its chapter or into the next, and starts again only after a heading (Schedule 4's parts each restart at 1.1) |
| FPSFA prints items 4–14 of 2.4.6 as table rows, then "15." as text | Numbered items may skip up to 20 |
| "SCHEDULE-I" after a table caption; "... specified in" / "Schedule III." | A heading in capitals stands alone; in mixed case it must follow a line that ends a sentence, and not end with a full stop itself |
| Licensing's Schedule 4 groups items under "A. SANITARY AND HYGIENIC REQUIREMENTS ...", "II. GOOD FOOD HYGIENE PRACTICES" | A lettered or Roman line in capitals is a group heading: its items number from 1 again |
| "5) Use of Lake Colours" between "(4)" and "(6)"; the Act's "(l)" for "(1)" | "5)" continues "(5)"'s level; "(l)" is read as "(1)" when no letter fits |
| An amendment quotes the text it inserts: '... substituted, namely:- “(1) Every packaged food ...”' | Labels inside quotes number the amended regulation, so they're skipped: quoted text is cited by the amendment's own clause, "2(c)(i)". A quote left open ends at the next instruction ("18. In the said regulations, ..."): nutra-amd-1 would otherwise cite 40 pages as "7(iv)" |
| Compendiums mark amended text: "4[2.2 Coffee-Chicory Mixture" | The marker stays in the text (amendments, Topic 12, read it) and is skipped when looking for a label |
| A compendium's or amendment's closing note lists notifications "1. F. No. ..., 2. ..." | Not clauses: heading "Note" |
| A clause runs over a page break | Two elements with the same clause, so chunks get exact page ranges |

The headings above an element are the chapter, part, schedule or group, and the titles of its
open clauses: "Chapter 2: LABELLING OF PREPACKAGED FOODS > Labelling Requirements". A title is a
name, not a sentence: "It shall conform to the following standards, namely" isn't one.

### Dates

| Date | Where it's read | Found |
|---|---|---|
| `notified_on`: signed | "New Delhi, the 8th August, 2025" | 33 of 33 acts, regulations and amendments |
| `published_on`: the Gazette issue | Its masthead, "NEW DELHI, TUESDAY, AUGUST 12, 2025", in a block set aside with its Hindi | 29 of 33: the Act and the three 2011 originals are FSSAI's typed copies, not Gazette prints |
| `in_force_on` | "They shall come into force on 01 July, 2026"; "on the date of their publication" is `published_on` | 32 of 33: the Act's is "such date as the Central Government may appoint" |
| `in_force_text` | That clause, whole: exceptions and compliance dates ("FBOs shall comply ... by 1st January, 2022") | 32 of 33 |
| `notification_no` | "F. No. SS-T017/1/2023-Standard-FSSAI.—Whereas": how compendiums and later amendments cite it | 32 of 33 |
| `consolidated_to`: compendiums | The latest date in the closing note's list of amendments | 7 of 14: the FPSFA chapters and the licensing compendium have no note |

Notified isn't in force: four amendments in the corpus are notified but not yet in force (as of
2026-11-18): `contaminants-amd-17` (in force 2026-12-01), `labelling-amd-5` and `vegan-amd-1`
(2027-07-01), `labelling-amd-6` (2028-07-01). An answer that quotes them must say so. The site's
dates (the manifest's `site_date`) differ from the signed date in 2 of 23 amendments, by 2 and 11
days; the text wins.

### Results

| | |
|---|---|
| Elements | 9,526: 762 headings, 7,384 paragraphs, 1,380 tables; 98.5% under a clause (the rest: notification preambles, "Whereas ...") |
| Clause numbers, checked by hand | A random 50 paragraphs, drawn after the rules were tuned on three other samples: the top level (regulation or section, with its schedule) right in 46 (92%), the whole path in 44 (88%). The misses: Schedule 4's lettered groups (twice; fixed since), a proviso after Appendix A's tables, a footnote number in Appendix B, and two sub-levels in the nutraceuticals compendium |
| Label-like lines that don't continue the numbering | 213 (`regrag outline DOC --skipped`): most are labels printed alone in tables-as-text, or a level the parser lost. The worst documents: fpsfa-comp-ch2-4 45, fpsfa-2011 25, licensing-compendium 24 |
| Time | 5 s for all 56 documents |

Known limits, for later topics:
- The 2011 FPSFA original and the licensing schedules are the messiest; the compendiums
  supersede the FPSFA original, and the test set (Topic 5) should lean on the compendiums.
- A clause number can repeat within a document (a list restarting at 1 in two places); its page
  tells them apart, which is why test labels carry both.
- Clause titles are found for regulations and sections, not for items of nested lists.

## Layout

| Path | What it holds |
|---|---|
| `corpus/` | The source documents: hand-picked list, download script, manifest, PDFs (not in git) |
| `src/regrag/` | The package: `config.py` settings, `gateway.py` the gateway client, `db.py` connections and migrations, `migrations/` the schema, `parse.py` a PDF page to blocks (text layer, tables, OCR), `clean.py` furniture, languages, tables over page breaks, page text, `structure.py` clauses, headings and dates, `ingest.py` the corpus into the `pages` and `elements` tables with skip-unchanged and a report, `cli.py` the `regrag` command |
| `tests/` | The gateway client against a fake gateway; the schema and ingestion against a real Postgres, in a throwaway database; parsing and cleaning, including the bake-off's worst pages (skipped without `corpus/pdfs/`); structure, on text printed the way the corpus prints it, and two real documents |
| `docker-compose.yml` | Postgres 18 with pgvector on 127.0.0.1:5434 (the gateway's Postgres is on 5433) |

## Quick start

```bash
cd corpus && python3 download.py && cd ..   # the 56 PDFs into corpus/pdfs/
docker compose up -d                         # Postgres + pgvector
uv sync
cp .env.example .env                         # then set GATEWAY_API_KEY, below
uv run regrag migrate
sudo apt install tesseract-ocr tesseract-ocr-hin   # OCR for the scanned pages
uv run regrag parse                          # ~4 minutes; pages, then elements; prints a report
uv run regrag structure                      # rebuild elements only (5 s); prints a report
uv run regrag outline labelling-2020 --page 30
uv run pytest
```

The gateway runs from `../llm_gateway` (its README), on 127.0.0.1:8000 with Ollama. Give this
project its own app and key there, and put the key in `.env`:

```bash
.venv/bin/gateway-admin create-app regrag
.venv/bin/gateway-admin create-key regrag --name dev   # prints the key once
```

`uv run regrag check` then prints one `ok` line each for Postgres, embeddings and chat.

With an old Docker Compose plugin (v2.3 here) and Docker 29, `docker compose` fails with "client
version 1.42 is too old"; prefix it with `DOCKER_API_VERSION=1.44`, or update the plugin.
