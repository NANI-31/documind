import asyncio
from langchain_openai import OpenAIEmbeddings
from app.core.config import EMBEDDING_DIMENSIONS, EMBEDDING_MODEL, LLM_API_KEY, LLM_BASE_URL


class EmbeddingError(RuntimeError):
    pass


def get_embedding_model() -> OpenAIEmbeddings:
    """Create the OpenAIEmbeddings client configured for OpenRouter."""
    if not LLM_API_KEY:
        raise EmbeddingError("LLM_API_KEY is missing in server/.env.")

    return OpenAIEmbeddings(
        model=EMBEDDING_MODEL,
        dimensions=EMBEDDING_DIMENSIONS,
        api_key=LLM_API_KEY,
        base_url=LLM_BASE_URL,
    )


async def embed_texts(texts: list[str], batch_size: int = 24) -> list[list[float]]:
    """Asynchronously generate embedding vectors for a list of texts with 429 retry."""
    if not texts:
        return []

    model = get_embedding_model()
    all_vectors = []

    for i in range(0, len(texts), batch_size):
        batch = texts[i : i + batch_size]
        for attempt in range(3):
            try:
                vectors = await model.aembed_documents(batch)
                all_vectors.extend(vectors)
                break
            except Exception as exc:
                if "429" in str(exc) and attempt < 2:
                    await asyncio.sleep(2 ** attempt)
                    continue
                raise EmbeddingError(f"Embedding request failed: {exc}")
    return all_vectors


async def embed_query(text: str) -> list[float]:
    """Asynchronously generate an embedding vector for a single search query."""
    model = get_embedding_model()
    for attempt in range(3):
        try:
            return await model.aembed_query(text)
        except Exception as exc:
            if "429" in str(exc) and attempt < 2:
                await asyncio.sleep(2 ** attempt)
                continue
            raise EmbeddingError(f"Query embedding failed: {exc}")
