"""
Step 06: Structure Detection

Phase 2: TRANSFORMATION
What: Identify the document's logical structure — headings, sections, paragraphs, tables, lists.
Why:  A CQC framework has sections like "Safe", "Effective", "Caring". Chunking must respect these boundaries.
"""

import re
from typing import List
from app.pipeline.base import PipelineStep, PipelineContext
from app.models.document import DocumentStructure
from app.models.enums import ElementType
from app.db.repositories.document_repo import DocumentRepository
from app.core.logging import get_logger

logger = get_logger(__name__)


class StructureDetection(PipelineStep):
    """Detects headings, paragraphs, lists, and tables in normalized text."""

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
            raise ValueError("No normalized_text available for structure detection.")

        structures = self._detect_structures(text, document_id)

        # Persist to database
        if structures:
            self.doc_repo.add_structures(structures)

        context["structures"] = structures

        # Build a summary for logging
        type_counts = {}
        for s in structures:
            t = s.element_type
            type_counts[t] = type_counts.get(t, 0) + 1

        logger.info(
            "structure_detection_complete",
            document_id=document_id,
            elements_found=len(structures),
            types=type_counts
        )

        return context

    def _detect_structures(self, text: str, document_id: str) -> List[DocumentStructure]:
        """
        Heuristic-based structure detection.
        Identifies headings (ALL CAPS or numbered), lists, and paragraphs.
        """
        structures = []
        lines = text.split("\n")
        position = 0  # Character offset tracker

        current_paragraph_lines = []
        paragraph_start = 0

        for i, line in enumerate(lines):
            stripped = line.strip()
            line_length = len(line) + 1  # +1 for newline

            if not stripped:
                # Flush accumulated paragraph
                if current_paragraph_lines:
                    para_text = "\n".join(current_paragraph_lines)
                    structures.append(DocumentStructure(
                        document_id=document_id,
                        element_type=ElementType.PARAGRAPH,
                        level=0,
                        content=para_text,
                        position_start=paragraph_start,
                        position_end=position
                    ))
                    current_paragraph_lines = []
                position += line_length
                continue

            # --- Detect Headings ---
            heading_level = self._detect_heading(stripped)
            if heading_level:
                # Flush paragraph first
                if current_paragraph_lines:
                    para_text = "\n".join(current_paragraph_lines)
                    structures.append(DocumentStructure(
                        document_id=document_id,
                        element_type=ElementType.PARAGRAPH,
                        level=0,
                        content=para_text,
                        position_start=paragraph_start,
                        position_end=position
                    ))
                    current_paragraph_lines = []

                structures.append(DocumentStructure(
                    document_id=document_id,
                    element_type=ElementType.HEADING,
                    level=heading_level,
                    content=stripped,
                    position_start=position,
                    position_end=position + line_length
                ))
                position += line_length
                continue

            # --- Detect List Items ---
            if self._is_list_item(stripped):
                if current_paragraph_lines:
                    para_text = "\n".join(current_paragraph_lines)
                    structures.append(DocumentStructure(
                        document_id=document_id,
                        element_type=ElementType.PARAGRAPH,
                        level=0,
                        content=para_text,
                        position_start=paragraph_start,
                        position_end=position
                    ))
                    current_paragraph_lines = []

                structures.append(DocumentStructure(
                    document_id=document_id,
                    element_type=ElementType.LIST,
                    level=0,
                    content=stripped,
                    position_start=position,
                    position_end=position + line_length
                ))
                position += line_length
                continue

            # --- Accumulate paragraph lines ---
            if not current_paragraph_lines:
                paragraph_start = position
            current_paragraph_lines.append(stripped)
            position += line_length

        # Flush final paragraph
        if current_paragraph_lines:
            para_text = "\n".join(current_paragraph_lines)
            structures.append(DocumentStructure(
                document_id=document_id,
                element_type=ElementType.PARAGRAPH,
                level=0,
                content=para_text,
                position_start=paragraph_start,
                position_end=position
            ))

        return structures

    def _detect_heading(self, line: str) -> int:
        """Returns heading level (1-3) or 0 if not a heading."""
        # Markdown-style headings
        md_match = re.match(r"^(#{1,6})\s+(.+)", line)
        if md_match:
            return len(md_match.group(1))

        # Numbered section headings: "1.", "1.1", "1.1.1", "Section 1:"
        if re.match(r"^(\d+\.)+\s+\S", line) and len(line) < 120:
            dots = line.split()[0].count(".")
            return min(dots, 3)

        if re.match(r"^Section\s+\d+", line, re.IGNORECASE) and len(line) < 120:
            return 1

        # ALL CAPS lines (short enough to be headings, not shouting paragraphs)
        if line.isupper() and 3 < len(line) < 80 and not line.startswith("-"):
            return 1

        # Title Case lines that are short
        words = line.split()
        if (len(words) >= 2 and len(words) <= 10
                and line == line.title()
                and not line.endswith(".")
                and len(line) < 80):
            return 2

        return 0

    def _is_list_item(self, line: str) -> bool:
        """Detect if a line is a list item."""
        return bool(re.match(r"^[-*+•]\s+", line) or re.match(r"^\d+[.)]\s+", line))
