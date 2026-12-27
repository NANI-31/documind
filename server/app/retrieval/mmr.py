import numpy as np


def _cosine(a: np.ndarray, b: np.ndarray) -> float:
    """Compute cosine similarity between two NumPy vectors."""
    denom = float(np.sqrt(np.sum(a * a)) * np.sqrt(np.sum(b * b)))
    if denom == 0.0:
        return 0.0
    return float(np.sum(a * b) / denom)


def mmr_rerank(
    query_vector: list[float],
    candidates: list[dict],
    top_k: int = 5,
    lambda_mult: float = 0.65,
) -> list[dict]:
    """Select diverse yet query-relevant chunks using Maximal Marginal Relevance."""
    if not candidates or top_k <= 0:
        return []

    if len(candidates) <= 1 or top_k == 1:
        return candidates[:top_k]

    q_arr = np.array(query_vector, dtype=float)
    cand_vecs = []
    for c in candidates:
        emb = c.get("embedding") or []
        if len(emb) == len(q_arr):
            cand_vecs.append(np.array(emb, dtype=float))
        else:
            cand_vecs.append(None)

    if any(v is None for v in cand_vecs):
        return sorted(candidates, key=lambda c: c["score"], reverse=True)[:top_k]

    rel_scores = []
    for c, vec in zip(candidates, cand_vecs):
        if c["score"] > 0:
            rel_scores.append(float(c["score"]))
        else:
            rel_scores.append(_cosine(q_arr, vec))

    selected_indices = []
    remaining_indices = list(range(len(candidates)))

    first_idx = max(remaining_indices, key=lambda idx: rel_scores[idx])
    selected_indices.append(first_idx)
    remaining_indices.remove(first_idx)

    while remaining_indices and len(selected_indices) < top_k:
        best_idx = remaining_indices[0]
        best_mmr = float("-inf")

        for idx in remaining_indices:
            relevance = rel_scores[idx]
            max_sim_to_selected = max(
                _cosine(cand_vecs[idx], cand_vecs[sel_idx])
                for sel_idx in selected_indices
            )
            mmr_score = lambda_mult * relevance - (1.0 - lambda_mult) * max_sim_to_selected
            if mmr_score > best_mmr:
                best_mmr = mmr_score
                best_idx = idx

        selected_indices.append(best_idx)
        remaining_indices.remove(best_idx)

    return [candidates[idx] for idx in selected_indices]
