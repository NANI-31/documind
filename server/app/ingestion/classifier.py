from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from app.core.constants import DocType

SEED_SAMPLES = [
    ("Master Services Agreement indemnification limitation of liability governing law termination notice", DocType.CONTRACT.value),
    ("This Non-Disclosure Agreement between Disclosing Party and Receiving Party confidential obligations", DocType.CONTRACT.value),
    ("Lease agreement renewal term arbitration jurisdiction breach remedies covenant", DocType.CONTRACT.value),
    ("Statement of Work deliverables milestones intellectual property assignment warranty", DocType.CONTRACT.value),
    ("Invoice number subtotal tax total amount due net 30 payment terms billing address", DocType.INVOICE.value),
    ("Purchase order vendor bill to remit payment wire transfer unit price quantity line item", DocType.INVOICE.value),
    ("Receipt invoice date due date balance payable VAT GST breakdown", DocType.INVOICE.value),
    ("Employee handbook code of conduct privacy policy security compliance GDPR data retention", DocType.POLICY.value),
    ("Acceptable use policy password rotation incident response access control standard operating procedure", DocType.POLICY.value),
    ("Leave policy reimbursement guidelines whistleblower protection compliance rules", DocType.POLICY.value),
    ("Quarterly financial report executive summary revenue growth KPI analysis findings recommendations", DocType.REPORT.value),
    ("Annual audit report benchmark evaluation methodology conclusions performance metrics", DocType.REPORT.value),
    ("Market research assessment operational summary risk overview outlook", DocType.REPORT.value),
]

_classifier_pipeline = None


def _get_classifier_pipeline():
    """Train and cache the TF-IDF + LogisticRegression document classifier."""
    global _classifier_pipeline
    if _classifier_pipeline is None:
        texts = [text for text, _ in SEED_SAMPLES]
        labels = [label for _, label in SEED_SAMPLES]
        pipeline = Pipeline(
            [
                ("tfidf", TfidfVectorizer(ngram_range=(1, 2), stop_words="english")),
                ("clf", LogisticRegression(max_iter=500)),
            ]
        )
        pipeline.fit(texts, labels)
        _classifier_pipeline = pipeline
    return _classifier_pipeline


def classify_document_text(text: str, filename: str = "") -> DocType:
    """Predict the document category from filename and leading page text."""
    sample = f"{filename} {text[:4000]}".strip()
    if not sample:
        return DocType.OTHER

    pipeline = _get_classifier_pipeline()
    probs = pipeline.predict_proba([sample])[0]
    classes = pipeline.classes_
    best_idx = int(probs.argmax())
    best_prob = float(probs[best_idx])
    predicted = str(classes[best_idx])

    if best_prob < 0.30:
        return DocType.OTHER

    return DocType(predicted)
