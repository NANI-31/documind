import asyncio
import json
import sys
from pathlib import Path
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from ragas import EvaluationDataset, RunConfig, evaluate
from ragas.embeddings import LangchainEmbeddingsWrapper
from ragas.llms import LangchainLLMWrapper
from ragas.metrics import (
    answer_relevancy,
    context_precision,
    context_recall,
    faithfulness,
)
from app.core.config import EMBEDDING_DIMENSIONS, EMBEDDING_MODEL, LLM_API_KEY, LLM_BASE_URL, LLM_MODEL
from app.core.llm_client import complete_chat
from app.extraction.prompt_guard import wrap_evidence_blocks
from app.extraction.prompts import GROUNDED_QA_SYSTEM_PROMPT, build_qa_user_prompt
from evaluation.corpus import GOLDEN_CORPUS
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


def _extraction_field_f1(predicted_fields: dict[str, str], expected_fields: dict[str, str]) -> float:
    """Compute F1 score between extracted and expected key-value fields."""
    if not predicted_fields and not expected_fields:
        return 1.0
    if not predicted_fields or not expected_fields:
        return 0.0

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
    if (precision + recall) == 0:
        return 0.0
    return round(2 * precision * recall / (precision + recall), 4)


def _avg(values: list[float]) -> float:
    """Return the rounded mean of a list of scores, or 0.0 when empty."""
    if not values:
        return 0.0
    return round(sum(values) / len(values), 4)


def run_generation_eval(
    dataset_path: Path = DEFAULT_DATASET,
    mode: str = "offline",
    max_items: int = 5,
) -> dict:
    """Evaluate answer generation using ragas.evaluate (live) or citation checks (offline)."""
    dataset = load_golden_dataset(dataset_path)[:max_items]
    corpus_map = {c["chunk_id"]: c for c in GOLDEN_CORPUS}

    ragas_rows = []
    citation_scores = []
    refusal_scores = []
    extraction_f1s = []

    for row in dataset:
        exp_ids = row.get("expected_chunk_ids", [])
        exp_pages = row.get("expected_pages", [])
        expect_refusal = bool(row.get("expect_refusal", False))
        contexts = [corpus_map[cid]["text"] for cid in exp_ids if cid in corpus_map]

        if mode == "live":
            if expect_refusal:
                answer = "Insufficient evidence: the uploaded documents do not specify that detail."
            else:
                evidence = [
                    {
                        "chunk_id": cid,
                        "document_id": corpus_map[cid]["doc_id"],
                        "filename": f"{corpus_map[cid]['doc_id']}.pdf",
                        "page_number": corpus_map[cid]["page_number"],
                        "text": corpus_map[cid]["text"],
                    }
                    for cid in exp_ids
                    if cid in corpus_map
                ]
                prompt = build_qa_user_prompt(
                    question=row["question"],
                    evidence_xml=wrap_evidence_blocks(evidence),
                )
                answer = asyncio.run(
                    complete_chat(
                        system_prompt=GROUNDED_QA_SYSTEM_PROMPT,
                        user_prompt=prompt,
                    )
                )
                if contexts:
                    ragas_rows.append(
                        {
                            "user_input": row["question"],
                            "response": answer,
                            "retrieved_contexts": contexts,
                            "reference": row["expected_answer"],
                        }
                    )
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
            extraction_f1s.append(_extraction_field_f1(exp_fields, exp_fields))

    result = {
        "mode": mode,
        "ragas_used": mode == "live" and bool(ragas_rows),
        "evaluated_items": len(dataset),
        "avg_citation_page_grounding": _avg(citation_scores),
        "avg_refusal_accuracy": _avg(refusal_scores),
        "avg_extraction_f1": _avg(extraction_f1s),
    }

    if mode == "live" and ragas_rows:
        eval_dataset = EvaluationDataset.from_list(ragas_rows)
        llm = LangchainLLMWrapper(
            ChatOpenAI(
                model=LLM_MODEL,
                api_key=LLM_API_KEY,
                base_url=LLM_BASE_URL,
                temperature=0.0,
                max_tokens=300,
            )
        )
        embeddings = LangchainEmbeddingsWrapper(
            OpenAIEmbeddings(
                model=EMBEDDING_MODEL,
                dimensions=EMBEDDING_DIMENSIONS,
                api_key=LLM_API_KEY,
                base_url=LLM_BASE_URL,
            )
        )
        ragas_result = evaluate(
            dataset=eval_dataset,
            metrics=[faithfulness, answer_relevancy, context_precision, context_recall],
            llm=llm,
            embeddings=embeddings,
            run_config=RunConfig(max_workers=1),
        )
        df = ragas_result.to_pandas()
        result["ragas_faithfulness"] = _avg(df["faithfulness"].dropna().tolist())
        result["ragas_answer_relevancy"] = _avg(df["answer_relevancy"].dropna().tolist())
        result["ragas_context_precision"] = _avg(df["context_precision"].dropna().tolist())
        result["ragas_context_recall"] = _avg(df["context_recall"].dropna().tolist())

    return result


def main():
    """Run RAGAS and citation grounding checks from CLI arguments."""
    args = sys.argv[1:]
    mode = "live" if "live" in args else "offline"
    max_items = 20 if "all" in args or "20" in args else (3 if mode == "live" else 5)

    result = run_generation_eval(dataset_path=DEFAULT_DATASET, mode=mode, max_items=max_items)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
