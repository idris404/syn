# Live answerability evaluation

## Model access

On this account, `GET https://api.groq.com/openai/v1/models` returned HTTP 200 and these IDs on December 7, 2026:

- `allam-2-7b`
- `canopylabs/orpheus-arabic-saudi`
- `canopylabs/orpheus-v1-english`
- `meta-llama/llama-prompt-guard-2-22m`
- `meta-llama/llama-prompt-guard-2-86m`
- `openai/gpt-oss-120b`
- `openai/gpt-oss-20b`
- `openai/gpt-oss-safeguard-20b`
- `qwen/qwen3.8-27b`
- `whisper-large-v3`
- `whisper-large-v3-turbo`

The account listed no general-purpose Llama model. `GROQ_MODEL` now defaults to `openai/gpt-oss-120b`, which Groq recommends as a Llama 3.3 70B replacement. The list is account specific and can change. No API key is stored in this repository or any evaluation report. [Groq model deprecations](https://console.groq.com/docs/deprecations)

## Measures

All live runs used the saved eight-abstract v1 or ten-record v2 corpus, MiniLM revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`, cosine floor 0.40, top five passages, temperature zero, seed 42, and `openai/gpt-oss-120b`. The v2 corpus includes two synthetic conflicting results. The judge used the same Groq model, with the cited passage and two nearby candidates. It emitted strict JSON and logged every decision. The final conflict fix was replayed against saved live completions and judge responses. Replay made no provider calls.

| Metric | v1 offline | v1 live before judge | v1 live judged | v2 offline | v2 live before judge | v2 live judged and replayed |
|---|---:|---:|---:|---:|---:|---:|
| Document recall@5 | 0.9667 | 0.9667 | 0.9667 | 0.9750 | 0.9750 | 0.9750 |
| Passage recall@5 | 0.9000 | 0.9000 | 0.9000 | 0.8750 | 0.8750 | 0.8750 |
| MRR@5 | 0.6656 | 0.6656 | 0.6656 | 0.6992 | 0.6992 | 0.6992 |
| Correct refusals, unanswerable | 4/5 | 5/5 | 5/5 | 4/10 | 10/10 | 10/10 |
| Answerable questions wrongly refused | 1/15 | 2/15 | 4/15 | 1/20 | 2/18 completed | 6/20 |
| Gold facts with expected source | 5/16 | 12/16 | 11/16 | 7/23 | 17/21 completed | 16/23 |
| Returned citations resolving | 15/15 | 15/15 | 12/12 | 25/25 | 18/18 | 17/17 |
| Provider unavailable cases | 0 | 0 | 0 | 0 | 2 | 0 |

The v2 baseline had timeouts on v1-13 and v1-14 despite bounded retries. Those two cases are excluded from its answerable denominator. Runs are separate calls to a hosted model. Temperature zero does not guarantee identical completions across runs. The judge reduced answerability on both sets in these measurements. The original v2 judge rejected both contradictory answers because each side alone was incomplete. The saved responses contained two exact, cited opposing claims. The corrected post-check retains both for questions asking whether sources agree or to present opposing results. Replay of those saved responses gave two claims and two distinct source IDs for each conflict case. A fresh end-to-end live run after that final post-check remains unverified.

### Per-question failures

- V1 live before judge wrongly refused v1-02 and v1-04. It answered v1-05 without the expected fact and gave only one of two expected facts in v1-15.
- V1 live judged wrongly refused v1-02, v1-04, v1-05 and v1-15. All five unanswerable questions were refused.
- V2 live before judge wrongly refused v1-04 and v2-04. It missed expected facts in v1-05 and v1-15. Groq timed out on v1-13 and v1-14. Both synthetic conflicts had both expected facts before judging.
- V2 live judged and replayed wrongly refused v1-02, v1-04, v1-05, v1-10, v1-15 and v2-04. Both synthetic conflicts have both cited sides after replay. All ten unanswerable questions were refused.

## Judge overhead

| Run | Judge calls | Measured total tokens | Sum of model call latency | Mean model call latency |
|---|---:|---:|---:|---:|
| v1 | 12 | 9,917 | 65.170 s | 5.431 s |
| v2 | 17 | 14,632 | 86.015 s | 5.060 s |

These are additional calls and total tokens returned by Groq usage. The evaluation did not retain the input/output token split, so it cannot state an exact billed dollar cost. At the published GPT OSS 120B rates of $0.15 per million input tokens and $0.60 per million output tokens, the measured totals bound the uncached usage cost between $0.00149 and $0.00595 for v1, and $0.00219 and $0.00878 for v2. These bounds exclude any provider-specific billing adjustments. The latency sum is additional model-call time across questions, separate from local embedding and retrieval. [Groq model pricing](https://console.groq.com/docs/model/openai/gpt-oss-120b)

## Commands

The API key was set only in the process environment for each live command. The first v2 baseline was affected by concurrent rate limits. Its sequential retry left two timeouts. The first judged v1 attempt was interrupted after rate-limit errors, then rerun sequentially. The completed reports are `eval-results/groq.json`, `v2-groq.json`, `groq-judged.json` and `v2-groq-judged.json`. Corrected conflict results are in `groq-judged-replayed.json` and `v2-groq-judged-replayed.json`.

```bash
# GROQ_API_KEY is set in the process environment.
HF_HUB_OFFLINE=1 make eval-live PYTHON=.venv312/bin/python
HF_HUB_OFFLINE=1 make eval-live-v2 PYTHON=.venv312/bin/python
HF_HUB_OFFLINE=1 make eval-live-judged PYTHON=.venv312/bin/python
HF_HUB_OFFLINE=1 make eval-live-v2-judged PYTHON=.venv312/bin/python
DATABASE_URL=postgresql+asyncpg://syn:syn@localhost/syn NCBI_EMAIL=offline@example.invalid \
  .venv312/bin/python -m evaluation.replay eval-results/v2-groq-judged.json \
  eval-results/v2-groq-judged-replayed.json
.venv312/bin/ruff check app agents evaluation tests --select E4,E7,E9,F
.venv312/bin/ruff format --check tests
.venv312/bin/python -m pytest -q
```

The answerability judge is an LLM decision, not a medical validity check. It can reject a valid fact or miss a disagreement. The conflict test covers the two synthetic cases, while real contradictory clinical findings and a fresh live run of the final conflict post-check remain unverified.
