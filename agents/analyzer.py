from agents.state import SynState
from app.services import rag_service


async def analyzer_node(state: SynState) -> dict:
    findings = []
    errors = []
    seen = set()
    groups = state.get("raw_results", [])
    for group in groups:
        if group.get("error"):
            errors.append(f"Retrieval unavailable for {group.get('source', 'target')}.")
            continue
        result = await rag_service.answer_question(group["query"], group["hits"], judge=True)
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
    fallback = rag_service.grounding.REFUSAL
    if groups and all(group.get("error") for group in groups):
        fallback = "Retrieval is unavailable."
    elif "analyzer: generation unavailable" in errors:
        fallback = "Answer generation is unavailable."
    return {
        "analysis": analysis or fallback,
        "key_findings": findings,
        "competitor_updates": [],
        "errors": errors,
        "current_agent": "writer",
        "status": "writing",
    }
