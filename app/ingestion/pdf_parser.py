import re
import uuid
from dataclasses import dataclass

from loguru import logger

SECTION_PATTERNS = {
    "abstract": re.compile(r"(?i)^(abstract|summary|résumé)"),
    "methods": re.compile(r"(?i)^(methods?|materials?\s+and\s+methods?|methodology|patients?\s+and\s+methods?)"),
    "results": re.compile(r"(?i)^(results?|findings?|outcomes?)"),
    "discussion": re.compile(r"(?i)^(discussion|conclusions?|conclusion\s+and\s+discussion)"),
}


@dataclass
class PdfChunk:
    text: str
    page: int
    chunk_index: int
    section: str
    filename: str
    total_chunks: int = 0
    upload_id: str = ""


def _detect_section(line: str, current: str) -> str:
    stripped = line.strip()
    for section, pattern in SECTION_PATTERNS.items():
        if pattern.match(stripped):
            return section
    return current


def _clean_text(text: str) -> str:
    # Normalise whitespace
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"[ \t]+", " ", text)
    return text.strip()


def chunk_text(text: str, chunk_size: int = 400, overlap: int = 50) -> list[str]:
    if chunk_size <= 0 or overlap < 0 or overlap >= chunk_size:
        raise ValueError("chunk_size must be positive and overlap smaller than chunk_size")
    words = text.split()
    chunks = []
    start = 0
    while start < len(words):
        end = min(start + chunk_size, len(words))
        chunks.append(" ".join(words[start:end]))
        if end == len(words):
            break
        start = end - overlap
    return chunks


def parse_pdf(file_bytes: bytes, filename: str, upload_id: str) -> list[PdfChunk]:
    try:
        import fitz  # PyMuPDF
    except ImportError as e:
        raise RuntimeError("PyMuPDF not installed") from e

    doc = fitz.open(stream=file_bytes, filetype="pdf")
    all_chunks: list[PdfChunk] = []
    current_section = "other"

    for page_num, page in enumerate(doc):
        raw = page.get_text("text")
        if not raw.strip():
            # fallback to pdfplumber
            try:
                import io
                import pdfplumber
                with pdfplumber.open(io.BytesIO(file_bytes)) as plumber:
                    plumber_page = plumber.pages[page_num]
                    raw = plumber_page.extract_text() or ""
            except Exception:
                pass

        cleaned = _clean_text(raw)
        if not cleaned:
            continue

        sections = []
        for line in cleaned.splitlines():
            section = _detect_section(line, current_section)
            if not sections or section != current_section:
                sections.append([])
            sections[-1].append((section, line))
            current_section = section

        for lines in sections:
            section = lines[0][0]
            # Token windows are built once, after preserving the original section boundaries.
            body = " ".join(line for _, line in lines)
            all_chunks.append(PdfChunk(text=body, page=page_num, chunk_index=len(all_chunks),
                                       section=section, filename=filename, upload_id=upload_id))

    doc.close()

    total = len(all_chunks)
    for chunk in all_chunks:
        chunk.total_chunks = total

    logger.info(f"PDF parsed: {filename} — {len(doc_pages(file_bytes))} pages, {total} chunks")
    return all_chunks


def doc_pages(file_bytes: bytes) -> list:
    import fitz
    doc = fitz.open(stream=file_bytes, filetype="pdf")
    pages = list(doc)
    doc.close()
    return pages


def chunk_id(upload_id: str, chunk_index: int) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"pdf:{upload_id}:{chunk_index}"))
