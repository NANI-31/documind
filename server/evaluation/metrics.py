import math


def recall_at_k(retrieved_ids: list[str], expected_ids: list[str], k: int) -> float:
    """Compute Recall@K as the fraction of expected chunk IDs found in the top K hits."""
    if not expected_ids:
        return 1.0 if not retrieved_ids else 0.0
    top_k = set(retrieved_ids[:k])
    hits = sum(1 for item in expected_ids if item in top_k)
    return hits / len(expected_ids)


def precision_at_k(retrieved_ids: list[str], expected_ids: list[str], k: int) -> float:
    """Compute Precision@K as the fraction of top K hits that are relevant."""
    if k <= 0:
        return 0.0
    top = retrieved_ids[:k]
    if not top:
        return 1.0 if not expected_ids else 0.0
    expected_set = set(expected_ids)
    hits = sum(1 for item in top if item in expected_set)
    return hits / len(top)


def reciprocal_rank(retrieved_ids: list[str], expected_ids: list[str]) -> float:
    """Compute Reciprocal Rank (1 / rank of first relevant hit)."""
    if not expected_ids:
        return 1.0 if not retrieved_ids else 0.0
    expected_set = set(expected_ids)
    for rank, item in enumerate(retrieved_ids, start=1):
        if item in expected_set:
            return 1.0 / rank
    return 0.0


def ndcg_at_k(retrieved_ids: list[str], expected_ids: list[str], k: int) -> float:
    """Compute Normalized Discounted Cumulative Gain at rank K."""
    if not expected_ids:
        return 1.0 if not retrieved_ids else 0.0
    expected_set = set(expected_ids)
    dcg = 0.0
    for idx, item in enumerate(retrieved_ids[:k], start=1):
        if item in expected_set:
            dcg += 1.0 / math.log2(idx + 1)

    ideal_hits = min(len(expected_set), k)
    idcg = sum(1.0 / math.log2(idx + 1) for idx in range(1, ideal_hits + 1))
    return dcg / idcg if idcg > 0 else 0.0


def page_coverage(retrieved_pages: list[int], expected_pages: list[int]) -> float:
    """Compute the fraction of expected source page numbers covered by retrieved hits."""
    if not expected_pages:
        return 1.0 if not retrieved_pages else 0.0
    retrieved_set = set(retrieved_pages)
    hits = sum(1 for p in expected_pages if p in retrieved_set)
    return hits / len(expected_pages)


def extraction_field_metrics(
    predicted_fields: dict[str, str],
    expected_fields: dict[str, str],
) -> dict[str, float]:
    """Compute precision, recall, and F1 between extracted and expected field values."""
    if not predicted_fields and not expected_fields:
        return {"precision": 1.0, "recall": 1.0, "f1": 1.0}
    if not predicted_fields or not expected_fields:
        return {"precision": 0.0, "recall": 0.0, "f1": 0.0}

    true_positives = 0
    for key, exp_val in expected_fields.items():
        pred_val = predicted_fields.get(key)
        if pred_val is None:
            continue
        norm_pred = " ".join(pred_val.lower().split())
        norm_exp = " ".join(exp_val.lower().split())
        if norm_exp in norm_pred or norm_pred in norm_exp:
            true_positives += 1

    precision = true_positives / len(predicted_fields)
    recall = true_positives / len(expected_fields)
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    return {
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
    }
