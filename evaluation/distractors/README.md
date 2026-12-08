# Frozen PubMed distractor abstracts

`pubmed_abstracts.json` contains 300 real PubMed-indexed abstracts selected on 8 December 2026 through the Europe PMC REST search API. The records are pinned by PMID and cached in this repository. Evaluation reads the local file; it makes no corpus network requests.

The selection uses 60 eligible records for each of five nearby topics: insomnia, sarcopenia, frailty, "walking speed", and "hearing aid". Each query also requires `SRC:MED`, `OPEN_ACCESS:y`, and publication year 2019–2021. The collector keeps records with a PMID, at least 100 characters of abstract, and Europe PMC license `cc by`. It excludes duplicate PMIDs and PMIDs in either gold corpus. Each record keeps its PMID, PubMed URL, title, abstract sections, authors, DOI, archive URL, year, license, and query topic. Eligibility comes from Europe PMC metadata at collection time; this snapshot has not been independently checked against each publisher page.

The snapshot SHA-256 is `2de46808c977de900a93a575b337fbeb2078022304129eb7488f62a9b4005182`. `fetch.py` records the selection procedure and can refresh the file deliberately. Refreshing changes the benchmark and should be treated as a new snapshot. The v1/v2 corpus, question, and expected-fact files remain unchanged.

Use `EVAL_FLAGS='--distractors'` with any evaluation Make target. To keep several runs together, add `--out eval-results/distractor-study` to `EVAL_FLAGS`. Each JSON report records the distractor file hash and document count.
