"""
Step 13: Vector Indexing

Phase 3: INDEXING & VALIDATION
What: Store embedded chunks in PostgreSQL pgvector. Link chunks via prev/next pointers.
Why:  Without proper indexing, similarity search is O(n) brute force — unacceptable at scale.
"""

from app.pipeline.base import PipelineStep, PipelineContext
from app.models.chunk import Chunk
from app.db.repositories.chunk_repo import ChunkRepository
from app.core.logging import get_logger

logger = get_logger(__name__)


class VectorIndexing(PipelineStep):
    """Stores embedded chunks in pgvector and links them via prev/next pointers."""

    def __init__(self, chunk_repo: ChunkRepository):
        super().__init__()
        self.phase = "indexing"
        self.chunk_repo = chunk_repo

    async def process(self, context: PipelineContext) -> PipelineContext:
        if context.get("is_duplicate"):
            return context

        embedded_chunks = context.get("embedded_chunks", [])
        document_id = context["document_id"]

        if not embedded_chunks:
            return context

        # --- Delete any existing chunks for this document (re-indexing) ---
        self.chunk_repo.delete_by_document(document_id)

        # --- Create Chunk models ---
        chunk_models = []
        for chunk_data in embedded_chunks:
            chunk = Chunk(
                document_id=document_id,
                content=chunk_data["content"],
                embedding=chunk_data["embedding"],
                chunk_index=chunk_data["chunk_index"],
                total_chunks=chunk_data["total_chunks"],
                section_heading=chunk_data.get("section_heading"),
                page_range=chunk_data.get("page_range"),
                structural_types=chunk_data.get("structural_types"),
                metadata=chunk_data.get("metadata"),
                content_hash=chunk_data["content_hash"],
            )
            chunk_models.append(chunk)

        # --- Persist to database ---
        self.chunk_repo.add_chunks(chunk_models)

        # --- Link prev/next pointers ---
        # Re-fetch to get auto-generated IDs
        stored_chunks = self.chunk_repo.get_chunks_by_document(document_id)

        for i, chunk in enumerate(stored_chunks):
            if i > 0:
                chunk.prev_chunk_id = stored_chunks[i - 1].id
            if i < len(stored_chunks) - 1:
                chunk.next_chunk_id = stored_chunks[i + 1].id

        # Batch update
        if stored_chunks:
            self.chunk_repo.add_chunks([])  # triggers commit through the session
            # Actually update by re-adding
            for chunk in stored_chunks:
                self.chunk_repo.db.add(chunk)
            self.chunk_repo.db.commit()

        context["chunk_ids"] = [c.id for c in stored_chunks]
        context["chunks_created"] = len(stored_chunks)

        logger.info(
            "vector_indexing_complete",
            document_id=document_id,
            chunks_indexed=len(stored_chunks)
        )

        return context
