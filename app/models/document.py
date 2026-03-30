"""
Document Models — New for CareWise AI.
Tracks document sources, structural elements, citations, metadata, and dedup hashes.
"""

from typing import Optional, List
from sqlmodel import SQLModel, Field, Relationship, Column, Text, JSON
from datetime import datetime
from app.models.enums import DocumentStatus, ElementType, HashType
import uuid


class DocumentSource(SQLModel, table=True):
    """
    The core record for an ingested document.
    Tracks provenance, versioning, and extraction results.
    """
    __tablename__ = "document_sources"

    id: str = Field(
        default_factory=lambda: str(uuid.uuid4()),
        primary_key=True,
        description="UUID for distributed ingestion support"
    )
    filename: str = Field(index=True)
    original_path: Optional[str] = Field(default=None)
    content_type: str = Field(default="text/plain")
    content_hash: str = Field(
        index=True,
        description="SHA-256 hash of the original file content for exact dedup"
    )
    raw_text: Optional[str] = Field(sa_column=Column(Text, nullable=True))
    extraction_method: Optional[str] = Field(
        default=None,
        description="Method used: 'text_direct', 'pymupdf', 'python_docx', 'tesseract_ocr'"
    )
    extraction_confidence: Optional[float] = Field(
        default=None,
        description="0.0-1.0 confidence score from extraction"
    )
    version: int = Field(default=1)
    parent_version_id: Optional[str] = Field(
        default=None,
        foreign_key="document_sources.id",
        description="Self-referencing FK for version chaining"
    )
    status: DocumentStatus = Field(default=DocumentStatus.PENDING)
    uploaded_by: Optional[str] = Field(default=None)
    file_size_bytes: Optional[int] = Field(default=None)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    # Relationships
    structures: List["DocumentStructure"] = Relationship(back_populates="document")
    citations: List["DocumentCitation"] = Relationship(back_populates="document")
    metadata_entries: List["DocumentMetadata"] = Relationship(back_populates="document")
    chunks: List["Chunk"] = Relationship(back_populates="document")
    pipeline_runs: List["PipelineRun"] = Relationship(back_populates="document")
    dedup_hashes: List["DedupHash"] = Relationship(back_populates="document")


class DocumentStructure(SQLModel, table=True):
    """
    Detected structural elements within a document.
    Forms a tree (parent_element_id) representing the document's logical hierarchy.
    """
    __tablename__ = "document_structures"

    id: Optional[int] = Field(default=None, primary_key=True)
    document_id: str = Field(foreign_key="document_sources.id", index=True)
    element_type: ElementType = Field(default=ElementType.PARAGRAPH)
    level: int = Field(default=0, description="Heading level (1-6) or nesting depth")
    content: str = Field(sa_column=Column(Text))
    position_start: int = Field(description="Character offset start in raw_text")
    position_end: int = Field(description="Character offset end in raw_text")
    page_number: Optional[int] = Field(default=None)
    parent_element_id: Optional[int] = Field(
        default=None,
        foreign_key="document_structures.id",
        description="Self-referencing FK for nested hierarchy"
    )
    metadata: Optional[dict] = Field(default=None, sa_column=Column(JSON, nullable=True))

    document: DocumentSource = Relationship(back_populates="structures")
    citations: List["DocumentCitation"] = Relationship(back_populates="structure_element")


class DocumentCitation(SQLModel, table=True):
    """
    References, footnotes, and cross-references extracted from the document.
    Links back to both the document and the structural element where the citation appears.
    """
    __tablename__ = "document_citations"

    id: Optional[int] = Field(default=None, primary_key=True)
    document_id: str = Field(foreign_key="document_sources.id", index=True)
    structure_element_id: Optional[int] = Field(
        default=None, foreign_key="document_structures.id"
    )
    citation_key: str = Field(description="e.g. '[1]', 'footnote-3', 'See Section 4.2'")
    citation_text: str = Field(sa_column=Column(Text))
    page_number: Optional[int] = Field(default=None)
    line_start: Optional[int] = Field(default=None)
    line_end: Optional[int] = Field(default=None)

    document: DocumentSource = Relationship(back_populates="citations")
    structure_element: Optional[DocumentStructure] = Relationship(back_populates="citations")


class DocumentMetadata(SQLModel, table=True):
    """
    Key-value metadata tags derived from document analysis.
    Flexible schema for varying document types (guideline vs formulary vs protocol).
    """
    __tablename__ = "document_metadata"

    id: Optional[int] = Field(default=None, primary_key=True)
    document_id: str = Field(foreign_key="document_sources.id", index=True)
    key: str = Field(index=True, description="e.g. 'document_type', 'specialty', 'drug_name'")
    value: str = Field(sa_column=Column(Text))
    value_type: str = Field(default="string", description="string, integer, float, json, date")
    confidence: Optional[float] = Field(
        default=None,
        description="0.0-1.0 confidence for AI-derived metadata"
    )

    document: DocumentSource = Relationship(back_populates="metadata_entries")


class DedupHash(SQLModel, table=True):
    """
    Multiple hash types for deduplication.
    SHA-256 for exact match, SimHash for near-duplicate detection.
    """
    __tablename__ = "dedup_hashes"

    id: Optional[int] = Field(default=None, primary_key=True)
    document_id: str = Field(foreign_key="document_sources.id", index=True)
    hash_type: HashType = Field(default=HashType.SHA256)
    hash_value: str = Field(index=True)
    created_at: datetime = Field(default_factory=datetime.utcnow)

    document: DocumentSource = Relationship(back_populates="dedup_hashes")
