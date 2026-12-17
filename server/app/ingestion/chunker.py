from langchain_text_splitters import RecursiveCharacterTextSplitter


def estimate_token_count(text: str) -> int:
    """Estimate the token count of a chunk without loading a tokenizer."""
    words = len(text.split())
    chars = max(1, len(text) // 4)
    return max(words, chars)


def chunk_parsed_pages(pages: list[dict], chunk_size: int = 900, chunk_overlap: int = 150) -> list[dict]:
    """Split parsed document pages into overlapping chunks while preserving page metadata."""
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
                    "token_count": estimate_token_count(text),
                }
            )
            chunk_idx += 1

    return records
