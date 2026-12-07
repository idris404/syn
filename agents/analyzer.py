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
        for claim in result.claims:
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
                    "chunk_ids": claim["chunk_ids"],
                }
            )
    analysis = "\n\n".join(f"{f['finding']} {f['evidence']}" for f in findings)
    return {
        "analysis": analysis or rag_service.grounding.REFUSAL,
        "key_findings": findings,
        "competitor_updates": [],
        "errors": errors,
        "current_agent": "writer",
        "status": "writing",
    }
