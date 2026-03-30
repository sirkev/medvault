"""
Step 07: Citation Preservation

Phase 2: TRANSFORMATION
What: Extract references, footnotes, and cross-references. Map to exact positions.
Why:  Every compliance claim must be traceable to its source document and exact location.
"""

import re
from typing import List
from app.pipeline.base import PipelineStep, PipelineContext
from app.models.document import DocumentCitation
from app.db.repositories.document_repo import DocumentRepository
from app.core.logging import get_logger

logger = get_logger(__name__)

# Citation patterns
CITATION_PATTERNS = [
    # Numbered references: [1], [2], [12]
    (r"\[(\d+)\]", "numbered_reference"),
    # Footnote markers: *1, *2, †1
    (r"[*†‡](\d+)", "footnote"),
    # Cross-references: "See Section 3.2", "refer to Section 4"
    (r"(?i)(?:see|refer\s+to)\s+section\s+(\d+(?:\.\d+)*)", "cross_reference"),
    # Regulation references: "Regulation 12", "Standard 5.1"
    (r"(?i)(?:regulation|standard|requirement)\s+(\d+(?:\.\d+)*)", "regulation_reference"),
    # CQC-style KLOE references: "KLOE S1", "KLOE E2"
    (r"(?i)KLOE\s+([A-Z]\d+)", "kloe_reference"),
]


class CitationPreservation(PipelineStep):
    """Extracts and preserves citations, footnotes, and regulatory references."""

    def __init__(self, document_repo: DocumentRepository):
        super().__init__()
        self.phase = "transformation"
        self.doc_repo = document_repo

    async def process(self, context: PipelineContext) -> PipelineContext:
        if context.get("is_duplicate"):
            return context

        text = context.get("normalized_text", "")
        document_id = context["document_id"]

        if not text:
            return context

        citations = self._extract_citations(text, document_id)

        if citations:
            self.doc_repo.add_citations(citations)

        context["citations"] = citations

        logger.info(
            "citation_preservation_complete",
            document_id=document_id,
            citations_found=len(citations)
        )

        return context

    def _extract_citations(self, text: str, document_id: str) -> List[DocumentCitation]:
        """Scan text for citation patterns and record their positions."""
        citations = []
        lines = text.split("\n")

        for line_num, line in enumerate(lines, start=1):
            for pattern, citation_type in CITATION_PATTERNS:
                for match in re.finditer(pattern, line):
                    citation_key = f"{citation_type}:{match.group(1)}"
                    citations.append(DocumentCitation(
                        document_id=document_id,
                        citation_key=citation_key,
                        citation_text=match.group(0),
                        line_start=line_num,
                        line_end=line_num,
                    ))

        # Deduplicate by citation_key (keep first occurrence)
        seen = set()
        unique_citations = []
        for c in citations:
            if c.citation_key not in seen:
                seen.add(c.citation_key)
                unique_citations.append(c)

        return unique_citations
