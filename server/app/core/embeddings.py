from langchain_openai import OpenAIEmbeddings
from app.core.config import settings


class EmbeddingError(RuntimeError):
    """Raised when OpenAI embeddings cannot be generated."""


def get_embedding_model() -> OpenAIEmbeddings:
    """Create the LangChain OpenAIEmbeddings model using OpenRouter/OpenAI settings."""
    if not settings.llm_api_key:
        raise EmbeddingError("LLM_API_KEY is missing in server/.env.")

    return OpenAIEmbeddings(
        model=settings.embedding_model,
        dimensions=settings.embedding_dimensions,
        api_key=settings.llm_api_key,
        base_url=settings.llm_base_url,
        check_embedding_ctx_length=False,
        timeout=45.0,
    )


async def embed_texts(texts: list[str], batch_size: int = 24) -> list[list[float]]:
    """Generate embedding vectors for a list of text strings in batches."""
    if not texts:
        return []

    model = get_embedding_model()
    all_vectors = []
    for start in range(0, len(texts), batch_size):
        batch = texts[start : start + batch_size]
        vectors = await model.aembed_documents(batch)
        all_vectors.extend(vectors)
    return all_vectors


async def embed_query(text: str) -> list[float]:
    """Generate a single embedding vector for a search query."""
    model = get_embedding_model()
    return await model.aembed_query(text)
