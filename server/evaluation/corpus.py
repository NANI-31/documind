from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class GoldenChunk:
    chunk_id: str
    organization_id: str
    doc_id: str
    doc_type: str
    page_number: int
    text: str


GOLDEN_CORPUS: list[GoldenChunk] = [
    GoldenChunk(
        chunk_id="msa_alpha_p1_c1",
        organization_id="org_alpha",
        doc_id="msa_alpha",
        doc_type="contract",
        page_number=1,
        text=(
            "MASTER SERVICES AGREEMENT (MSA-2026-041). Effective Date: January 15, 2026. "
            "Parties: Acme Cloud Systems Inc. (Provider) and Meridian Legal Tech Pvt. Ltd. (Client). "
            "Section 1 Scope and SLA: Provider guarantees 99.9% monthly platform uptime outside scheduled "
            "maintenance windows. Scheduled maintenance shall not exceed 4 hours per calendar month and "
            "requires 72 hours prior notice."
        ),
    ),
    GoldenChunk(
        chunk_id="msa_alpha_p1_c2",
        organization_id="org_alpha",
        doc_id="msa_alpha",
        doc_type="contract",
        page_number=1,
        text=(
            "Section 2 Term and Termination Notice: Initial term of 24 months renewing automatically for "
            "successive 12-month periods unless written notice is delivered. Either Party may terminate "
            "this Agreement for convenience upon 45 days prior written notice. Immediate termination applies "
            "for uncured material breach after a 15-day cure period."
        ),
    ),
    GoldenChunk(
        chunk_id="msa_alpha_p1_c2_dup",
        organization_id="org_alpha",
        doc_id="msa_alpha",
        doc_type="contract",
        page_number=1,
        text=(
            "Summary Addendum to Section 2 Termination Notice: Written termination notice must be delivered "
            "45 days in advance for convenience termination, while material breach requires a 15-day cure period."
        ),
    ),
    GoldenChunk(
        chunk_id="msa_alpha_p2_c1",
        organization_id="org_alpha",
        doc_id="msa_alpha",
        doc_type="contract",
        page_number=2,
        text=(
            "Section 3 Fees, Invoicing, and Payment Terms: Client shall pay an annual platform subscription "
            "fee of $48,000 USD billed quarterly in advance. All undisputed invoices are due within Net 30 "
            "calendar days. Overdue undisputed balances accrue interest at 1.5% per month."
        ),
    ),
    GoldenChunk(
        chunk_id="msa_alpha_p2_c2",
        organization_id="org_alpha",
        doc_id="msa_alpha",
        doc_type="contract",
        page_number=2,
        text=(
            "Section 4 Confidentiality and Data Isolation: Provider enforces strict logical tenant isolation "
            "(organizationId filtering) across all databases, cloud object storage prefixes, and vector search "
            "indexes. Client uploaded documents shall never be used to train public or third-party foundation "
            "models without explicit written consent."
        ),
    ),
    GoldenChunk(
        chunk_id="msa_alpha_p3_c1",
        organization_id="org_alpha",
        doc_id="msa_alpha",
        doc_type="contract",
        page_number=3,
        text=(
            "Section 5 Limitation of Liability and Indemnification: Aggregate liability shall not exceed "
            "$250,000 USD or 12 months of fees paid. Neither Party shall be liable for indirect, incidental, "
            "special, or consequential damages. Provider shall indemnify Client against third-party intellectual "
            "property infringement claims arising from authorized use of DocuMind."
        ),
    ),
    GoldenChunk(
        chunk_id="msa_alpha_p3_c2",
        organization_id="org_alpha",
        doc_id="msa_alpha",
        doc_type="contract",
        page_number=3,
        text=(
            "Section 6 Governing Law and Dispute Resolution: Governed by the laws of the State of Delaware, "
            "United States. Unresolved disputes after 30 days of executive escalation shall be resolved by "
            "binding arbitration in Wilmington, Delaware."
        ),
    ),
    GoldenChunk(
        chunk_id="inv_alpha_p1_c1",
        organization_id="org_alpha",
        doc_id="inv_alpha",
        doc_type="invoice",
        page_number=1,
        text=(
            "INVOICE INV-2026-884. Bill To: Meridian Legal Tech Pvt. Ltd. Due Date: February 14, 2026 (Net 30). "
            "Line Item: Q1 DocuMind Enterprise Platform Subscription Subtotal $12,000 USD. State Tax (8%): $960 USD. "
            "Total Amount Due: $12,960 USD."
        ),
    ),
    GoldenChunk(
        chunk_id="sec_alpha_p1_c1",
        organization_id="org_alpha",
        doc_id="sec_alpha",
        doc_type="policy",
        page_number=1,
        text=(
            "Information Security Policy: All stored tenant artifacts in Cloudflare R2 and MongoDB Atlas use "
            "AES-256 encryption at rest and TLS 1.3 in transit."
        ),
    ),
    GoldenChunk(
        chunk_id="sec_alpha_p1_c2",
        organization_id="org_alpha",
        doc_id="sec_alpha",
        doc_type="policy",
        page_number=1,
        text=(
            "Access Control & Incident Response: JWT access secrets and API keys must rotate every 90 days. "
            "Critical security incidents must be reported to the compliance lead within 24 hours of detection. "
            "Immutable audit logs are retained for at least 365 days."
        ),
    ),
    GoldenChunk(
        chunk_id="msa_beta_p1_c1",
        organization_id="org_beta",
        doc_id="msa_beta",
        doc_type="contract",
        page_number=1,
        text=(
            "Beta Health Enterprise Agreement: Termination requires 90 days prior written notice. "
            "Aggregate limitation of liability cap is $1,000,000 USD, governed by New York State law."
        ),
    ),
]
