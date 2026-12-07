from agents.state import SynState
from app.services import rag_service


async def analyzer_node(state: SynState) -> dict:
    findings = []
    errors = []
    seen = set()
    for group in state.get("raw_results", []):
        result = await rag_service.answer_question(group["query"], group["hits"])
        if result.status == "generation_unavailable":
            errors.append("analyzer: generation unavailable")
        support = rag_service.grounding.evidence_summary(result.claims, group["hits"])
        for claim, confidence in zip(result.claims, support["claims"], strict=True):
            key = (claim["text"], tuple(claim["chunk_ids"]))
            if key in seen:
                continue
            seen.add(key)
            evidence = " ".join(f"[{i}]" for i in claim["chunk_ids"])
            findings.append(
                {
                    "finding": claim["text"],
                    "evidence": evidence,
                    "importance": "medium",
                    "confidence": confidence,
                    "chunk_ids": claim["chunk_ids"],
                }
            )
    analysis = "\n\n".join(f"{f['finding']} {f['evidence']}" for f in findings)
    fallback = (
        "Answer generation is unavailable." if errors else rag_service.grounding.REFUSAL
    )
    return {
        "analysis": analysis or fallback,
        "key_findings": findings,
        "competitor_updates": [],
        "errors": errors,
        "current_agent": "writer",
        "status": "writing",
    }
