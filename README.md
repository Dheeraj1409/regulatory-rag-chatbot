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
| Parsing: text and scanned pages, tables, OCR quality, failed pages | Next |
| Structure, test set, chunking, search, reranking, answers, evals, amendments, chat page, production | To do |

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

## Layout

| Path | What it holds |
|---|---|
| `corpus/` | The source documents: hand-picked list, download script, manifest, PDFs (not in git) |
| `src/regrag/` | The package: `config.py` settings, `gateway.py` the gateway client, `db.py` connections and migrations, `migrations/` the schema, `cli.py` the `regrag` command |
| `tests/` | The gateway client against a fake gateway; the schema against a real Postgres, in a throwaway database |
| `docker-compose.yml` | Postgres 18 with pgvector on 127.0.0.1:5434 (the gateway's Postgres is on 5433) |

## Quick start

```bash
cd corpus && python3 download.py && cd ..   # the 56 PDFs into corpus/pdfs/
docker compose up -d                         # Postgres + pgvector
uv sync
cp .env.example .env                         # then set GATEWAY_API_KEY, below
uv run regrag migrate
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
