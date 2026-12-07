from agents.state import SynState
from app.services.grounding import REFUSAL


async def writer_node(state: SynState) -> dict:
    """Render verified findings without a second generation step."""
    findings = state.get("key_findings", [])
    used = {i for f in findings for i in f["chunk_ids"]}
    sources = {
        h["chunk_id"]: h
        for group in state.get("raw_results", [])
        for h in group["hits"]
        if h.get("chunk_id") in used
    }
    references = [
        f"- [{i}] {h.get('title') or h['document_id']} ({h['document_id']}, {h['section']})"
        for i, h in sources.items()
    ]
    body = state.get("analysis") or REFUSAL
    if references:
        body += "\n\n## Sources\n\n" + "\n".join(references)
    summary = f"{len(findings)} cited findings." if findings else REFUSAL
    return {
        "report_title": "Research evidence report",
        "report_body": body,
        "report_summary": summary,
        "current_agent": "publisher",
        "status": "publishing",
    }
