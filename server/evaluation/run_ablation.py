import argparse
import asyncio
import json
from pathlib import Path
from typing import Any
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from app.core.embeddings import embed_texts
from app.retrieval.mmr import mmr_rerank
from evaluation.corpus import GOLDEN_CORPUS, GoldenChunk
from evaluation.metrics import ndcg_at_k, page_coverage, precision_at_k, recall_at_k, reciprocal_rank

DEFAULT_DATASET = Path(__file__).resolve().parent / "dataset" / "golden_qa.jsonl"
DEFAULT_REPORT = Path(__file__).resolve().parents[2] / "docs" / "evaluation.md"
REFUSAL_THRESHOLD = 0.05


def load_golden_dataset(path: Path = DEFAULT_DATASET) -> list[dict[str, Any]]:
    """Read the JSONL golden Q&A benchmark dataset from disk."""
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            cleaned = line.strip()
            if cleaned:
                rows.append(json.loads(cleaned))
    return rows


def _cosine(a: list[float], b: list[float]) -> float:
    """Compute cosine similarity between two dense or TF-IDF vectors."""
    va = np.asarray(a, dtype=np.float32)
    vb = np.asarray(b, dtype=np.float32)
    denom = float(np.linalg.norm(va) * np.linalg.norm(vb))
    return float(np.dot(va, vb) / denom) if denom > 0.0 else 0.0


async def _encode_corpus_and_queries(
    corpus: list[GoldenChunk],
    questions: list[str],
    mode: str,
) -> tuple[dict[str, list[float]], list[list[float]]]:
    """Vectorize corpus chunks and questions using live embeddings or offline TF-IDF."""
    if mode == "live":
        corpus_vecs = await embed_texts([c.text for c in corpus])
        query_vecs = await embed_texts(questions)
        return ({c.chunk_id: v for c, v in zip(corpus, corpus_vecs)}, query_vecs)

    vectorizer = TfidfVectorizer(ngram_range=(1, 2), stop_words="english")
    matrix = vectorizer.fit_transform([c.text for c in corpus] + questions).toarray().astype(np.float32)
    corpus_vecs = matrix[: len(corpus)]
    query_vecs = matrix[len(corpus) :]
    return (
        {c.chunk_id: corpus_vecs[i].tolist() for i, c in enumerate(corpus)},
        [query_vecs[i].tolist() for i in range(len(questions))],
    )


def _rank_candidates(
    *,
    query_vec: list[float],
    corpus: list[GoldenChunk],
    corpus_vectors: dict[str, list[float]],
    organization_id: str | None = None,
    doc_type: str | None = None,
    limit: int = 10,
) -> list[dict]:
    """Score and rank corpus chunks with optional tenant and doc-type pre-filters."""
    hits = []
    for chunk in corpus:
        if organization_id and chunk.organization_id != organization_id:
            continue
        if doc_type and chunk.doc_type != doc_type:
            continue
        vec = corpus_vectors[chunk.chunk_id]
        score = _cosine(query_vec, vec)
        hits.append(
            {
                "chunk_id": chunk.chunk_id,
                "document_id": chunk.doc_id,
                "chunk_index": 0,
                "page_number": chunk.page_number,
                "section_heading": None,
                "text": chunk.text,
                "score": score,
                "embedding": vec,
            }
        )
    hits.sort(key=lambda item: item["score"], reverse=True)
    return hits[:limit]


async def run_ablation(
    *,
    dataset_path: Path = DEFAULT_DATASET,
    mode: str = "offline",
    k: int = 3,
    lambda_mult: float = 0.65,
) -> dict[str, dict[str, float]]:
    """Run baseline, metadata-filtered, and MMR retrieval benchmarks across the golden set."""
    dataset = load_golden_dataset(dataset_path)
    questions = [row["question"] for row in dataset]
    corpus_vectors, query_vectors = await _encode_corpus_and_queries(GOLDEN_CORPUS, questions, mode)
    threshold = 0.30 if mode == "live" else REFUSAL_THRESHOLD

    strategies: dict[str, list[dict[str, float]]] = {
        "baseline_unfiltered": [],
        "metadata_filtered": [],
        "metadata_filtered_mmr": [],
    }

    for row, q_vec in zip(dataset, query_vectors):
        exp_ids: list[str] = row.get("expected_chunk_ids", [])
        exp_pages: list[int] = row.get("expected_pages", [])

        # 1. Baseline: global search across all tenants/doc_types without gating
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
                "recall": recall_at_k(base_ids, exp_ids, k),
                "precision": precision_at_k(base_ids, exp_ids, k),
                "mrr": reciprocal_rank(base_ids, exp_ids),
                "ndcg": ndcg_at_k(base_ids, exp_ids, k),
                "page_cov": page_coverage(base_pages, exp_pages),
            }
        )

        # 2. Tenant + docType metadata pre-filter + score threshold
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
                "recall": recall_at_k(filt_ids, exp_ids, k),
                "precision": precision_at_k(filt_ids, exp_ids, k),
                "mrr": reciprocal_rank(filt_ids, exp_ids),
                "ndcg": ndcg_at_k(filt_ids, exp_ids, k),
                "page_cov": page_coverage(filt_pages, exp_pages),
            }
        )

        # 3. Tenant + docType metadata pre-filter + MMR diversity re-ranking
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
                "recall": recall_at_k(mmr_ids, exp_ids, k),
                "precision": precision_at_k(mmr_ids, exp_ids, k),
                "mrr": reciprocal_rank(mmr_ids, exp_ids),
                "ndcg": ndcg_at_k(mmr_ids, exp_ids, k),
                "page_cov": page_coverage(mmr_pages, exp_pages),
            }
        )

    summary: dict[str, dict[str, float]] = {}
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


def format_markdown_report(summary: dict[str, dict[str, float]], *, mode: str, k: int, count: int) -> str:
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


def main() -> None:
    """Parse CLI arguments, run the retrieval ablation, and optionally write docs/evaluation.md."""
    parser = argparse.ArgumentParser(description="Run DocuMind retrieval ablation benchmark.")
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--mode", choices=["offline", "live"], default="offline")
    parser.add_argument("--k", type=int, default=3)
    parser.add_argument("--write-report", action="store_true")
    args = parser.parse_args()

    dataset = load_golden_dataset(args.dataset)
    summary = asyncio.run(run_ablation(dataset_path=args.dataset, mode=args.mode, k=args.k))
    report = format_markdown_report(summary, mode=args.mode, k=args.k, count=len(dataset))
    print(report)

    if args.write_report:
        DEFAULT_REPORT.write_text(report, encoding="utf-8")
        print(f"Wrote report to {DEFAULT_REPORT}")


if __name__ == "__main__":
    main()
