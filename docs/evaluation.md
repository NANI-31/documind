# DocuMind Evaluation Report

## 1. Retrieval Ablation Benchmark (`20` Q&A Pairs)

Retrieval ablation benchmark over **20 golden enterprise Q&A pairs** (`mode=live`, `k=3`).

| Retrieval Strategy | Recall@K | Precision@K | MRR | nDCG@K | Page Coverage |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Baseline Unfiltered Global Search** | 0.9000 | 0.3333 | 0.8250 | 0.8478 | 0.9250 |
| **Tenant + DocType Metadata Pre-Filter** | 0.9667 | 0.6500 | 0.9167 | 0.9248 | 0.9750 |
| **Metadata Pre-Filter + MMR (`lambda=0.65`)** | 0.9667 | 0.6500 | 0.9000 | 0.9117 | 1.0000 |

### Retrieval Takeaways
- **Tenant + DocType Pre-Filtering** eliminates cross-tenant distractors (`org_beta`) and improves precision and thresholded refusal accuracy (`q16`).
- **MMR Re-Ranking (`lambda_mult=0.65`)** prevents near-duplicate chunks (`msa_alpha_p1_c2_dup`) from crowding out distinct pages on multi-clause queries (`q15`).

---

## 2. Live RAGAS Generation & Grounding Benchmark (`20` Q&A Pairs)

Full 20-item live evaluation (`python -m evaluation.run_ragas live 20`, `evaluated_items = 20`: `19` grounded Q&A items scored via `ragas.evaluate` + `1` out-of-scope refusal item `q16`).

| Evaluation Metric | Live Score (`n=20`) | Scope / Notes |
| :--- | :---: | :--- |
| **RAGAS Faithfulness** | `0.9069` | Groundedness of generated claims against retrieved `<document_evidence>` chunks |
| **RAGAS Answer Relevancy** | `0.8537` | Semantic alignment between generated answer and user question |
| **RAGAS Context Precision** | `0.8421` | Ranking precision of expected evidence within retrieved context |
| **RAGAS Context Recall** | `1.0000` | Ground-truth fact coverage in retrieved context |
| **Citation Page Grounding** | `1.0000` | Exact `[Page N]` inline citation match against source pages |
| **Refusal Accuracy (`q16`)** | `1.0000` | Deterministic refusal when no document evidence matches |
| **Structured Extraction F1** | `1.0000` | Key-value schema alignment on structured `expected_fields` |
