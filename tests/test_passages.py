from app.services import passages
from app.ingestion.pubmed import _parse_xml


class WordTokenizer:
    def __call__(self, text, **kwargs):
        import re

        return {"offset_mapping": [m.span() for m in re.finditer(r"\S+", text)]}


def test_overlapping_windows_cover_tail_and_keep_locators():
    words = [f"word{i}" for i in range(420)]
    record = {"pmid": "42", "title": "Title", "source": "pubmed"}
    sections = [("Results", " ".join(words))]
    chunks = passages.split_record(record, sections, WordTokenizer())
    assert len(chunks) == 3
    assert chunks[0]["text"].split()[-32:] == chunks[1]["text"].split()[:32]
    assert chunks[-1]["text"].endswith("word419")
    assert all(
        c["section"] == "Results" and c["document_id"] == "pmid:42" for c in chunks
    )
    assert chunks == passages.split_record(record, sections, WordTokenizer())
    assert len({c["chunk_id"] for c in chunks}) == 3


def test_legacy_record_only_uses_stored_evidence():
    record = {"nct_id": "NCT1", "title": "A study", "phase": "Phase 2"}
    assert passages.as_evidence(record)["text"] == "phase: Phase 2."
    assert passages.as_evidence({"title": "A study"}) is None


def test_structured_pubmed_sections_survive_parsing():
    xml = """<PubmedArticleSet><PubmedArticle><MedlineCitation><PMID>1</PMID>
    <Article><Abstract><AbstractText Label="RESULTS">A <i>late</i> result.</AbstractText>
    </Abstract></Article></MedlineCitation></PubmedArticle></PubmedArticleSet>"""
    assert _parse_xml(xml)[0]["sections"] == [("RESULTS", "A late result.")]
