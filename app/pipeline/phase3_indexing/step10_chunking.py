"""
Step 10: Structure-Aware Chunking

Phase 3: INDEXING & VALIDATION
What: Split document respecting structural boundaries. Never break mid-sentence or mid-section.
Why:  Fixed-size chunking produces semantically incoherent chunks. Structure-aware keeps meaning intact.
"""

import hashlib
from typing import List, Dict
from app.pipeline.base import PipelineStep, PipelineContext
from app.models.document import DocumentStructure
from app.models.enums import ElementType
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class StructureAwareChunking(PipelineStep):
    """Chunks text by packing structural elements up to a token budget."""

    def __init__(self):
        super().__init__()
        self.phase = "indexing"

    async def process(self, context: PipelineContext) -> PipelineContext:
        if context.get("is_duplicate"):
            return context

        structures = context.get("structures", [])
        normalized_text = context.get("normalized_text", "")

        if not structures and normalized_text:
            # Fallback: if no structures detected, chunk by paragraph breaks
            structures = self._fallback_structures(normalized_text, context["document_id"])

        chunks = self._pack_chunks(structures)
        context["chunks"] = chunks

        logger.info(
            "chunking_complete",
            document_id=context["document_id"],
            total_chunks=len(chunks),
            target_tokens=settings.MAX_CHUNK_TOKENS
        )

        return context

    def _pack_chunks(self, structures: List[DocumentStructure]) -> List[Dict]:
        """
        Packing algorithm: accumulate structural elements into chunks
        until the token budget is reached. Headings always start new chunks.
        """
        chunks = []
        current_elements = []
        current_tokens = 0
        current_heading = None
        max_tokens = settings.MAX_CHUNK_TOKENS
        overlap_tokens = int(max_tokens * settings.CHUNK_OVERLAP_PERCENT)

        for element in structures:
            element_tokens = self._estimate_tokens(element.content)

            # Headings always start a new chunk (unless chunk is empty)
            if element.element_type == ElementType.HEADING and current_elements:
                chunks.append(self._build_chunk(current_elements, current_heading))
                # Create overlap: carry last element forward
                overlap_elements = self._get_overlap_elements(current_elements, overlap_tokens)
                current_elements = overlap_elements
                current_tokens = sum(self._estimate_tokens(e.content) for e in overlap_elements)

            # If adding this element would exceed budget, flush
            if current_tokens + element_tokens > max_tokens and current_elements:
                chunks.append(self._build_chunk(current_elements, current_heading))
                overlap_elements = self._get_overlap_elements(current_elements, overlap_tokens)
                current_elements = overlap_elements
                current_tokens = sum(self._estimate_tokens(e.content) for e in overlap_elements)

            # Track current heading
            if element.element_type == ElementType.HEADING:
                current_heading = element.content

            current_elements.append(element)
            current_tokens += element_tokens

        # Flush remaining
        if current_elements:
            chunks.append(self._build_chunk(current_elements, current_heading))

        return chunks

    def _build_chunk(self, elements: List[DocumentStructure], heading: str = None) -> Dict:
        """Assemble a chunk dict from structural elements."""
        content = "\n\n".join(e.content for e in elements)
        content_hash = hashlib.sha256(content.encode("utf-8")).hexdigest()

        # Track which element types are in this chunk
        type_counts = {}
        for e in elements:
            t = e.element_type if isinstance(e.element_type, str) else e.element_type.value
            type_counts[t] = type_counts.get(t, 0) + 1

        return {
            "content": content,
            "section_heading": heading,
            "structural_types": type_counts,
            "content_hash": content_hash,
            "page_range": self._compute_page_range(elements),
            "element_count": len(elements),
        }

    def _get_overlap_elements(self, elements: List[DocumentStructure], max_tokens: int) -> List:
        """Get the last N elements that fit within the overlap budget."""
        overlap = []
        tokens = 0
        for element in reversed(elements):
            element_tokens = self._estimate_tokens(element.content)
            if tokens + element_tokens > max_tokens:
                break
            overlap.insert(0, element)
            tokens += element_tokens
        return overlap

    def _compute_page_range(self, elements: List[DocumentStructure]) -> str:
        """Compute page range from elements that have page numbers."""
        pages = [e.page_number for e in elements if e.page_number is not None]
        if not pages:
            return None
        min_page, max_page = min(pages), max(pages)
        return f"{min_page}" if min_page == max_page else f"{min_page}-{max_page}"

    def _estimate_tokens(self, text: str) -> int:
        """Rough token estimation: ~4 characters per token."""
        return len(text) // 4

    def _fallback_structures(self, text: str, document_id: str) -> List[DocumentStructure]:
        """If no structures were detected, split by paragraph breaks."""
        paragraphs = text.split("\n\n")
        structures = []
        pos = 0
        for para in paragraphs:
            para = para.strip()
            if para:
                structures.append(DocumentStructure(
                    document_id=document_id,
                    element_type=ElementType.PARAGRAPH,
                    level=0,
                    content=para,
                    position_start=pos,
                    position_end=pos + len(para)
                ))
            pos += len(para) + 2  # +2 for \n\n
        return structures
