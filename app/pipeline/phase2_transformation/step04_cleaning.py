"""
Step 04: Cleaning

Phase 2: TRANSFORMATION
What: Remove noise — repeated headers/footers, page numbers, watermarks, excessive whitespace, broken Unicode.
Why:  Noise dilutes embedding quality. Repeated "Page X of Y" wastes embedding model capacity.
"""

import re
import unicodedata
from app.pipeline.base import PipelineStep, PipelineContext
from app.core.logging import get_logger

logger = get_logger(__name__)


class Cleaning(PipelineStep):
    """Removes noise and normalizes whitespace from raw extracted text."""

    def __init__(self):
        super().__init__()
        self.phase = "transformation"

    async def process(self, context: PipelineContext) -> PipelineContext:
        if context.get("is_duplicate"):
            return context

        raw_text = context.get("raw_text", "")
        if not raw_text:
            raise ValueError("No raw_text available for cleaning.")

        original_length = len(raw_text)
        text = raw_text

        # 1. Fix broken Unicode (replace surrogates, normalize to NFC)
        text = unicodedata.normalize("NFC", text)

        # 2. Remove common page markers: "Page X of Y", "- X -", etc.
        text = re.sub(r"(?i)page\s+\d+\s*(of\s+\d+)?", "", text)
        text = re.sub(r"^\s*-\s*\d+\s*-\s*$", "", text, flags=re.MULTILINE)

        # 3. Remove repeated header/footer patterns
        # Detect lines that repeat 3+ times across the document (likely headers/footers)
        lines = text.split("\n")
        line_counts = {}
        for line in lines:
            stripped = line.strip()
            if stripped and len(stripped) > 3:
                line_counts[stripped] = line_counts.get(stripped, 0) + 1

        repeated_lines = {line for line, count in line_counts.items() if count >= 3}
        if repeated_lines:
            lines = [line for line in lines if line.strip() not in repeated_lines]
            text = "\n".join(lines)
            logger.debug("removed_repeated_lines", count=len(repeated_lines))

        # 4. Remove watermark-like patterns (ALL CAPS repeated text)
        text = re.sub(r"\b(CONFIDENTIAL|DRAFT|DO NOT DISTRIBUTE)\b", "", text, flags=re.IGNORECASE)

        # 5. Collapse excessive whitespace
        text = re.sub(r"\n{3,}", "\n\n", text)  # Max 2 consecutive newlines
        text = re.sub(r"[ \t]{2,}", " ", text)   # Collapse multiple spaces/tabs
        text = re.sub(r"^\s+$", "", text, flags=re.MULTILINE)  # Remove whitespace-only lines

        # 6. Strip leading/trailing whitespace
        text = text.strip()

        context["cleaned_text"] = text

        logger.info(
            "cleaning_complete",
            original_chars=original_length,
            cleaned_chars=len(text),
            removed_chars=original_length - len(text)
        )

        return context
