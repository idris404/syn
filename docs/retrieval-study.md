# Retrieval study with frozen PubMed distractors

The v1 and v2 questions, expected passages and saved corpora are unchanged. The optional [300-abstract PubMed snapshot](../evaluation/distractors/README.md) expands v1 from 8 to 308 documents and v2 from 10 to 310. The offline runs used the pinned MiniLM or BGE encoder on CPU, an isolated in-memory Qdrant index, top five final passages, and a 0.40 evidence floor. The extractive comparator also has its separate, fixed 0.40 sentence-similarity guard. These are engineering fixtures, not a medical validity study.

Hybrid search computes BM25 over indexed passage titles and text, combines its top 30 with dense top 30 using reciprocal rank fusion (`k=60`), and retains the top 30 candidates. Reranking scores those 30 with the pinned MS MARCO MiniLM cross-encoder and retains five. The reranker score is sigmoid-transformed into 0–1 and becomes the evidence score when enabled. BGE small English v1.5 is pinned and uses its recommended query instruction. The Qdrant client is pinned to 1.12.1, so BM25 currently scans all passage payloads per query. This measured method is linear in index size and needs a persistent lexical index before use on a large corpus.

For hybrid search without reranking, reciprocal rank fusion changes the ordering while the evidence gate still uses each passage's dense cosine. For reranked methods, the gate uses the cross-encoder score. The corpus is indexed afresh for each encoder; BGE and MiniLM vectors are never compared in one search.

## Side-by-side results

Passage recall@5 and MRR@5 average over answerable questions. Correct refusals count `insufficient_evidence` or `unsupported_claims` on unanswerable questions. Wrong refusals count those statuses on answerable questions. Retrieval latency is mean milliseconds per question, including query embedding and optional lexical scan and reranking. Live measurements use Groq with the answerability judge **off**. Provider failures are excluded from live refusal denominators.

All 24 offline method/corpus combinations completed. Eighteen of the 20 live combinations completed with `openai/gpt-oss-120b`; the two dense BGE v2 live rows remain unverified. Their exact prompts were queued, but Groq's rolling daily token quota blocked the remaining completions on both available accounts. A partial response cache is not a full evaluation and is not included in the live cells below.

| Set | Distractors | Method | Recall@5 | MRR@5 | Offline correct refusals | Offline wrong refusals | Offline retrieval ms | Live correct refusals | Live wrong refusals | Live retrieval ms | Live unavailable |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| v1 | 0 | Dense MiniLM | 0.900 | 0.666 | 4/5 | 1/15 | 3 | 5/5 | 2/15 | 11.7 | 0 |
| v1 | 300 | Dense MiniLM | 0.633 | 0.527 | 2/5 | 0/15 | 8 | 5/5 | 5/15 | 29.1 | 0 |
| v2 | 0 | Dense MiniLM | 0.875 | 0.699 | 4/10 | 1/20 | 3 | 10/10 | 4/20 | 11.0 | 0 |
| v2 | 300 | Dense MiniLM | 0.675 | 0.595 | 2/10 | 0/20 | 8 | 10/10 | 6/20 | 17.9 | 0 |
| v1 | 0 | Hybrid MiniLM | 1.000 | 0.720 | 4/5 | 1/15 | 5 | 5/5 | 2/15 | 15.7 | 0 |
| v1 | 300 | Hybrid MiniLM | 0.700 | 0.530 | 2/5 | 0/15 | 84 | 5/5 | 4/15 | 117.5 | 0 |
| v2 | 0 | Hybrid MiniLM | 1.000 | 0.725 | 4/10 | 1/20 | 5 | 10/10 | 2/20 | 14.5 | 0 |
| v2 | 300 | Hybrid MiniLM | 0.725 | 0.564 | 2/10 | 0/20 | 87 | 10/10 | 5/20 | 99.3 | 0 |
| v1 | 0 | Dense + rerank | 0.967 | 0.933 | 5/5 | 1/15 | 336 | 5/5 | 4/15 | 406.0 | 0 |
| v1 | 300 | Dense + rerank | 0.900 | 0.800 | 5/5 | 1/15 | 378 | 5/5 | 3/15 | 406.7 | 0 |
| v2 | 0 | Dense + rerank | 0.975 | 0.925 | 9/10 | 1/20 | 337 | 10/10 | 4/20 | 332.2 | 0 |
| v2 | 300 | Dense + rerank | 0.875 | 0.800 | 9/10 | 1/20 | 329 | 10/10 | 4/20 | 347.5 | 0 |
| v1 | 0 | Dense BGE | 0.933 | 0.749 | 0/5 | 0/15 | 5 | 5/5 | 2/15 | 14.3 | 0 |
| v1 | 300 | Dense BGE | 0.767 | 0.689 | 0/5 | 0/15 | 11 | 5/5 | 4/15 | 14.8 | 0 |
| v2 | 0 | Dense BGE | 0.950 | 0.772 | 0/10 | 0/20 | 5 | — | — | — | — |
| v2 | 300 | Dense BGE | 0.775 | 0.717 | 0/10 | 0/20 | 11 | — | — | — | — |
| v1 | 0 | Hybrid + rerank | 0.967 | 0.933 | 5/5 | 1/15 | 330 | 5/5 | 4/15 | 332.5 | 0 |
| v1 | 300 | Hybrid + rerank | 0.967 | 0.900 | 5/5 | 2/15 | 432 | 5/5 | 3/15 | 427.8 | 0 |
| v2 | 0 | Hybrid + rerank | 0.975 | 0.925 | 9/10 | 1/20 | 323 | 10/10 | 4/20 | 321.1 | 0 |
| v2 | 300 | Hybrid + rerank | 0.975 | 0.900 | 9/10 | 2/20 | 410 | 10/10 | 3/20 | 425.6 | 0 |

