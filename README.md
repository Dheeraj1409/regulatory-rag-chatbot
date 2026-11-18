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
| Structure: clauses, headings, dates | Next |
| Test set, chunking, search, reranking, answers, evals, amendments, chat page, production | To do |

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
  their Hindi and are set aside with it; Topic 4 reads them from `blocks`.
- Symbol-font characters can be lost ("Gamma (γ) isomer" reads "Gamma ()").

## Layout

| Path | What it holds |
|---|---|
| `corpus/` | The source documents: hand-picked list, download script, manifest, PDFs (not in git) |
| `src/regrag/` | The package: `config.py` settings, `gateway.py` the gateway client, `db.py` connections and migrations, `migrations/` the schema, `parse.py` a PDF page to blocks (text layer, tables, OCR), `clean.py` furniture, languages, tables over page breaks, page text, `ingest.py` the corpus into the `pages` table with skip-unchanged and a report, `cli.py` the `regrag` command |
| `tests/` | The gateway client against a fake gateway; the schema and ingestion against a real Postgres, in a throwaway database; parsing and cleaning, including the bake-off's worst pages (skipped without `corpus/pdfs/`) |
| `docker-compose.yml` | Postgres 18 with pgvector on 127.0.0.1:5434 (the gateway's Postgres is on 5433) |

## Quick start

```bash
cd corpus && python3 download.py && cd ..   # the 56 PDFs into corpus/pdfs/
docker compose up -d                         # Postgres + pgvector
uv sync
cp .env.example .env                         # then set GATEWAY_API_KEY, below
uv run regrag migrate
sudo apt install tesseract-ocr tesseract-ocr-hin   # OCR for the scanned pages
uv run regrag parse                          # ~4 minutes; prints a report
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
