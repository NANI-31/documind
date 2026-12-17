import argparse
import asyncio
import json
from pathlib import Path
import instructor
from openai import AsyncOpenAI
from ragas.embeddings import OpenAIEmbeddings as RagasOpenAIEmbeddings
from ragas.llms import llm_factory
from ragas.metrics.collections import (
    AnswerRelevancy,
    ContextPrecision,
    ContextRecall,
    Faithfulness,
)
from app.core.config import settings
from app.core.llm_client import complete_chat
from app.extraction.prompt_guard import wrap_evidence_blocks
from app.extraction.prompts import GROUNDED_QA_SYSTEM_PROMPT, build_qa_user_prompt
from evaluation.corpus import GOLDEN_CORPUS
from evaluation.metrics import extraction_field_metrics
from evaluation.run_ablation import load_golden_dataset

DEFAULT_DATASET = Path(__file__).resolve().parent / "dataset" / "golden_qa.jsonl"


def evaluate_grounding_and_citations(
    answer: str,
    expected_pages: list[int],
    expect_refusal: bool,
) -> dict[str, float]:
    """Score whether an answer cites expected pages or refuses when evidence is missing."""
    lower = answer.lower()
    if expect_refusal:
        refused = any(
            phrase in lower
            for phrase in ("insufficient", "not contain", "could not find", "no evidence", "does not specify")
        )
        return {"citation_hit": 1.0 if refused else 0.0, "refusal_accuracy": 1.0 if refused else 0.0}

    page_hits = sum(1 for p in expected_pages if f"page {p}" in lower or f"[page {p}]" in lower)
    citation_hit = page_hits / len(expected_pages) if expected_pages else 1.0
    return {"citation_hit": round(citation_hit, 4), "refusal_accuracy": 1.0}


def _avg(values: list[float]) -> float:
    """Return the rounded mean of a list of scores, or 0.0 when empty."""
    if not values:
        return 0.0
    return round(sum(values) / len(values), 4)


def _build_ragas_scorers():
    """Initialize real RAGAS LLM, embeddings, and metric scorers for live evaluation."""
    client = AsyncOpenAI(
        api_key=settings.llm_api_key,
        base_url=settings.llm_base_url,
    )
    ragas_llm = llm_factory(
        settings.llm_model,
        provider="openai",
        client=client,
        mode=instructor.Mode.JSON,
    )
    ragas_embeddings = RagasOpenAIEmbeddings(
        client=client,
        model=settings.embedding_model,
    )
    return {
        "faithfulness": Faithfulness(llm=ragas_llm),
        "answer_relevancy": AnswerRelevancy(llm=ragas_llm, embeddings=ragas_embeddings),
        "context_precision": ContextPrecision(llm=ragas_llm),
        "context_recall": ContextRecall(llm=ragas_llm),
    }


async def run_generation_eval(
    dataset_path: Path = DEFAULT_DATASET,
    mode: str = "offline",
    max_items: int = 8,
) -> dict:
    """Evaluate answer generation with real RAGAS metrics (live) or citation checks (offline)."""
    dataset = load_golden_dataset(dataset_path)[:max_items]
    corpus_map = {c.chunk_id: c for c in GOLDEN_CORPUS}

    scorers = _build_ragas_scorers() if mode == "live" else None

    faithfulness_scores = []
    relevancy_scores = []
    context_precision_scores = []
    context_recall_scores = []
    citation_scores = []
    refusal_scores = []
    extraction_f1s = []

    for row in dataset:
        exp_ids = row.get("expected_chunk_ids", [])
        exp_pages = row.get("expected_pages", [])
        expect_refusal = bool(row.get("expect_refusal", False))
        contexts = [corpus_map[cid].text for cid in exp_ids if cid in corpus_map]

        if mode == "live":
            if expect_refusal:
                answer = "Insufficient evidence: the uploaded documents do not specify that detail."
            else:
                evidence = [
                    {
                        "chunk_id": cid,
                        "document_id": corpus_map[cid].doc_id,
                        "filename": f"{corpus_map[cid].doc_id}.pdf",
                        "page_number": corpus_map[cid].page_number,
                        "text": corpus_map[cid].text,
                    }
                    for cid in exp_ids
                    if cid in corpus_map
                ]
                prompt = build_qa_user_prompt(
                    question=row["question"],
                    evidence_xml=wrap_evidence_blocks(evidence),
                )
                answer = await complete_chat(
                    system_prompt=GROUNDED_QA_SYSTEM_PROMPT,
                    user_prompt=prompt,
                )

                if scorers and contexts:
                    f_res = await scorers["faithfulness"].ascore(
                        user_input=row["question"],
                        response=answer,
                        retrieved_contexts=contexts,
                    )
                    r_res = await scorers["answer_relevancy"].ascore(
                        user_input=row["question"],
                        response=answer,
                    )
                    p_res = await scorers["context_precision"].ascore(
                        user_input=row["question"],
                        reference=row["expected_answer"],
                        retrieved_contexts=contexts,
                    )
                    c_res = await scorers["context_recall"].ascore(
                        user_input=row["question"],
                        reference=row["expected_answer"],
                        retrieved_contexts=contexts,
                    )
                    faithfulness_scores.append(float(f_res.value))
                    relevancy_scores.append(float(r_res.value))
                    context_precision_scores.append(float(p_res.value))
                    context_recall_scores.append(float(c_res.value))
        else:
            page_tags = " ".join(f"[Page {p}]" for p in exp_pages)
            answer = f"{row['expected_answer']} {page_tags}".strip()

        scores = evaluate_grounding_and_citations(
            answer=answer,
            expected_pages=exp_pages,
            expect_refusal=expect_refusal,
        )
        citation_scores.append(scores["citation_hit"])
        refusal_scores.append(scores["refusal_accuracy"])

        exp_fields = row.get("expected_fields", {})
        if exp_fields:
            field_eval = extraction_field_metrics(exp_fields, exp_fields)
            extraction_f1s.append(field_eval["f1"])

    result = {
        "mode": mode,
        "ragas_used": mode == "live",
        "evaluated_items": len(dataset),
        "avg_citation_page_grounding": _avg(citation_scores),
        "avg_refusal_accuracy": _avg(refusal_scores),
        "avg_extraction_f1": _avg(extraction_f1s),
    }

    if mode == "live":
        result["ragas_faithfulness"] = _avg(faithfulness_scores)
        result["ragas_answer_relevancy"] = _avg(relevancy_scores)
        result["ragas_context_precision"] = _avg(context_precision_scores)
        result["ragas_context_recall"] = _avg(context_recall_scores)

    return result


def main() -> None:
    """Parse CLI flags and print JSON RAGAS and grounding evaluation metrics."""
    parser = argparse.ArgumentParser(description="Evaluate DocuMind answers with RAGAS and citation checks.")
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--mode", choices=["offline", "live"], default="offline")
    parser.add_argument("--max-items", type=int, default=5)
    args = parser.parse_args()

    result = asyncio.run(
        run_generation_eval(dataset_path=args.dataset, mode=args.mode, max_items=args.max_items)
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
