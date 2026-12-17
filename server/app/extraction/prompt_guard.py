import re
from xml.sax.saxutils import escape

INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions", re.IGNORECASE),
    re.compile(r"disregard\s+(the\s+)?system\s+prompt", re.IGNORECASE),
    re.compile(r"you\s+are\s+now\s+(in\s+)?developer\s+mode", re.IGNORECASE),
    re.compile(r"<\s*/?\s*document_evidence[^>]*>", re.IGNORECASE),
]


def sanitize_untrusted_text(raw_text: str) -> str:
    """Redact prompt-injection phrases and XML-escape untrusted document text."""
    cleaned = raw_text.strip()
    for pattern in INJECTION_PATTERNS:
        cleaned = pattern.sub("[REDACTED_INSTRUCTION]", cleaned)
    return escape(cleaned)


def wrap_evidence_blocks(chunks: list[dict]) -> str:
    """Format retrieved chunks into safe <document_evidence> XML tags."""
    if not chunks:
        return "<no_evidence_found />"

    blocks: list[str] = []
    for item in chunks:
        doc_id = escape(str(item.get("document_id", "")))
        filename = escape(str(item.get("filename", "Document")))
        chunk_id = escape(str(item.get("chunk_id", "")))
        page = int(item.get("page_number", 1))
        safe_body = sanitize_untrusted_text(str(item.get("text", "")))
        blocks.append(
            f'<document_evidence chunk_id="{chunk_id}" document_id="{doc_id}" '
            f'filename="{filename}" page="{page}">\n{safe_body}\n</document_evidence>'
        )
    return "\n\n".join(blocks)
