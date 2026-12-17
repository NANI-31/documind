# DocuMind Evaluation Report

Retrieval ablation benchmark over **20 golden enterprise Q&A pairs** (`mode=live`, `k=3`).

| Retrieval Strategy | Recall@K | Precision@K | MRR | nDCG@K | Page Coverage |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Baseline Unfiltered Global Search** | 0.9000 | 0.3333 | 0.8250 | 0.8478 | 0.9250 |
| **Tenant + DocType Metadata Pre-Filter** | 0.9667 | 0.6500 | 0.9167 | 0.9248 | 0.9750 |
| **Metadata Pre-Filter + MMR (`lambda=0.65`)** | 0.9667 | 0.6500 | 0.9000 | 0.9117 | 1.0000 |

## Key Takeaways
- **Tenant + DocType Pre-Filtering** eliminates cross-tenant distractors (`org_beta`) and improves precision and thresholded refusal accuracy (`q16`).
- **MMR Re-Ranking (`lambda_mult=0.65`)** prevents near-duplicate chunks (`msa_alpha_p1_c2_dup`) from crowding out distinct pages on multi-clause queries (`q15`).
