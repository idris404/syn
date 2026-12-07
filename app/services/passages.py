"""Passages retain their source locator and the full text presented to the model."""

import hashlib
import json
import uuid

BODY_TOKENS = 192
OVERLAP_TOKENS = 32


def document_id(record):
    for key in ("nct_id", "pmid", "doi", "product_number", "upload_id"):
        if record.get(key):
            return f"{key}:{record[key]}"
    raise ValueError("A source identifier is required")


def field_sentences(fields):
    return " ".join(
        f"{label}: {value}." for label, value in fields if value not in (None, "", [])
    )


def legacy_sections(record):
    if record.get("text") or record.get("abstract"):
        return [
            (
                record.get("section") or "abstract",
                record.get("text") or record["abstract"],
            )
        ]
    fields = (
        "status",
        "phase",
        "sponsor",
        "active_substance",
        "inn",
        "atc_code",
        "authorisation_status",
        "category",
        "orphan_medicine",
        "revision_date",
    )
    return [
        (
            "record",
            field_sentences((key.replace("_", " "), record.get(key)) for key in fields),
        )
    ]


def make_passage(record, section, text, ordinal):
    doc_id = document_id(record)
    locator = [
        doc_id,
        record.get("page"),
        record.get("chunk_index"),
        section,
        ordinal,
        text,
    ]
    digest = hashlib.sha256(
        json.dumps(locator, ensure_ascii=False).encode()
    ).hexdigest()[:32]
    return {
        **record,
        "document_id": doc_id,
        "chunk_id": str(uuid.UUID(digest)),
        "section": section,
        "text": text,
        "ordinal": ordinal,
    }


def split_record(record, sections, tokenizer):
    chunks = []
    for section, body in sections:
        if not body or not body.strip():
            continue
        offsets = tokenizer(
            body,
            add_special_tokens=False,
            return_offsets_mapping=True,
            truncation=False,
            verbose=False,
        )["offset_mapping"]
        body_end = len(body.rstrip())
        for start in range(0, len(offsets), BODY_TOKENS - OVERLAP_TOKENS):
            window = offsets[start : start + BODY_TOKENS]
            text = body[window[0][0] : window[-1][1]].strip()
            chunk = make_passage(record, section, text, len(chunks))
            # Exclude sentence fragments cut by a window from extractive claims.
            begin, end = window[0][0], window[-1][1]
            previous = begin
            while previous and body[previous - 1].isspace():
                previous -= 1
            chunk["partial_start"] = bool(
                previous and (previous == begin or body[previous - 1] not in ".!?")
            )
            chunk["partial_end"] = end < body_end and (
                not body[end].isspace() or not text.endswith((".", "!", "?"))
            )
            chunks.append(chunk)
            if start + BODY_TOKENS >= len(offsets):
                break
    return chunks


def embedding_text(chunk, tokenizer):
    prefix = f"{chunk.get('title') or ''} | {chunk['section']}"
    ids = tokenizer(prefix, add_special_tokens=False, truncation=True, max_length=48)[
        "input_ids"
    ]
    return f"{tokenizer.decode(ids)} | {chunk['text']}"


def as_evidence(hit):
    if hit.get("chunk_id") and hit.get("text"):
        return hit
    sections = legacy_sections(hit)
    section, body = sections[0]
    if not body or not any(
        hit.get(k) for k in ("pmid", "doi", "nct_id", "upload_id", "product_number")
    ):
        return None
    return {**make_passage(hit, section, body, 0), "legacy": True}