The optional BGE plus rerank run reached passage recall@5 of 0.900 on v1 and 0.875 on v2 with distractors, below hybrid plus rerank on this corpus. Its four offline JSON reports are saved with the matrix. BGE alone produced no correct refusals at the MiniLM-derived 0.40 cosine floor. Its score scale needs independent calibration before it can be used as an answer gate.

## Decision

The API now defaults to MiniLM dense top-30 retrieval followed by cross-encoder reranking to five passages. On the distractor sets it recovered passage recall@5 to 0.900 on v1 and 0.875 on v2, and the 120b judge-off live runs reduced wrongful refusals from 5/15 to 3/15 and from 6/20 to 4/20. Hybrid plus rerank recovered more passages (0.967 and 0.975) and reduced v2 live wrongful refusals to 3/20, but its BM25 scan grows linearly with the index. It remains optional until a persistent lexical index replaces that scan. The default 0.40 evidence floor is applied to the reranker score in the new default path. The floor sweep below explains the trade-off; no threshold is claimed to be a calibrated probability or clinical confidence score.

Both synthetic v2 contradiction questions retained both expected passages in the top five under dense reranking and hybrid reranking, with and without distractors. The 120b judge-off completions cited both expected facts in the distractor runs.

For the 300-distractor live runs, retrieval p95 was 523 ms on v1 and 373 ms on v2 with dense reranking, and 459 ms on v1 and 522 ms on v2 with hybrid reranking. These timings exclude the Groq call and the deliberate request pause.

## Reranker evidence floor

The floor replay reads the saved final passages and reranker scores. It reruns the offline answer gate and extractive comparator without changing retrieval, source labels or the fixed sentence-similarity guard. Each cell is **correct refusals / wrongly refused answerable questions**. This sweep applies to hybrid plus rerank, the highest-recall method with distractors.

| Reranker floor | v1, 0 distractors | v1, 300 distractors | v2, 0 distractors | v2, 300 distractors |
|---:|---:|---:|---:|---:|
| 0.20 | 5/5 · 1/15 | 5/5 · 2/15 | 8/10 · 1/20 | 7/10 · 2/20 |
| 0.40 | 5/5 · 1/15 | 5/5 · 2/15 | 9/10 · 1/20 | 9/10 · 2/20 |
| 0.60 | 5/5 · 3/15 | 5/5 · 2/15 | 10/10 · 3/20 | 10/10 · 2/20 |
| 0.80 | 5/5 · 3/15 | 5/5 · 3/15 | 10/10 · 3/20 | 10/10 · 3/20 |
| 0.90 | 5/5 · 3/15 | 5/5 · 3/15 | 10/10 · 3/20 | 10/10 · 3/20 |

The 0.60 floor refuses the unanswerable `v2-09` case that passes at 0.40 with distractors, without an additional wrongful refusal on that set. On the smaller v1/v2 corpora, it raises wrongful refusals. In the completed 120b judge-off runs at 0.40, both reranked methods refused all ten v2 unanswerable cases with and without distractors. We retain 0.40 to avoid the extra offline wrongful refusals at 0.60. The five unanswerable v1 cases and ten v2 cases are too few to establish a general threshold; live behavior at 0.60 was not measured.

For the default **dense plus rerank** path, the same saved-passage replay measured:

| Reranker floor | v1, 0 distractors | v1, 300 distractors | v2, 0 distractors | v2, 300 distractors |
|---:|---:|---:|---:|---:|
| 0.20 | 5/5 · 1/15 | 5/5 · 1/15 | 8/10 · 1/20 | 8/10 · 1/20 |
| 0.40 | 5/5 · 1/15 | 5/5 · 1/15 | 9/10 · 1/20 | 9/10 · 1/20 |
| 0.60 | 5/5 · 3/15 | 5/5 · 3/15 | 10/10 · 3/20 | 10/10 · 3/20 |
| 0.80 | 5/5 · 3/15 | 5/5 · 4/15 | 10/10 · 3/20 | 10/10 · 4/20 |
| 0.90 | 5/5 · 3/15 | 5/5 · 4/15 | 10/10 · 3/20 | 10/10 · 4/20 |

