"""
Step 12: Embedding

Phase 3: INDEXING & VALIDATION
What: Convert each chunk's text into a 3072-dim vector using Gemini embedding model.
Why:  Vectors enable semantic similarity search — finding content by meaning, not keywords.
"""

import google.generativeai as genai
from app.pipeline.base import PipelineStep, PipelineContext
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class EmbeddingGeneration(PipelineStep):
    """Generates Gemini embeddings for each enriched chunk."""

    def __init__(self):
        super().__init__()
        self.phase = "indexing"
        genai.configure(api_key=settings.GOOGLE_API_KEY)

    async def process(self, context: PipelineContext) -> PipelineContext:
        if context.get("is_duplicate"):
            return context

        chunks = context.get("enriched_chunks", [])
        if not chunks:
            return context

        embedded_chunks = []
        for i, chunk in enumerate(chunks):
            chunk_text = chunk["content"]

            # Prepend section heading for better embedding context
            if chunk.get("section_heading"):
                embed_text = f"{chunk['section_heading']}: {chunk_text}"
            else:
                embed_text = chunk_text

            # Generate embedding
            logger.debug(
                "generating_embedding",
                chunk_index=i,
                chars=len(embed_text)
            )

            embedding = genai.embed_content(
                model=settings.EMBEDDING_MODEL,
                content=embed_text,
                task_type="retrieval_document"
            )["embedding"]

            chunk["embedding"] = embedding
            embedded_chunks.append(chunk)

        context["embedded_chunks"] = embedded_chunks

        logger.info(
            "embedding_complete",
            document_id=context["document_id"],
            chunks_embedded=len(embedded_chunks),
            model=settings.EMBEDDING_MODEL
        )

        return context
