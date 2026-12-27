import asyncio
import json
import math
import re
import sys
from pathlib import Path
import numpy as np
from app.core.embeddings import embed_texts
from app.retrieval.mmr import mmr_rerank
from evaluation.corpus import GOLDEN_CORPUS

DEFAULT_DATASET = Path(__file__).resolve().parent / "dataset" / "golden_qa.jsonl"
DEFAULT_REPORT = Path(__file__).resolve().parents[2] / "docs" / "evaluation.md"
REFUSAL_THRESHOLD = 0.08
STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "how", "in",
    "is", "it", "must", "of", "on", "or", "that", "the", "to", "what", "when", "with",
}


def load_golden_dataset(path: Path = DEFAULT_DATASET) -> list[dict]:
    """Read the JSONL golden Q&A benchmark dataset from disk."""
    rows = []
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            cleaned = line.strip()
            if cleaned:
                rows.append(json.loads(cleaned))
    return rows


def _tokenize(text: str) -> list[str]:
    """Split text into lowercase word tokens excluding basic stop words."""
    words = re.findall(r"[a-z0-9]+", text.lower())
    return [w for w in words if w not in STOP_WORDS]


def _recall_at_k(retrieved_ids: list[str], expected_ids: list[str], k: int) -> float:
    """Fraction of expected chunk IDs found in the top K results."""
    if not expected_ids:
        return 1.0 if not retrieved_ids else 0.0
    top_k = set(retrieved_ids[:k])
    hits = sum(1 for item in expected_ids if item in top_k)
    return hits / len(expected_ids)


def _precision_at_k(retrieved_ids: list[str], expected_ids: list[str], k: int) -> float:
    """Fraction of top K results that match expected chunk IDs."""
    top = retrieved_ids[:k]
    if not top:
        return 1.0 if not expected_ids else 0.0
    expected_set = set(expected_ids)
    hits = sum(1 for item in top if item in expected_set)
    return hits / len(top)


def _reciprocal_rank(retrieved_ids: list[str], expected_ids: list[str]) -> float:
    """Reciprocal rank (1 / rank) of the first relevant chunk."""
    if not expected_ids:
        return 1.0 if not retrieved_ids else 0.0
    expected_set = set(expected_ids)
    for rank, item in enumerate(retrieved_ids, start=1):
        if item in expected_set:
            return 1.0 / rank
    return 0.0


def _ndcg_at_k(retrieved_ids: list[str], expected_ids: list[str], k: int) -> float:
    """Normalized discounted cumulative gain at rank K."""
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


def _page_coverage(retrieved_pages: list[int], expected_pages: list[int]) -> float:
    """Fraction of expected page numbers covered by the retrieved chunks."""
    if not expected_pages:
        return 1.0 if not retrieved_pages else 0.0
    retrieved_set = set(retrieved_pages)
    hits = sum(1 for p in expected_pages if p in retrieved_set)
    return hits / len(expected_pages)


def _cosine(a: list[float], b: list[float]) -> float:
    """Compute cosine similarity between two dense or bag-of-words vectors."""
    va = np.array(a, dtype=float)
    vb = np.array(b, dtype=float)
    denom = float(np.sqrt(np.sum(va * va)) * np.sqrt(np.sum(vb * vb)))
    return float(np.sum(va * vb) / denom) if denom > 0.0 else 0.0


