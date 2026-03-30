"""
Chunk Repository — Vector search and CRUD for chunks.
"""

from sqlmodel import Session, select
from app.models.chunk import Chunk
from typing import List, Optional


class ChunkRepository:
    def __init__(self, db: Session):
        self.db = db

    def add_chunks(self, chunks: List[Chunk]):
        self.db.add_all(chunks)
        self.db.commit()

    def get_chunks_by_document(self, document_id: str) -> List[Chunk]:
        statement = select(Chunk).where(
            Chunk.document_id == document_id
        ).order_by(Chunk.chunk_index)
        return self.db.exec(statement).all()

    def search_similar(self, query_embedding: List[float], limit: int = 5) -> List[Chunk]:
        """
        Uses pgvector's L2 distance (<->) to find the most similar chunks.
        """
        statement = select(Chunk).order_by(
            Chunk.embedding.l2_distance(query_embedding)
        ).limit(limit)
        return self.db.exec(statement).all()

    def search_similar_filtered(
        self,
        query_embedding: List[float],
        document_ids: Optional[List[str]] = None,
        limit: int = 5
    ) -> List[Chunk]:
        """
        Filtered similarity search — only search within specific documents.
        Enables metadata-driven retrieval (e.g., only CQC framework docs).
        """
        statement = select(Chunk)
        if document_ids:
            statement = statement.where(Chunk.document_id.in_(document_ids))
        statement = statement.order_by(
            Chunk.embedding.l2_distance(query_embedding)
        ).limit(limit)
        return self.db.exec(statement).all()

    def get_chunk_with_neighbors(self, chunk_id: int) -> dict:
        """
        Get a chunk and its previous/next neighbors for context expansion.
        """
        chunk = self.db.get(Chunk, chunk_id)
        if not chunk:
            return {}

        result = {"current": chunk}
        if chunk.prev_chunk_id:
            result["previous"] = self.db.get(Chunk, chunk.prev_chunk_id)
        if chunk.next_chunk_id:
            result["next"] = self.db.get(Chunk, chunk.next_chunk_id)
        return result

    def get_chunk_by_hash(self, content_hash: str) -> Optional[Chunk]:
        statement = select(Chunk).where(Chunk.content_hash == content_hash)
        return self.db.exec(statement).first()

    def delete_by_document(self, document_id: str):
        statement = select(Chunk).where(Chunk.document_id == document_id)
        results = self.db.exec(statement)
        for chunk in results:
            self.db.delete(chunk)
        self.db.commit()

    def count_by_document(self, document_id: str) -> int:
        chunks = self.get_chunks_by_document(document_id)
        return len(chunks)
