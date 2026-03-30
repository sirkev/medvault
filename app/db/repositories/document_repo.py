"""
Document Repository — CRUD operations for DocumentSource and related tables.
"""

from sqlmodel import Session, select
from app.models.document import (
    DocumentSource, DocumentStructure, DocumentCitation,
    DocumentMetadata, DedupHash
)
from app.models.enums import DocumentStatus, HashType
from typing import List, Optional


class DocumentRepository:
    def __init__(self, db: Session):
        self.db = db

    # --- DocumentSource ---

    def create_source(self, source: DocumentSource) -> DocumentSource:
        self.db.add(source)
        self.db.commit()
        self.db.refresh(source)
        return source

    def get_source(self, source_id: str) -> Optional[DocumentSource]:
        return self.db.get(DocumentSource, source_id)

    def get_source_by_hash(self, content_hash: str) -> Optional[DocumentSource]:
        statement = select(DocumentSource).where(
            DocumentSource.content_hash == content_hash,
            DocumentSource.status != DocumentStatus.RETIRED
        )
        return self.db.exec(statement).first()

    def list_sources(self, limit: int = 50, status: Optional[DocumentStatus] = None) -> List[DocumentSource]:
        statement = select(DocumentSource)
        if status:
            statement = statement.where(DocumentSource.status == status)
        statement = statement.order_by(DocumentSource.created_at.desc()).limit(limit)
        return self.db.exec(statement).all()

    def update_source_status(self, source_id: str, status: DocumentStatus):
        source = self.get_source(source_id)
        if source:
            source.status = status
            self.db.add(source)
            self.db.commit()

    def update_source(self, source: DocumentSource):
        self.db.add(source)
        self.db.commit()
        self.db.refresh(source)

    # --- DocumentStructure ---

    def add_structures(self, structures: List[DocumentStructure]):
        self.db.add_all(structures)
        self.db.commit()

    def get_structures(self, document_id: str) -> List[DocumentStructure]:
        statement = select(DocumentStructure).where(
            DocumentStructure.document_id == document_id
        ).order_by(DocumentStructure.position_start)
        return self.db.exec(statement).all()

    # --- DocumentCitation ---

    def add_citations(self, citations: List[DocumentCitation]):
        self.db.add_all(citations)
        self.db.commit()

    def get_citations(self, document_id: str) -> List[DocumentCitation]:
        statement = select(DocumentCitation).where(
            DocumentCitation.document_id == document_id
        )
        return self.db.exec(statement).all()

    # --- DocumentMetadata ---

    def add_metadata(self, entries: List[DocumentMetadata]):
        self.db.add_all(entries)
        self.db.commit()

    def get_metadata(self, document_id: str) -> List[DocumentMetadata]:
        statement = select(DocumentMetadata).where(
            DocumentMetadata.document_id == document_id
        )
        return self.db.exec(statement).all()

    def get_metadata_value(self, document_id: str, key: str) -> Optional[str]:
        statement = select(DocumentMetadata).where(
            DocumentMetadata.document_id == document_id,
            DocumentMetadata.key == key
        )
        entry = self.db.exec(statement).first()
        return entry.value if entry else None

    # --- DedupHash ---

    def add_dedup_hash(self, dedup_hash: DedupHash):
        self.db.add(dedup_hash)
        self.db.commit()

    def find_by_hash(self, hash_value: str, hash_type: HashType = HashType.SHA256) -> Optional[DedupHash]:
        statement = select(DedupHash).where(
            DedupHash.hash_value == hash_value,
            DedupHash.hash_type == hash_type
        )
        return self.db.exec(statement).first()

    def get_dedup_hashes(self, document_id: str) -> List[DedupHash]:
        statement = select(DedupHash).where(
            DedupHash.document_id == document_id
        )
        return self.db.exec(statement).all()