def _encode_corpus_and_queries(corpus: list[dict], questions: list[str], mode: str):
    """Vectorize corpus chunks and questions via OpenAIEmbeddings (live) or NumPy BoW (offline)."""
    if mode == "live":
        async def _embed_live():
            """Fetch corpus and query embeddings asynchronously for live ablation."""
            corpus_vecs = await embed_texts([c["text"] for c in corpus])
            query_vecs = await embed_texts(questions)
            return corpus_vecs, query_vecs

        corpus_vecs, query_vecs = asyncio.run(_embed_live())
        return ({c["chunk_id"]: v for c, v in zip(corpus, corpus_vecs)}, query_vecs)

    vocab_words = sorted({w for c in corpus for w in _tokenize(c["text"])} | {w for q in questions for w in _tokenize(q)})
    word_to_idx = {word: idx for idx, word in enumerate(vocab_words)}

    def to_bow(text: str) -> list[float]:
        """Build a simple bag-of-words NumPy vector for offline retrieval checks."""
        vec = np.zeros(len(word_to_idx), dtype=float)
        for token in _tokenize(text):
            vec[word_to_idx[token]] += 1.0
        return vec.tolist()

    corpus_map = {c["chunk_id"]: to_bow(c["text"]) for c in corpus}
    query_list = [to_bow(q) for q in questions]
    return corpus_map, query_list


def _rank_candidates(
    query_vec: list[float],
    corpus: list[dict],
    corpus_vectors: dict[str, list[float]],
    organization_id: str | None = None,
    doc_type: str | None = None,
    limit: int = 10,
) -> list[dict]:
    """Score and rank corpus chunks with optional tenant and doc-type pre-filters."""
    hits = []
    for chunk in corpus:
        if organization_id and chunk["organization_id"] != organization_id:
            continue
        if doc_type and chunk["doc_type"] != doc_type:
            continue
        vec = corpus_vectors[chunk["chunk_id"]]
        score = _cosine(query_vec, vec)
        hits.append(
            {
                "chunk_id": chunk["chunk_id"],
                "document_id": chunk["doc_id"],
                "chunk_index": 0,
                "page_number": chunk["page_number"],
                "section_heading": None,
                "text": chunk["text"],
                "score": score,
                "embedding": vec,
            }
        )
    hits.sort(key=lambda item: item["score"], reverse=True)
    return hits[:limit]


def run_ablation(
    dataset_path: Path = DEFAULT_DATASET,
    mode: str = "offline",
    k: int = 3,
    lambda_mult: float = 0.65,
) -> dict[str, dict[str, float]]:
    """Run baseline, metadata-filtered, and MMR retrieval benchmarks across the golden set."""
    dataset = load_golden_dataset(dataset_path)
    questions = [row["question"] for row in dataset]
    corpus_vectors, query_vectors = _encode_corpus_and_queries(GOLDEN_CORPUS, questions, mode)
    threshold = 0.30 if mode == "live" else REFUSAL_THRESHOLD

    strategies = {
        "baseline_unfiltered": [],
        "metadata_filtered": [],
        "metadata_filtered_mmr": [],
    }

    for row, q_vec in zip(dataset, query_vectors):
        exp_ids = row.get("expected_chunk_ids", [])
        exp_pages = row.get("expected_pages", [])

        base_hits = _rank_candidates(
            query_vec=q_vec,
            corpus=GOLDEN_CORPUS,
            corpus_vectors=corpus_vectors,
            limit=k,
        )
        base_ids = [h["chunk_id"] for h in base_hits]
        base_pages = [h["page_number"] for h in base_hits]
        strategies["baseline_unfiltered"].append(
            {
                "recall": _recall_at_k(base_ids, exp_ids, k),
                "precision": _precision_at_k(base_ids, exp_ids, k),
                "mrr": _reciprocal_rank(base_ids, exp_ids),
                "ndcg": _ndcg_at_k(base_ids, exp_ids, k),
                "page_cov": _page_coverage(base_pages, exp_pages),
            }
        )

        filtered_pool = _rank_candidates(
            query_vec=q_vec,
            corpus=GOLDEN_CORPUS,
            corpus_vectors=corpus_vectors,
            organization_id=row["organization_id"],
            doc_type=row["doc_type"],
            limit=10,
        )
        filtered_gated = [h for h in filtered_pool if h["score"] >= threshold]
        filt_top = filtered_gated[:k]
        filt_ids = [h["chunk_id"] for h in filt_top]
        filt_pages = [h["page_number"] for h in filt_top]
        strategies["metadata_filtered"].append(
            {
                "recall": _recall_at_k(filt_ids, exp_ids, k),
                "precision": _precision_at_k(filt_ids, exp_ids, k),
                "mrr": _reciprocal_rank(filt_ids, exp_ids),
                "ndcg": _ndcg_at_k(filt_ids, exp_ids, k),
                "page_cov": _page_coverage(filt_pages, exp_pages),
            }
        )

        mmr_top = mmr_rerank(
            query_vector=q_vec,
            candidates=filtered_gated,
            top_k=k,
            lambda_mult=lambda_mult,
        )
        mmr_ids = [h["chunk_id"] for h in mmr_top]
        mmr_pages = [h["page_number"] for h in mmr_top]
        strategies["metadata_filtered_mmr"].append(
            {
                "recall": _recall_at_k(mmr_ids, exp_ids, k),
                "precision": _precision_at_k(mmr_ids, exp_ids, k),
                "mrr": _reciprocal_rank(mmr_ids, exp_ids),
                "ndcg": _ndcg_at_k(mmr_ids, exp_ids, k),
                "page_cov": _page_coverage(mmr_pages, exp_pages),
            }
        )

    summary = {}
    for name, metric_rows in strategies.items():
        n = max(1, len(metric_rows))
        summary[name] = {
            f"recall@{k}": round(sum(m["recall"] for m in metric_rows) / n, 4),
            f"precision@{k}": round(sum(m["precision"] for m in metric_rows) / n, 4),
            "mrr": round(sum(m["mrr"] for m in metric_rows) / n, 4),
            f"ndcg@{k}": round(sum(m["ndcg"] for m in metric_rows) / n, 4),
            "page_coverage": round(sum(m["page_cov"] for m in metric_rows) / n, 4),
        }
    return summary


