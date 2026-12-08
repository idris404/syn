import asyncio
import uuid

import numpy as np
from qdrant_client import AsyncQdrantClient, models

from app.services import qdrant_service, trial_service


class TinyTokenizer:
    def __call__(self, text, **options):
        if options.get("return_offsets_mapping"):
            import re

            return {"offset_mapping": [m.span() for m in re.finditer(r"\S+", text)]}
        return {"input_ids": []}

    def decode(self, ids):
        return ""


class TinyEncoder:
    """A two-dimensional encoder keeps storage regression tests offline."""

    tokenizer = TinyTokenizer()

    def encode(self, texts):
        return np.tile([1.0, 0.0], (len(texts), 1))


def test_refresh_replaces_passages_and_keeps_legacy_documents_searchable(monkeypatch):
    async def exercise():
        client = AsyncQdrantClient(":memory:")
        encoder = TinyEncoder()
        monkeypatch.setattr(trial_service, "get_embedding_model", lambda: encoder)
        monkeypatch.setattr(qdrant_service, "get_qdrant_client", lambda: client)
        await client.create_collection(
            "papers",
            vectors_config=models.VectorParams(size=2, distance=models.Distance.COSINE),
        )
        parent = str(uuid.uuid4())
        legacy = str(uuid.uuid4())
        await client.upsert(
            "papers",
            [
                models.PointStruct(
                    id=legacy,
                    vector=[1.0, 0.0],
                    payload={
                        "pmid": "old",
                        "abstract": "Old evidence.",
                        "source": "pubmed",
                    },
                )
            ],
        )
        record = {
            "pmid": "1",
            "source": "pubmed",
            "title": "Sample",
            "abstract": "A unique observation.",
        }

        async def index(sections):
            return await qdrant_service.upsert_paper(
                parent, [1.0, 0.0], record, collection="papers", sections=sections
            )

        assert (
            await index([("Methods", "First."), ("Results", "Obsolete sentence.")]) == 2
        )
        assert await index([("Results", "Updated sentence.")]) == 1
        assert await index([("Results", "Updated sentence.")]) == 1

        async def hits(evidence):
            return await qdrant_service.search_papers(
                [1.0, 0.0], collection="papers", evidence=evidence
            )

        assert {h["pmid"] for h in await hits(False)} == {"old", "1"}
        evidence = await hits(True)
        assert len(evidence) == 2
        assert [h["text"] for h in evidence if "chunk_id" in h] == ["Updated sentence."]
        scanned = await qdrant_service.scan_passages("papers", source_filter="pubmed")
        assert {payload["pmid"] for payload, _ in scanned} == {"old", "1"}
        assert all(vector is not None for _, vector in scanned)
        assert not await qdrant_service.search_papers(
            [1.0, 0.0], collection="papers", evidence=True, source_filter="biorxiv"
        )
        await client.close()

    asyncio.run(exercise())
