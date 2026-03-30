"""
Step 11: Chunk Metadata Enrichment

Phase 3: INDEXING & VALIDATION
What: Attach context (parent heading, source, page range, position, neighbors) to each chunk.
Why:  The LLM needs context beyond raw text. "Section 3.2: Dosage" is far more useful than anonymous text.
"""

from app.pipeline.base import PipelineStep, PipelineContext
from app.core.logging import get_logger

logger = get_logger(__name__)


class ChunkMetadataEnrichment(PipelineStep):
    """Enriches each chunk with positional and contextual metadata."""

    def __init__(self):
        super().__init__()
        self.phase = "indexing"

    async def process(self, context: PipelineContext) -> PipelineContext:
        if context.get("is_duplicate"):
            return context

        chunks = context.get("chunks", [])
        document_id = context["document_id"]
        filename = context.get("filename", "unknown")

        if not chunks:
            return context

        total_chunks = len(chunks)

        # Enrich each chunk with metadata
        enriched_chunks = []
        for i, chunk in enumerate(chunks):
            chunk["chunk_index"] = i
            chunk["total_chunks"] = total_chunks
            chunk["document_id"] = document_id

            # Build rich metadata dict
            chunk["metadata"] = {
                "source_filename": filename,
                "document_id": document_id,
                "chunk_position": f"{i + 1} of {total_chunks}",
                "section_heading": chunk.get("section_heading"),
                "page_range": chunk.get("page_range"),
                "element_count": chunk.get("element_count", 0),
            }

            # Add document-level metadata from Step 8
            doc_metadata = context.get("metadata_entries", [])
            for entry in doc_metadata:
                chunk["metadata"][f"doc_{entry.key}"] = entry.value

            enriched_chunks.append(chunk)

        context["enriched_chunks"] = enriched_chunks

        logger.info(
            "chunk_enrichment_complete",
            document_id=document_id,
            chunks_enriched=len(enriched_chunks)
        )

        return context