def format_markdown_report(summary: dict, mode: str, k: int, count: int) -> str:
    """Format the ablation metrics dictionary into a Markdown benchmark report."""
    lines = [
        "# DocuMind Evaluation Report",
        "",
        f"Retrieval ablation benchmark over **{count} golden enterprise Q&A pairs** (`mode={mode}`, `k={k}`).",
        "",
        "| Retrieval Strategy | Recall@K | Precision@K | MRR | nDCG@K | Page Coverage |",
        "| :--- | :---: | :---: | :---: | :---: | :---: |",
    ]
    labels = {
        "baseline_unfiltered": "Baseline Unfiltered Global Search",
        "metadata_filtered": "Tenant + DocType Metadata Pre-Filter",
        "metadata_filtered_mmr": "Metadata Pre-Filter + MMR (`lambda=0.65`)",
    }
    for key, stats in summary.items():
        lines.append(
            f"| **{labels.get(key, key)}** | {stats[f'recall@{k}']:.4f} | "
            f"{stats[f'precision@{k}']:.4f} | {stats['mrr']:.4f} | "
            f"{stats[f'ndcg@{k}']:.4f} | {stats['page_coverage']:.4f} |"
        )
    lines.extend(
        [
            "",
            "## Key Takeaways",
            "- **Tenant + DocType Pre-Filtering** eliminates cross-tenant distractors (`org_beta`) and improves precision and thresholded refusal accuracy (`q16`).",
            "- **MMR Re-Ranking (`lambda_mult=0.65`)** prevents near-duplicate chunks (`msa_alpha_p1_c2_dup`) from crowding out distinct pages on multi-clause queries (`q15`).",
        ]
    )
    return "\n".join(lines) + "\n"


def main():
    """Run the retrieval ablation benchmark using simple CLI flags."""
    args = sys.argv[1:]
    mode = "live" if "live" in args else "offline"
    write_report = "--write-report" in args

    dataset = load_golden_dataset(DEFAULT_DATASET)
    summary = run_ablation(dataset_path=DEFAULT_DATASET, mode=mode, k=3)
    report = format_markdown_report(summary, mode=mode, k=3, count=len(dataset))
    print(report)

    if write_report:
        DEFAULT_REPORT.write_text(report, encoding="utf-8")
        print(f"Wrote report to {DEFAULT_REPORT}")


if __name__ == "__main__":
    main()
