import tiktoken
from langchain_text_splitters import RecursiveCharacterTextSplitter

_TOKEN_ENCODING = tiktoken.get_encoding("cl100k_base")


def count_tokens(text: str) -> int:
    """Count exact tokens for a chunk using tiktoken cl100k_base."""
    return max(1, len(_TOKEN_ENCODING.encode(text)))


def chunk_parsed_pages(
    pages: list[dict],
    chunk_size: int = 900,
    chunk_overlap: int = 150,
) -> list[dict]:
    """Split parsed document pages into overlapping chunks while keeping page metadata."""
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", ". ", " ", ""],
        length_function=len,
    )

    records = []
    chunk_idx = 0

    for page in pages:
        cleaned_page = page["text"].strip()
        if not cleaned_page:
            continue

        splits = splitter.split_text(cleaned_page)
        for piece in splits:
            text = piece.strip()
            if not text:
                continue
            records.append(
                {
                    "chunk_index": chunk_idx,
                    "page_number": page["page_number"],
                    "section_heading": page.get("section_heading"),
                    "text": text,
                    "token_count": count_tokens(text),
                }
            )
            chunk_idx += 1

    return records