For live completions, a deterministic post-check reapplied higher floors to the **saved 120b outputs**. These are not new Groq generations at each floor: the model might choose different claims if the lower-scoring passages were removed from its prompt. The 0.40 row exactly reproduces each saved live report.

| Method | Floor | v1, 0 distractors | v1, 300 distractors | v2, 0 distractors | v2, 300 distractors |
|---|---:|---:|---:|---:|---:|
| Dense + rerank | 0.40 | 5/5 · 4/15 | 5/5 · 3/15 | 10/10 · 4/20 | 10/10 · 4/20 |
| Dense + rerank | 0.60 | 5/5 · 5/15 | 5/5 · 3/15 | 10/10 · 5/20 | 10/10 · 4/20 |
| Dense + rerank | 0.80 | 5/5 · 6/15 | 5/5 · 5/15 | 10/10 · 6/20 | 10/10 · 6/20 |
| Dense + rerank | 0.90 | 5/5 · 6/15 | 5/5 · 6/15 | 10/10 · 6/20 | 10/10 · 7/20 |
| Hybrid + rerank | 0.40 | 5/5 · 4/15 | 5/5 · 3/15 | 10/10 · 4/20 | 10/10 · 3/20 |
| Hybrid + rerank | 0.60 | 5/5 · 5/15 | 5/5 · 3/15 | 10/10 · 5/20 | 10/10 · 3/20 |
| Hybrid + rerank | 0.80 | 5/5 · 6/15 | 5/5 · 5/15 | 10/10 · 6/20 | 10/10 · 5/20 |
| Hybrid + rerank | 0.90 | 5/5 · 6/15 | 5/5 · 5/15 | 10/10 · 6/20 | 10/10 · 5/20 |

## Reproduction

The saved reports are in `eval-results/retrieval-study/`. Each records corpus and distractor hashes, model revisions, prompts, final passage scores and per-question latency. The offline matrix used `make eval` or `make eval-v2`, `PYTHON=.venv312/bin/python`, `HF_HUB_OFFLINE=1`, and `EVAL_FLAGS='--out eval-results/retrieval-study'` plus each combination of `--distractors`, `--retrieval hybrid`, `--rerank`, and `--encoder bge` shown above. These are representative exact invocations for the baseline, the combined method, and the missing judge-off distractor run; the other rows use the same targets with the method flags shown in the table:

```bash
HF_HUB_OFFLINE=1 make eval PYTHON=.venv312/bin/python \
  EVAL_FLAGS='--out eval-results/retrieval-study --distractors'
HF_HUB_OFFLINE=1 make eval-v2 PYTHON=.venv312/bin/python \
  EVAL_FLAGS='--out eval-results/retrieval-study --retrieval hybrid --rerank --distractors'
# GROQ_API_KEY is set in the process environment, never in the repository.
HF_HUB_OFFLINE=1 make eval-live PYTHON=.venv312/bin/python \
  EVAL_FLAGS='--out eval-results/retrieval-study --completion-cache eval-results/retrieval-study/completions.json --request-pause 8 --distractors'
HF_HUB_OFFLINE=1 make eval-live-v2 PYTHON=.venv312/bin/python \
  EVAL_FLAGS='--out eval-results/retrieval-study --completion-cache eval-results/retrieval-study/completions.json --request-pause 8 --retrieval hybrid --rerank --distractors'
```

The BGE v2 live attempts used the same `make eval-live-v2` target with `--encoder bge`, with and without `--distractors`. Groq returned rate-limit responses before either full report completed. The completion cache is local and ignored by Git; it contains model responses, not API keys. Reproduction requires a Groq account with sufficient quota. The model endpoint's hosted version and outputs can change independently of this repository.

The floor sweep used:

```bash
HF_HUB_OFFLINE=1 .venv312/bin/python -m evaluation.floor_sweep \
  eval-results/retrieval-study/extractive-hybrid-rerank.json \
  eval-results/retrieval-study/extractive-distractors-hybrid-rerank.json \
  eval-results/retrieval-study/v2-extractive-hybrid-rerank.json \
  eval-results/retrieval-study/v2-extractive-distractors-hybrid-rerank.json \
  --floors 0.20,0.40,0.60,0.80,0.90
.venv312/bin/python -m evaluation.live_floor_replay \
  eval-results/retrieval-study/groq-rerank.json \
  eval-results/retrieval-study/groq-distractors-rerank.json \
  eval-results/retrieval-study/v2-groq-rerank.json \
  eval-results/retrieval-study/v2-groq-distractors-rerank.json \
  eval-results/retrieval-study/groq-hybrid-rerank.json \
  eval-results/retrieval-study/groq-distractors-hybrid-rerank.json \
  eval-results/retrieval-study/v2-groq-hybrid-rerank.json \
  eval-results/retrieval-study/v2-groq-distractors-hybrid-rerank.json
```

The local latency figures use an in-memory Qdrant client and warm model downloads. They do not predict production network latency. Live Groq outputs can vary despite temperature zero. The answerability judge is disabled in this study, as requested, so these live refusals do not represent the production API's judged behavior.
