"""
RAG Service — Retrieval Augmented Generation Engine

Separated as its own module (same pattern as curriculo-rag-agent).
The pipeline PRODUCES vectors; the RAG service CONSUMES them for retrieval.

Responsibilities:
- Embed user queries
- Retrieve relevant chunks from pgvector
- Assemble context for the LLM
- Support metadata-filtered retrieval
"""

import google.generativeai as genai
from app.core.config import settings
from app.db.repositories.chunk_repo import ChunkRepository
from app.core.logging import get_logger
from typing import List, Optional

logger = get_logger(__name__)


class RAGService:
    """
    The RAG engine: embeds queries, retrieves relevant chunks,
    and assembles context for the LLM.
    """

    def __init__(self, chunk_repo: ChunkRepository):
        self.chunk_repo = chunk_repo
        genai.configure(api_key=settings.GOOGLE_API_KEY)

    async def retrieve_context(
        self,
        query: str,
        limit: int = 5,
        document_ids: Optional[List[str]] = None,
        include_neighbors: bool = False
    ) -> str:
        """
        Retrieves the most relevant chunks for a query.
        
        Args:
            query: The user's question
            limit: Max number of chunks to retrieve
            document_ids: Optional filter — only search within specific documents
            include_neighbors: If True, also fetch prev/next chunks for broader context
            
        Returns:
            Assembled context string with source attribution
        """
        logger.info("rag_retrieve_start", query=query[:100], limit=limit)

        # Step 1: Embed the query
        query_embedding = genai.embed_content(
            model=settings.EMBEDDING_MODEL,
            content=query,
            task_type="retrieval_query"
        )["embedding"]

        # Step 2: Search for similar chunks (with optional filtering)
        if document_ids:
            relevant_chunks = self.chunk_repo.search_similar_filtered(
                query_embedding, document_ids=document_ids, limit=limit
            )
        else:
            relevant_chunks = self.chunk_repo.search_similar(
                query_embedding, limit=limit
            )

        if not relevant_chunks:
            logger.info("rag_no_results", query=query[:100])
            return ""

        # Step 3: Optionally expand context with neighboring chunks
        context_parts = []
        for chunk in relevant_chunks:
            chunk_context = ""

            # Add section heading for context
            if chunk.section_heading:
                chunk_context += f"[Section: {chunk.section_heading}]\n"

            # Add source attribution
            if chunk.metadata and chunk.metadata.get("source_filename"):
                chunk_context += f"[Source: {chunk.metadata['source_filename']}]\n"

            chunk_context += chunk.content

            # Expand with neighbors if requested
            if include_neighbors and chunk.id:
                neighbors = self.chunk_repo.get_chunk_with_neighbors(chunk.id)
                if neighbors.get("previous"):
                    chunk_context = f"[...preceding context...]\n{neighbors['previous'].content}\n---\n" + chunk_context
                if neighbors.get("next"):
                    chunk_context += f"\n---\n{neighbors['next'].content}\n[...following context...]"

            context_parts.append(chunk_context)

        assembled_context = "\n\n---\n\n".join(context_parts)

        logger.info(
            "rag_retrieve_done",
            chunks_found=len(relevant_chunks),
            context_chars=len(assembled_context)
        )

        return assembled_context

    async def ingest_text(self, text: str, source: str) -> int:
        """
        Simple text ingestion (bypasses the full pipeline).
        Splits text, embeds, and stores chunks.
        Kept for backwards compatibility with simple ingestion use cases.
        """
        import re
        import hashlib
        from app.models.chunk import Chunk

        # Simple split by paragraph breaks
        raw_chunks = [t.strip() for t in re.split(r'\n\n', text) if t.strip()]

        chunks = []
        for i, chunk_text in enumerate(raw_chunks):
            if not chunk_text:
                continue

            embedding = genai.embed_content(
                model=settings.EMBEDDING_MODEL,
                content=chunk_text,
                task_type="retrieval_document"
            )["embedding"]

            content_hash = hashlib.sha256(chunk_text.encode()).hexdigest()

            chunks.append(Chunk(
                document_id="manual-ingest",
                content=chunk_text,
                embedding=embedding,
                chunk_index=i,
                total_chunks=len(raw_chunks),
                section_heading=None,
                content_hash=content_hash,
                metadata={"source": source, "ingestion_method": "simple"}
            ))

        self.chunk_repo.add_chunks(chunks)
        logger.info("rag_ingest_done", source=source, chunks=len(chunks))
        return len(chunks)
