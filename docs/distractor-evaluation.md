# PubMed distractor evaluation

Measured on 8 December 2026 with the existing v1 and v2 questions and expected facts unchanged. The optional snapshot adds 300 PubMed abstracts to the isolated evaluation index: v1 grows from 8 to 308 records, and v2 from 10 to 310. The live path includes the answerability judge. All runs used the pinned MiniLM revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`, CPU, top five passages, and a 0.40 retrieval floor. Live runs used `openai/gpt-oss-120b`, temperature zero and seed 42. The [snapshot selection and hash](../evaluation/distractors/README.md) are versioned with the code.

| Questions | Generator | Distractors | Passage recall@5 | Document recall@5 | MRR@5 | Correct refusals | Wrongly refused | Provider unavailable |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| v1 | Extractive | 0 | 0.9000 | 0.9667 | 0.6656 | 4/5 | 1/15 | 0 |
| v1 | Extractive | 300 | 0.6333 | 0.8333 | 0.5267 | 2/5 | 0/15 | 0 |
| v1 | Groq + judge | 0 | 0.9000 | 0.9667 | 0.6656 | 5/5 | 3/15 | 0 |
| v1 | Groq + judge | 300 | 0.6333 | 0.8333 | 0.5267 | 5/5 | 6/15 | 0 |
| v2 | Extractive | 0 | 0.8750 | 0.9750 | 0.6992 | 4/10 | 1/20 | 0 |
| v2 | Extractive | 300 | 0.6750 | 0.8750 | 0.5950 | 2/10 | 0/20 | 0 |
| v2 | Groq + judge | 0 | 0.8750 | 0.9750 | 0.6992 | 10/10 | 5/20 | 0 |
| v2 | Groq + judge | 300 | 0.6750 | 0.8750 | 0.5950 | 9/9 completed | 6/20 | 1 |

Passage recall@5 is the fraction of expected source sentences present in the top five retrieved passages, averaged over answerable questions. Document recall@5 counts expected documents even when the expected sentence is absent. MRR@5 uses the rank of the first passage containing an expected sentence. Correct refusals count `insufficient_evidence` or `unsupported_claims` on unanswerable questions. Wrongly refused counts those statuses on answerable questions. Provider failures are excluded from the refusal denominators. The offline extractive comparator does not use the Groq answerability judge.

The distractors displaced the expected passage for `v1-01`, `v1-02`, `v1-04` and `v1-09` in both versions. In v1 live, wrongful refusals increased from `v1-04`, `v1-05`, `v1-15` to `v1-01`, `v1-02`, `v1-04`, `v1-05`, `v1-10`, `v1-15`. In v2 live, they changed from `v1-04`, `v1-05`, `v1-10`, `v1-15`, `v2-04` to `v1-01`, `v1-02`, `v1-04`, `v1-05`, `v1-10`, `v2-04`. Both synthetic contradiction questions (`v2-01`, `v2-02`) retained their two expected cited facts in both live runs. The v2 distractor run exhausted Groq retries with a `RateLimitError` on unanswerable case `v2-10`; its live refusal outcome remains unverified. All other live questions completed.

## Commands

The user-provided `GROQ_API_KEY` was set only in the live command's process environment. The value is omitted here. The eight saved JSON and Markdown reports are under `eval-results/distractor-study/` and contain individual questions, retrieved passages, prompts, completions, judge decisions and snapshot hashes.

```bash
HF_HUB_OFFLINE=1 make eval PYTHON=.venv312/bin/python EVAL_FLAGS='--distractors --out eval-results/distractor-study'
HF_HUB_OFFLINE=1 make eval PYTHON=.venv312/bin/python EVAL_FLAGS='--out eval-results/distractor-study'
HF_HUB_OFFLINE=1 make eval-v2 PYTHON=.venv312/bin/python EVAL_FLAGS='--out eval-results/distractor-study'
HF_HUB_OFFLINE=1 make eval-v2 PYTHON=.venv312/bin/python EVAL_FLAGS='--distractors --out eval-results/distractor-study'
HF_HUB_OFFLINE=1 make eval-live-judged PYTHON=.venv312/bin/python EVAL_FLAGS='--out eval-results/distractor-study'
HF_HUB_OFFLINE=1 make eval-live-judged PYTHON=.venv312/bin/python EVAL_FLAGS='--distractors --out eval-results/distractor-study'
HF_HUB_OFFLINE=1 make eval-live-v2-judged PYTHON=.venv312/bin/python EVAL_FLAGS='--out eval-results/distractor-study'
HF_HUB_OFFLINE=1 make eval-live-v2-judged PYTHON=.venv312/bin/python EVAL_FLAGS='--distractors --out eval-results/distractor-study'
.venv312/bin/python -m pytest -q
.venv312/bin/python -m ruff check app agents evaluation tests --select E4,E7,E9,F
.venv312/bin/python -m ruff format --check evaluation/run.py evaluation/distractors/fetch.py tests/test_distractors.py
.venv312/bin/python -m compileall -q app agents evaluation tests
```

The final live command exited 2 after writing its report because of the one provider failure. The reported `git_revision` is the pre-commit parent `1c7c8c5ff7cf21e2ebd72e38f7833fb2283aea35`; these runs were performed on the then-uncommitted changes documented here. The code and snapshot were committed after the measurements. Offline embeddings and the local snapshot are reproducible. Groq outputs, availability and refusal decisions can vary between live calls despite temperature zero. This experiment does not validate clinical accuracy or source currency.
