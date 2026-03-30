"""
Step 05: Normalization

Phase 2: TRANSFORMATION
What: Standardize encoding, collapse synonyms/abbreviations, normalize dates and medical terms.
Why:  Prevents concept fragmentation — "Dr." and "Doctor" should not get distant embeddings.
"""

import re
from app.pipeline.base import PipelineStep, PipelineContext
from app.core.logging import get_logger

logger = get_logger(__name__)

# Medical abbreviation expansion dictionary
MEDICAL_ABBREVIATIONS = {
    r"\bDr\.": "Doctor",
    r"\bpt\b": "patient",
    r"\bpts\b": "patients",
    r"\bRx\b": "prescription",
    r"\bDx\b": "diagnosis",
    r"\bTx\b": "treatment",
    r"\bHx\b": "history",
    r"\bSx\b": "symptoms",
    r"\bBP\b": "blood pressure",
    r"\bHR\b": "heart rate",
    r"\bBMI\b": "body mass index",
    r"\bPRN\b": "as needed",
    r"\bBID\b": "twice daily",
    r"\bTID\b": "three times daily",
    r"\bQID\b": "four times daily",
    r"\bQD\b": "once daily",
    r"\bPO\b": "by mouth",
    r"\bIM\b": "intramuscular",
    r"\bIV\b": "intravenous",
    r"\bmg\b": "milligrams",
    r"\bml\b": "millilitres",
    r"\bkg\b": "kilograms",
}

# Date normalization patterns
DATE_PATTERNS = [
    # DD/MM/YYYY -> YYYY-MM-DD
    (r"(\d{1,2})/(\d{1,2})/(\d{4})", r"\3-\2-\1"),
    # DD-MM-YYYY -> YYYY-MM-DD
    (r"(\d{1,2})-(\d{1,2})-(\d{4})", r"\3-\2-\1"),
]


class Normalization(PipelineStep):
    """Standardizes text encoding, expands abbreviations, normalizes dates."""

    def __init__(self):
        super().__init__()
        self.phase = "transformation"

    async def process(self, context: PipelineContext) -> PipelineContext:
        if context.get("is_duplicate"):
            return context

        text = context.get("cleaned_text", "")
        if not text:
            raise ValueError("No cleaned_text available for normalization.")

        expansions_count = 0

        # 1. Expand medical abbreviations
        for pattern, expansion in MEDICAL_ABBREVIATIONS.items():
            text, count = re.subn(pattern, expansion, text)
            expansions_count += count

        # 2. Normalize date formats
        for pattern, replacement in DATE_PATTERNS:
            text, count = re.subn(pattern, replacement, text)
            expansions_count += count

        # 3. Normalize bullet point characters to standard "-"
        text = re.sub(r"[•●◦▪▸►]", "-", text)

        # 4. Normalize quotation marks
        text = re.sub(r"[""''„]", '"', text)
        text = re.sub(r"['']", "'", text)

        # 5. Normalize dashes — all em/en dashes to standard hyphens in non-prose context
        text = re.sub(r"[–—]", "-", text)

        context["normalized_text"] = text

        logger.info(
            "normalization_complete",
            expansions_applied=expansions_count,
            chars=len(text)
        )

        return context
