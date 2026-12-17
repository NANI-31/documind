import httpx
from app.core.config import settings


class EmbeddingError(RuntimeError):
    pass


async def _embed_via_openai_compatible(batch: list[str]) -> list[list[float]]:
    """Request embeddings from OpenRouter or any OpenAI-compatible endpoint."""
    if not settings.llm_api_key:
        raise EmbeddingError("LLM_API_KEY is missing for embeddings.")

    url = f"{settings.llm_base_url.rstrip('/')}/embeddings"
    payload = {
        "model": settings.embedding_model,
        "dimensions": settings.embedding_dimensions,
        "input": batch,
    }
    async with httpx.AsyncClient(timeout=45.0) as client:
        response = await client.post(
            url,
            headers={"Authorization": f"Bearer {settings.llm_api_key}"},
            json=payload,
        )

    if response.status_code != 200:
        raise EmbeddingError(
            f"Embeddings API returned {response.status_code}: {response.text[:240]}"
        )

    items = response.json().get("data", [])
    items.sort(key=lambda item: item.get("index", 0))
    vectors = [item["embedding"] for item in items]
    if len(vectors) != len(batch):
        raise EmbeddingError("Embedding response count mismatch.")
    return vectors


async def _embed_via_huggingface(batch: list[str]) -> list[list[float]]:
    """Request embeddings from the Hugging Face Inference Router."""
    if not settings.hf_token:
        raise EmbeddingError("HF_TOKEN is missing for Hugging Face Inference API.")

    url = (
        f"https://router.huggingface.co/hf-inference/models/"
        f"{settings.hf_embedding_model}/pipeline/feature-extraction"
    )
    async with httpx.AsyncClient(timeout=45.0) as client:
        response = await client.post(
            url,
            headers={"Authorization": f"Bearer {settings.hf_token}"},
            json={"inputs": batch, "options": {"wait_for_model": True}},
        )

    if response.status_code != 200:
        raise EmbeddingError(
            f"Hugging Face Inference API returned {response.status_code}: {response.text[:240]}"
        )

    raw = response.json()
    vectors = []
    for entry in raw:
        if isinstance(entry, list) and entry and isinstance(entry[0], list):
            pooled = [sum(col) / len(entry) for col in zip(*entry)]
            vectors.append(pooled)
        else:
            vectors.append(entry)
    return vectors


async def _embed_batch(batch: list[str]) -> list[list[float]]:
    """Route a batch of strings to the active configured embedding provider."""
    provider = settings.embedding_provider.lower().strip()

    if provider == "huggingface":
        try:
            return await _embed_via_huggingface(batch)
        except EmbeddingError:
            if settings.llm_api_key:
                return await _embed_via_openai_compatible(batch)
            raise

    if provider in ("openrouter", "openai") or (provider == "auto" and settings.llm_api_key):
        return await _embed_via_openai_compatible(batch)

    if settings.hf_token:
        return await _embed_via_huggingface(batch)

    raise EmbeddingError(
        "No working embedding provider configured (set LLM_API_KEY or funded HF_TOKEN)."
    )


async def embed_texts(texts: list[str], batch_size: int = 24) -> list[list[float]]:
    """Generate embedding vectors for a list of texts in batches."""
    if not texts:
        return []

    all_vectors = []
    for i in range(0, len(texts), batch_size):
        batch = texts[i : i + batch_size]
        vectors = await _embed_batch(batch)
        all_vectors.extend(vectors)
    return all_vectors


async def embed_query(text: str) -> list[float]:
    """Generate a single embedding vector for a search query."""
    vectors = await embed_texts([text])
    return vectors[0]
