from io import BytesIO
from docx import Document as DocxDocument
from pypdf import PdfReader


def _extract_heading(text: str):
    """Pick the first short non-sentence line as a section heading."""
    for line in text.splitlines():
        cleaned = line.strip()
        if 3 <= len(cleaned) <= 90 and not cleaned.endswith("."):
            return cleaned
    return None


def parse_pdf_bytes(data: bytes) -> list[dict]:
    """Extract page-numbered text and headings from raw PDF bytes."""
    reader = PdfReader(BytesIO(data))
    pages = []

    for page_num, page in enumerate(reader.pages, start=1):
        raw_text = (page.extract_text() or "").strip()
        if not raw_text:
            continue
        pages.append(
            {
                "page_number": page_num,
                "text": raw_text,
                "section_heading": _extract_heading(raw_text),
            }
        )
    return pages


def parse_docx_bytes(data: bytes, chars_per_page: int = 2400) -> list[dict]:
    """Extract paragraph text from DOCX bytes grouped into page-sized sections."""
    doc = DocxDocument(BytesIO(data))
    pages = []
    buffer = []
    buffer_chars = 0
    current_heading = None
    page_num = 1

    for para in doc.paragraphs:
        text = para.text.strip()
        if not text:
            continue

        style_name = (para.style.name or "").lower() if para.style else ""
        if "heading" in style_name and not current_heading:
            current_heading = text[:90]

        buffer.append(text)
        buffer_chars += len(text)

        if buffer_chars >= chars_per_page:
            joined = "\n".join(buffer)
            pages.append(
                {
                    "page_number": page_num,
                    "text": joined,
                    "section_heading": current_heading or _extract_heading(joined),
                }
            )
            page_num += 1
            buffer = []
            buffer_chars = 0
            current_heading = None

    if buffer:
        joined = "\n".join(buffer)
        pages.append(
            {
                "page_number": page_num,
                "text": joined,
                "section_heading": current_heading or _extract_heading(joined),
            }
        )

    return pages


def parse_document_bytes(data: bytes, mime_type: str, filename: str = "") -> list[dict]:
    """Dispatch raw document bytes to the PDF or DOCX parser."""
    lower_name = filename.lower()
    if mime_type == "application/pdf" or lower_name.endswith(".pdf"):
        return parse_pdf_bytes(data)
    if (
        mime_type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        or lower_name.endswith(".docx")
    ):
        return parse_docx_bytes(data)
    raise ValueError(f"Unsupported document format: {mime_type}")
