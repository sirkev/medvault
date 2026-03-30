"""
Chunk Model — New for CareWise AI.
Stores text chunks with pgvector embeddings and linked-list navigation.
"""

from typing import Optional, List
from sqlmodel import SQLModel, Field, Relationship, Column, Text, JSON
from pgvector.sqlalchemy import Vector
from datetime import datetime
from app.core.config import settings


class Chunk(SQLModel, table=True):
    """
    A semantically coherent text chunk derived from a document.
    Contains the embedding vector for similarity search and rich metadata
    for context-aware retrieval.
    """
    __tablename__ = "chunks"

    id: Optional[int] = Field(default=None, primary_key=True)
    document_id: str = Field(foreign_key="document_sources.id", index=True)
    content: str = Field(sa_column=Column(Text, nullable=False))
    embedding: List[float] = Field(
        sa_column=Column(Vector(settings.EMBEDDING_DIMENSION))
    )

    # Positional metadata
    chunk_index: int = Field(description="0-based position of this chunk in the document")
    total_chunks: int = Field(description="Total number of chunks in the document")

    # Context metadata
    section_heading: Optional[str] = Field(default=None)
    page_range: Optional[str] = Field(default=None)

    # Linked-list navigation for context expansion
    prev_chunk_id: Optional[int] = Field(default=None)
    next_chunk_id: Optional[int] = Field(default=None)

    # Structural information
    structural_types: Optional[dict] = Field(
        default=None,
        sa_column=Column(JSON, nullable=True)
    )
    metadata: Optional[dict] = Field(
        default=None,
        sa_column=Column(JSON, nullable=True)
    )

    # Dedup
    content_hash: str = Field(index=True)

    created_at: datetime = Field(default_factory=datetime.utcnow)

    def __repr__(self):
        return f"<Chunk(id={self.id}, doc={self.document_id}, index={self.chunk_index})>"
