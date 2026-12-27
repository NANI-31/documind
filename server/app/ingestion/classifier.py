import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from app.core.constants import (
    DOC_TYPE_CONTRACT,
    DOC_TYPE_INVOICE,
    DOC_TYPE_OTHER,
    DOC_TYPE_POLICY,
    DOC_TYPE_REPORT,
)

CATEGORY_KEYWORDS = {
    DOC_TYPE_CONTRACT: [
        "agreement",
        "msa",
        "nda",
        "indemnification",
        "liability",
        "governing law",
        "termination",
        "arbitration",
        "confidential",
        "warranty",
    ],
    DOC_TYPE_INVOICE: [
        "invoice",
        "subtotal",
        "tax",
        "amount due",
        "net 30",
        "purchase order",
        "remit",
        "billing",
        "receipt",
        "payable",
    ],
    DOC_TYPE_POLICY: [
        "policy",
        "handbook",
        "code of conduct",
        "privacy",
        "compliance",
        "gdpr",
        "retention",
        "password",
        "access control",
        "procedure",
    ],
    DOC_TYPE_REPORT: [
        "report",
        "executive summary",
        "revenue",
        "kpi",
        "audit",
        "benchmark",
        "findings",
        "methodology",
        "metrics",
        "outlook",
    ],
}

SEED_SAMPLES = [
    ("Master Services Agreement indemnification limitation of liability governing law termination notice", DOC_TYPE_CONTRACT),
    ("Non-Disclosure Agreement between Disclosing Party and Receiving Party confidential warranty", DOC_TYPE_CONTRACT),
    ("Lease agreement renewal term arbitration jurisdiction breach warranty", DOC_TYPE_CONTRACT),
    ("Invoice number subtotal tax total amount due net 30 payment billing address", DOC_TYPE_INVOICE),
    ("Purchase order vendor remit payment unit price invoice payable", DOC_TYPE_INVOICE),
    ("Receipt invoice date due date balance payable tax", DOC_TYPE_INVOICE),
    ("Employee handbook code of conduct privacy policy compliance gdpr data retention", DOC_TYPE_POLICY),
    ("Acceptable use policy password rotation access control compliance procedure", DOC_TYPE_POLICY),
    ("Leave policy reimbursement guidelines compliance rules procedure", DOC_TYPE_POLICY),
    ("Quarterly financial report executive summary revenue kpi findings metrics", DOC_TYPE_REPORT),
    ("Annual audit report benchmark methodology findings metrics outlook", DOC_TYPE_REPORT),
    ("Market research report executive summary outlook findings", DOC_TYPE_REPORT),
]

_classifier_pipeline = None


def _extract_keyword_features(text: str) -> list[int]:
    """Count domain keywords per document category to build numeric ML features."""
    lowered = text.lower()
    features = []
    for doc_type in (DOC_TYPE_CONTRACT, DOC_TYPE_INVOICE, DOC_TYPE_POLICY, DOC_TYPE_REPORT):
        score = sum(1 for kw in CATEGORY_KEYWORDS[doc_type] if kw in lowered)
        features.append(score)
    return features


def _get_classifier_pipeline() -> Pipeline:
    """Fit and cache a StandardScaler + LogisticRegression classifier pipeline."""
    global _classifier_pipeline
    if _classifier_pipeline is None:
        X = np.array([_extract_keyword_features(text) for text, _ in SEED_SAMPLES])
        y = [label for _, label in SEED_SAMPLES]
        pipeline = Pipeline(
            steps=[
                ("scaler", StandardScaler()),
                ("clf", LogisticRegression(max_iter=500)),
            ]
        )
        pipeline.fit(X, y)
        _classifier_pipeline = pipeline
    return _classifier_pipeline


def classify_document_text(text: str, filename: str = "") -> str:
    """Predict the document category from filename and leading page text."""
    sample = f"{filename} {text[:4000]}".strip()
    if not sample:
        return DOC_TYPE_OTHER

    features = np.array([_extract_keyword_features(sample)])
    if int(features.sum()) == 0:
        return DOC_TYPE_OTHER

    pipeline = _get_classifier_pipeline()
    probs = pipeline.predict_proba(features)[0]
    classes = pipeline.classes_
    best_idx = int(probs.argmax())
    best_prob = float(probs[best_idx])

    if best_prob < 0.35:
        return DOC_TYPE_OTHER

    return str(classes[best_idx])
