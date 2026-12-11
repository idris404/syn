# SYN — experimental pharmaceutical evidence monitor

[![Checks](https://github.com/idris404/syn/actions/workflows/ci.yml/badge.svg)](https://github.com/idris404/syn/actions/workflows/ci.yml)

SYN is a personal Applied AI project for exploring clinical trials, publications and European medicine records in one local workspace. It ingests selected public sources, indexes text in Qdrant, and exposes search and a small agent workflow through FastAPI and a Next.js interface. It is a prototype, not a validated medical or commercial intelligence product.

## What works today

- On-demand ingestion from ClinicalTrials.gov, PubMed, bioRxiv and an EMA spreadsheet. Clinical trials are stored in PostgreSQL and Qdrant; publications and EMA records currently go to Qdrant only. There is no FDA integration.
- Semantic search uses `sentence-transformers/all-MiniLM-L6-v2` (384 dimensions). RAG retrieval returns indexed source metadata; answer generation needs `GROQ_API_KEY`. Without indexed context it declines to answer, and without a Groq key it reports that generation is unavailable.
- PDF text is chunked and indexed in Qdrant. A separate experimental figure workflow renders candidate pages and uses Groq or OpenAI vision when configured; extracted values are model interpretations, not verified measurements.
- The LangGraph planner → researcher → analyzer → writer → publisher workflow can be triggered manually. Without Groq it uses fixed targets and produces a limited fallback report. Notion and Discord output require their own credentials. Scheduler runs are **disabled by default**.
- The dashboard supports search, ingestion, reports and a WebSocket alert connection in the local setup. WebSocket connections are process-local and are not durable notifications.

There is no authentication, tenant identity, data isolation, rate limiting or confidential-document access policy. **Run SYN locally with public or synthetic data only. Do not expose this stack to the internet or upload private documents.** The included Compose deployment and Railway files are experiments, not evidence of a secured deployment.

## Architecture

```text
ClinicalTrials.gov ──→ PostgreSQL + Qdrant (syn_trials)
PubMed / bioRxiv ────→ Qdrant (syn_papers)
EMA spreadsheet ────→ Qdrant (syn_ema)
PDF text / figures ─→ Qdrant (syn_papers / syn_figures)
                       PostgreSQL (figure_records)
Qdrant ─→ retrieval / optional Groq answer ─→ FastAPI ─→ Next.js
                     LangGraph agents ─→ Redis run state
                                      └→ optional Notion / Discord
```

Source-specific IDs are used for trial and publication vector upserts. The repository contains no reproducible evidence for a populated dataset size. The active embedding model is MiniLM.

## Local setup

Prerequisites: Python 3.12, Node.js 20+, npm, and a running Docker daemon with Compose. The first backend installation downloads PyTorch and the first search downloads the embedding model. External ingestion needs internet access. PubMed requests read `NCBI_EMAIL` and `NCBI_TOOL` from the environment or `.env`. Set a real contact email. `NCBI_TOOL` defaults to `syn-agent`; `NCBI_API_KEY` is optional.

```bash
git clone https://github.com/idris404/syn.git && cd syn
cp .env.example .env
# Set NCBI_EMAIL to your contact address and NCBI_TOOL to the requesting application name in .env
docker compose up -d
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m uvicorn app.main:app --reload
```

In another terminal:

```bash
cd frontend
npm ci
npm run dev
```

Open [the UI](http://localhost:3000) or [the API documentation](http://localhost:8000/docs). The API creates PostgreSQL tables and Qdrant collections at startup. `GET /health` checks the API process only. If PostgreSQL or Qdrant is unavailable, startup fails. Redis is needed for agent runs and KPIs.

For a local, all-Docker run, copy `.env.prod.example` to `.env.prod`, replace the PostgreSQL and Redis passwords, and set `NCBI_EMAIL` to your own contact address before using PubMed. Then run:

```bash
docker compose --env-file .env.prod -f docker-compose.prod.yml up -d --build
docker compose --env-file .env.prod -f docker-compose.prod.yml ps
curl http://127.0.0.1:3000/api/kpis
```

This Compose file binds the UI and API to localhost. The API currently runs one worker because startup creates database tables; multi-worker startup needs a separate migration step. The backend image is large (about 10.4 GB in the local ARM build) because of its ML dependencies.

## Five-minute local demo

With the services and both apps running, ingest a small public sample, then search it:

```bash
curl -fsS -X POST 'http://localhost:8000/ingest/trials?query=pembrolizumab&max_results=5'
curl -fsS 'http://localhost:8000/trials/search?q=pembrolizumab'
curl -fsS 'http://localhost:8000/kpis'
```

The ingestion response reports fetched, inserted, updated and error counts. Check `errors` before interpreting search results. Results depend on live ClinicalTrials.gov availability and the model download. The RAG endpoint (`POST /rag/query`) retrieves from Qdrant; set `GROQ_API_KEY` only if you want generated answers. Treat every generated answer and figure extraction as unverified until checked against its original source.

## Passage indexing and answers

Ingest a small sample after starting the API. PubMed uses the contact email in your local configuration.

```bash
curl -fsS -X POST 'http://localhost:8000/ingest/pubmed?query=walking%20speed&max_results=5'
curl -fsS -X POST 'http://localhost:8000/ingest/biorxiv?query=walking&days=30&max_results=5'
curl -fsS -X POST 'http://localhost:8000/ingest/ema?max_results=1'
curl -fsS -X POST 'http://localhost:8000/ingest/pdf' -F 'file=@paper.pdf'
curl -fsS -X POST 'http://localhost:8000/rag/query' -H 'Content-Type: application/json' \
  -d '{"question":"How was walking speed measured?","sources":["papers"],"limit":5}'
```

SYN indexes up to 192 MiniLM tokens per passage with 32-token overlap inside each section. Citations identify a passage by its source, locator and content. PDFs preserve the zero-based page. Document-level search continues to use one parent record per publication, trial or PDF section. Re-ingesting the same source record replaces its passages. Existing Qdrant records remain searchable with `legacy: true` on evidence synthesized from their stored text. Recover omitted abstract or PDF text by re-ingesting the original source. Uploading a PDF creates a new upload ID each time.

The existing response fields remain available. `sources_used` lists retrieved candidates. Each entry now exposes its passage text, ID and `cited` flag. `claims` maps each returned sentence to its cited IDs. `status` distinguishes answered, insufficient evidence, unsupported claims, invalid output and unavailable generation. `rejected_claims` counts dropped proposals. `unavailable_sources` lists partial search failures. A total vector-store outage returns HTTP 503.

Generation uses passages scoring at least 0.40 cosine similarity. Each returned claim must match an entire citable sentence in every cited passage, including its numbers and qualifiers. A window that cuts a sentence makes that fragment ineligible. Confidence reports the best supporting similarity and distinct source records repeating each sentence. The overall level describes the least-supported returned claim. Two publications can describe the same underlying study.

The report analyzer applies the same checks to each target. The writer formats approved findings and their references. Experimental vision interpretations remain available through the figure API. Structured server events correlate request or run IDs with retrieved IDs and scores, prompt character count, model and elapsed milliseconds for retrieval, generation and all five graph nodes. Routine telemetry omits prompt text.

## Reproduce the evaluation

```bash
.venv/bin/python -m pip install -r requirements.txt -c evaluation/constraints.txt
make eval PYTHON=.venv/bin/python
# With GROQ_API_KEY configured in the environment or .env
make eval-live PYTHON=.venv/bin/python
make eval-v2 PYTHON=.venv/bin/python
make eval-live-v2 PYTHON=.venv/bin/python
make eval-live-judged PYTHON=.venv/bin/python
make eval-live-v2-judged PYTHON=.venv/bin/python
# Repeat any target against the frozen 300-abstract PubMed distractor set.
make eval PYTHON=.venv/bin/python EVAL_FLAGS=--distractors
make eval-live-v2-judged PYTHON=.venv/bin/python EVAL_FLAGS=--distractors
```

Both commands build an isolated, in-memory Qdrant index with the pinned MiniLM revision on CPU. The first run downloads that revision. Set `HF_HUB_OFFLINE=1` for subsequent offline runs. Version 1 contains eight attributed published abstracts, fifteen answerable questions and five unanswerable questions. Version 2 preserves these cases and adds ten questions, including five more unanswerable and two using synthetic contradictory records. The offline comparator selects a sentence by MiniLM similarity. The live command uses `GROQ_MODEL` (default `openai/gpt-oss-120b`), temperature zero and seed 42. `make eval-live-v2` runs version 2. Add `-judged` to either live target to measure the answerability judge. The judge uses the same model at temperature zero, records its prompt, response, tokens and latency, and can add a cited opposing sentence. A hosted model alias can change upstream.

Retrieval experiments use `EVAL_FLAGS`: `--retrieval hybrid` fuses dense and BM25 passage ranks with reciprocal rank fusion, `--rerank` scores the top 30 candidates with the pinned [MS MARCO MiniLM cross-encoder](https://huggingface.co/cross-encoder/ms-marco-MiniLM-L6-v2), and `--encoder bge` rebuilds the isolated index with pinned [BGE small English v1.5](https://huggingface.co/BAAI/bge-small-en-v1.5). `--floor 0.60` applies an evidence threshold to the final score, which is the cross-encoder sigmoid score when reranking is enabled and dense cosine otherwise. `--request-pause 8` spaces live requests without affecting measured per-question retrieval latency. `--completion-cache eval-results/completions.json` reuses a saved completion only when the exact messages, model, temperature, seed and output settings match. Each report marks cache hits and records the selected methods, model revisions, final passage scores, mean and p95 retrieval latency, and prompts. `python -m evaluation.floor_sweep` replays saved offline reranker reports at alternative floors without fetching or reranking again. `python -m evaluation.live_floor_replay` reapplies higher floors to saved live completions without another model call; it does not predict how the model would answer a changed prompt.

The API reads the corresponding environment settings from `.env.example`: `RETRIEVAL_STRATEGY`, `RETRIEVAL_CANDIDATES`, `RERANK_ENABLED`, `RERANKER_MODEL`, `EMBEDDING_MODEL`, and `EVIDENCE_FLOOR`. The default now retrieves the top 30 with MiniLM and reranks them to five; set `RERANK_ENABLED=false` to use the former dense top-five path. The first reranked request downloads the pinned cross-encoder unless it is already cached. If the reranker is unavailable, the request falls back to dense candidates and logs that downgrade. Selecting BGE requires reingesting records because MiniLM and BGE vectors share 384 dimensions but have different meanings. Newly indexed points retain the model ID, and BGE queries select only BGE points. The BM25 option scans indexed passages because this collection and pinned client setup does not provide a persistent BM25 ranking index. Its query cost grows with corpus size; use it only after checking latency on the intended index.

Version 1 reports are written to `eval-results/{extractive,groq}.{json,md}` and version 2 to `eval-results/v2-extractive.{json,md}`. Distractor reports receive a `-distractors` suffix. JSON includes corpus, question and optional distractor snapshot hashes, model revision, dependency versions, ranked passages, full prompts, raw completions and per-question results. Markdown summarizes retrieval, citation validity, unsupported claims, refusal decisions and exact gold-fact recall. The distractors are [300 locally cached PubMed abstracts](evaluation/distractors/README.md) pinned by PMID. Evaluation never fetches them at runtime. Missing provider access produces a report with unavailable cases and exit code 2. See the [fixture and metric definitions](evaluation/v1/README.md), [pre-change audit](docs/reliability-audit.md) and [measured results and verification commands](docs/verification.md).

## Automated checks

The default backend suite uses local fixtures, including an in-memory vector store. The optional service test requires a disposable running API with Groq, Notion and Discord disabled, and uses live ClinicalTrials.gov ingestion. Set `SYN_SMOKE_URL` to that API URL to include it.

```bash
.venv/bin/python -m pip install pytest ruff
.venv/bin/python -m ruff check app agents evaluation tests --select E4,E7,E9,F
.venv/bin/python -m ruff format --check tests
.venv/bin/python -m compileall -q app agents evaluation tests
.venv/bin/python -m pytest -q
cd frontend
npm ci
npm audit --audit-level=high
npm run lint
npm run typecheck
npm test
npm run build
```

GitHub Actions runs backend lint, formatting, compilation and tests, plus frontend audit, lint, typecheck, tests and build, on `main` and pull requests. These checks do not require secrets.

## Limitations

- Trial PostgreSQL and Qdrant writes are separate, so a Qdrant failure can leave an indexed trial missing until retry. Publication and EMA ingestion is vector-only; the PostgreSQL `paper_records` table and its KPI are not populated by those routes.
- A verbatim citation establishes textual support. A true quotation can still answer the wrong question, omit a conflicting result, or come from an outdated or retracted source. The 0.40 evidence floor now gates the reranker score by default; the [measured floor sweep](docs/retrieval-study.md) is too small to establish a general threshold. A paraphrase or translation fails the exact-sentence guard.
- The evaluation uses a small English gold corpus with author-selected reference sentences. The optional PubMed distractors increase retrieval competition, but leave the questions and gold facts unchanged. Neither setting measures clinician agreement, multilingual use or population-wide performance.
- The default cross-encoder is an MS MARCO retrieval model, not a biomedical validity check. Its sigmoid score is an evidence gate, not a calibrated probability. Hybrid BM25 currently scans all passages per query and has not been tested at production index scale.
- bioRxiv search applies a simple keyword filter to fetched recent records. Figure detection is heuristic and vision output may be wrong. WebSocket alerts work only inside one backend process.
- EMA reads the [official medicines spreadsheet](https://www.ema.europa.eu/en/medicines/download-medicine-data); its endpoint caps each run at 100 records by default and accepts `max_results=1` for a small demonstration.
- Agent publishing and external integrations are implemented but have not been verified against live accounts in this repository. The local tests cover selected logic and API responses, not a full end-to-end stack.
- The API has no authentication, authorization, tenant separation, upload quota, or request rate limit. Public deployment and confidential data are out of scope until these are addressed and tested.

The [live answerability report](docs/live-answerability-evaluation.md) records the v1/v2 Groq runs, judge overhead, per-question failures and final conflict replay.

The [PubMed distractor report](docs/distractor-evaluation.md) compares offline and live v1/v2 runs with and without 300 cached abstracts.

The [retrieval study](docs/retrieval-study.md) compares dense search, BM25 fusion, cross-encoder reranking and BGE on those same fixtures, including judge-off live runs and a reranker-floor sweep.

## License

SYN is licensed under the MIT License. See [LICENSE](LICENSE).
