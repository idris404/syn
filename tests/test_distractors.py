import hashlib
import json
from pathlib import Path


def test_frozen_distractors_have_unique_pubmed_ids_and_do_not_change_gold():
    root = Path(__file__).parents[1] / "evaluation"
    snapshot = root / "distractors/pubmed_abstracts.json"
    assert hashlib.sha256(snapshot.read_bytes()).hexdigest() == (
        "2de46808c977de900a93a575b337fbeb2078022304129eb7488f62a9b4005182"
    )
    distractors = json.loads(snapshot.read_text())
    assert len(distractors) == 300
    assert len({doc["pmid"] for doc in distractors}) == 300
    assert all(
        doc["source"] == "pubmed"
        and doc["pmid"].isdigit()
        and doc["license"] == "cc by"
        and doc["title"]
        and doc["sections"]
        and doc["url"] == f"https://pubmed.ncbi.nlm.nih.gov/{doc['pmid']}/"
        for doc in distractors
    )
    for version in ("v1", "v2"):
        gold = json.loads((root / version / "corpus.json").read_text())
        assert not {doc["pmid"] for doc in distractors} & {doc["pmid"] for doc in gold}
