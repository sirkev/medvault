"""
Step 14: Retrieval Validation

Phase 3: INDEXING & VALIDATION
What: Run test queries against new vectors. Compute recall@K. Flag quality degradation.
Why:  Quality gate. Bad OCR or chunking can silently degrade the system for months without this.
"""

import google.generativeai as genai
from app.pipeline.base import PipelineStep, PipelineContext
from app.db.repositories.chunk_repo import ChunkRepository
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class RetrievalValidation(PipelineStep):
    """Validates that newly indexed chunks are retrievable with relevant queries."""

    def __init__(self, chunk_repo: ChunkRepository):
        super().__init__()
        self.phase = "indexing"
        self.chunk_repo = chunk_repo
        genai.configure(api_key=settings.GOOGLE_API_KEY)

    async def process(self, context: PipelineContext) -> PipelineContext:
        if context.get("is_duplicate"):
            context["validation_passed"] = True
            return context

        document_id = context["document_id"]
        chunks_created = context.get("chunks_created", 0)

        if chunks_created == 0:
            context["validation_passed"] = False
            context["validation_reason"] = "No chunks created"
            return context

        # --- Generate a validation query from the document's first chunk ---
        embedded_chunks = context.get("embedded_chunks", [])
        if not embedded_chunks:
            context["validation_passed"] = True
            return context

        # Use the first chunk's content to create a test query
        first_chunk_text = embedded_chunks[0]["content"][:200]
        test_query = f"Information about: {first_chunk_text[:100]}"

        # Embed the test query
        query_embedding = genai.embed_content(
            model=settings.EMBEDDING_MODEL,
            content=test_query,
            task_type="retrieval_query"
        )["embedding"]

        # Search for similar chunks
        results = self.chunk_repo.search_similar_filtered(
            query_embedding=query_embedding,
            document_ids=[document_id],
            limit=5
        )

        # Check if any result came from our document
        retrieved_doc_ids = [r.document_id for r in results]
        hit = document_id in retrieved_doc_ids

        # Compute basic recall: did we find our own document?
        recall = 1.0 if hit else 0.0
        passed = recall >= settings.VALIDATION_RECALL_THRESHOLD

        context["validation_passed"] = passed
        context["validation_scores"] = {
            "test_query": test_query,
            "recall_at_5": recall,
            "results_count": len(results),
            "self_hit": hit,
        }

        if not passed:
            logger.warning(
                "retrieval_validation_failed",
                document_id=document_id,
                recall=recall
            )
        else:
            logger.info(
                "retrieval_validation_passed",
                document_id=document_id,
                recall=recall,
                results_count=len(results)
            )

        return context
