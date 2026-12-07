# Refusal calibration and live provider result

The original v1 evaluation used a 0.32 MiniLM cosine threshold. The offline comparator answered four of the five questions whose requested information was absent. Its citation check correctly verified quoted sentences, yet those sentences answered nearby questions. The retrieved top scores for cases 16 through 19 were 0.471, 0.396, 0.496 and 0.371. Case 20 scored 0.176 and was refused. The model prompt requests an empty claims list for absent facts, but the offline comparator has no such semantic decision. Retrieval score measures topical similarity, not whether the requested endpoint exists.

The 0.40 rule was selected as a small operating increase, below several answerable v1 queries near 0.47. It was not optimized to maximize v1 accuracy. It gates on complete citable passages whose individual cosine score reaches 0.40. It is an abstention heuristic, not a calibrated probability. Results show the trade-off and the v2 stress set exposes its limits.

| Evaluation and rule | Correct refusals among unanswerable | Answerable questions wrongly refused | Refusal correctness across all cases |
|---|---:|---:|---:|
| v1, 0.32, offline | 1/5 | 0/15 | 16/20 |
| v1, 0.40, offline | 4/5 | 1/15 | 18/20 |
| v2, 0.40, offline | 4/10 | 1/20 | 23/30 |

Case v1-18 still received an unrelated, correctly cited sentence at 0.40. Five new v2 absent fact questions also received answers. The two v2 contradictory cases yielded one cited side each from the single sentence comparator. A source score or a count of passages cannot establish answer relevance or preserve a conflict by itself. The next quality change requires an explicit relevance or entailment assessment with independently adjudicated examples.

The one requested v1 live run used the provided Groq key and the configured production model `llama-3.3-70b-versatile`. Groq authenticated the key, then returned `NotFoundError` on all nineteen attempted completions. The account model list contained GPT OSS and other models, but did not contain Llama 3.3 70B. The twentieth case was refused by the retrieval gate without a provider call. The JSON report records 19 unavailable generation cases and leaves generation quality rates undefined. No alternate model was substituted, so the intended model remains unverified.

The npm audit initially reported ten advisories, including two critical and two high. `npm audit fix` updated the lockfile. A subsequent audit reported zero advisories. Lint, TypeScript checking and production build passed. No dependency advisories remained in that audit result.
