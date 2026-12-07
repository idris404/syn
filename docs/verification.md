# Verification on December 7, 2026

The original suite passed 21/21 on `954ecbc`. The final suite passed 38/38 with the optional service test enabled, with six dependency deprecation warnings. The local API used the real pinned MiniLM encoder, PostgreSQL 16, Qdrant 1.12.6 and Redis 7. Python was 3.12.16 on macOS. Frontend lint, TypeScript checking and production build passed using the installed dependency tree. The frontend dependency audit exited 1 with 10 advisories (6 moderate, 2 high, 2 critical). Frontend dependency upgrades were outside the must-have evidence work.

## Literature evaluation

Twenty questions use eight frozen CC BY abstracts. Fifteen questions are answerable, including one asking about two papers. The remaining five ask for absent information. Retrieval uses the production indexer and retrieval code with Qdrant's in-memory implementation. The integration test additionally exercises a Qdrant server.

| Measure | Observed result |
|---|---:|
| Document recall@5, macro over answerable questions | 0.9667 |
| Passage recall@5, macro over answerable questions | 0.9000 |
| First relevant passage MRR@5 | 0.6656 |
| Offline comparator citations resolving in context | 19/19 |
| Offline comparator claims failing the textual support check | 0/19 |
| Correct answer-versus-refusal decisions | 16/20 |
| Correct refusals among unanswerable questions | 1/5 |
| Expected facts returned with the expected source | 5/16 |

The extractive comparator returned four answers to unanswerable questions. For example, it quoted a hearing-aid review protocol when asked for the numerical effect the review ultimately observed. Its citations resolve because it selects actual sentences. The gold-fact and refusal results expose the relevance errors. The Groq evaluation wrote its report and exited 2 with all twenty generation cases unavailable because no key was configured. Production Llama answer quality remains unmeasured.

## Commands executed

The following commands ran from the repository root unless indicated. The service test used a disposable instance with the scheduler, Groq and external publishers disabled. Docker assigned host ports 55475 (PostgreSQL), 55746 (Qdrant) and 55474 (Redis) on this run. Subsequent ephemeral ports can be read with `docker port`.

```bash
PYTHONDONTWRITEBYTECODE=1 .venv312/bin/python -m pytest -q -p no:cacheprovider
docker run --rm -d --name syn-audit-postgres -e POSTGRES_PASSWORD=syn -e POSTGRES_DB=syn -e POSTGRES_USER=syn -p 127.0.0.1::5432 postgres:16-alpine
docker run --rm -d --name syn-audit-redis -p 127.0.0.1::6379 redis:7-alpine
docker run --rm -d --name syn-audit-qdrant -p 127.0.0.1::6333 qdrant/qdrant:v1.12.6
env DATABASE_URL=postgresql+asyncpg://syn:syn@127.0.0.1:55475/syn \
  QDRANT_URL=http://127.0.0.1:55746 REDIS_URL=redis://127.0.0.1:55474 \
  INTERNAL_API_URL=http://127.0.0.1:18745 NCBI_EMAIL=offline@example.invalid \
  ENABLE_SCHEDULER=false GROQ_API_KEY= NOTION_TOKEN= DISCORD_WEBHOOK_URL= \
  HF_HUB_OFFLINE=1 EMBEDDING_DEVICE=cpu \
  .venv312/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 18745
```

With the API running in a separate terminal:

```bash
SYN_SMOKE_URL=http://127.0.0.1:18745 .venv312/bin/python -m pytest -q
.venv312/bin/ruff check app agents evaluation tests --select E4,E7,E9,F
.venv312/bin/ruff format --check tests
.venv312/bin/python -m compileall -q app agents evaluation tests
.venv312/bin/python -m pip check
curl -fsS --max-time 160 -X POST 'http://127.0.0.1:18745/ingest/ema?max_results=1'
curl -fsS --max-time 160 -X POST 'http://127.0.0.1:18745/ingest/biorxiv?query=study&days=30&max_results=1'
HF_HUB_OFFLINE=1 make eval PYTHON=.venv312/bin/python
HF_HUB_OFFLINE=1 make eval-live PYTHON=.venv312/bin/python
cd frontend
npm run lint && npm run typecheck && npm run build
npm audit --audit-level=high
```

The service test inserted and refreshed the ACCORD trial (`NCT00000620`), retrieved a results passage from page three of a synthetic PDF, verified the legacy response fields, and completed the manual five-node report with Redis persistence. EMA and bioRxiv each reported one fetched record and zero errors. An identifier-only embedding query in the graph gave the correct trial's best passage a score of approximately 0.039, below the 0.32 cutoff. Direct identifier retrieval belongs in the next retrieval comparison. An initial smoke assertion expected a missing-key message on that query. The test now independently checks eligibility to distinguish weak evidence from unavailable generation.

The PubMed network ingestion route was left unexercised because the project had no configured NCBI contact. Its XML parser ran in tests and the evaluation used actual PubMed-indexed abstracts acquired from Europe PMC. Groq, vision generation, Notion and Discord were not invoked live. The API ran natively against containerized services. The backend image build and a deployed instance were not verified.
