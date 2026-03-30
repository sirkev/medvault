"""
Step 02: Source Registration & Versioning

Phase 1: ACQUISITION
What: Record provenance (who uploaded, when), assign version, link to prior versions.
Why:  Healthcare provenance is non-negotiable. Enables incremental re-processing and audit trails.
"""

from app.pipeline.base import PipelineStep, PipelineContext
from app.models.document import DocumentSource, DedupHash
from app.models.enums import DocumentStatus, HashType
from app.db.repositories.document_repo import DocumentRepository
from app.core.logging import get_logger
from datetime import datetime

logger = get_logger(__name__)


class SourceRegistration(PipelineStep):
    """Creates a DocumentSource record with versioning and hash registration."""

    def __init__(self, document_repo: DocumentRepository):
        super().__init__()
        self.phase = "acquisition"
        self.doc_repo = document_repo

    async def process(self, context: PipelineContext) -> PipelineContext:
        filename = context.get("filename", "unknown")
        content_hash = context["content_hash"]
        content_type = context["content_type"]
        file_size = context.get("file_size_bytes")
        uploaded_by = context.get("uploaded_by", "system")

        # --- Check for existing version by hash ---
        existing = self.doc_repo.get_source_by_hash(content_hash)
        if existing:
            logger.info(
                "exact_duplicate_found",
                filename=filename,
                existing_id=existing.id,
                hash=content_hash[:12]
            )
            context["document_id"] = existing.id
            context["is_duplicate"] = True
            context["duplicate_of"] = existing.id
            return context

        # --- Check for a prior version by filename (same source, new content) ---
        parent_version_id = None
        version = 1
        # Look for existing docs with same filename that are ACTIVE
        existing_sources = self.doc_repo.list_sources(limit=100)
        for src in existing_sources:
            if src.filename == filename and src.status == DocumentStatus.ACTIVE:
                parent_version_id = src.id
                version = src.version + 1
                # Retire the old version
                self.doc_repo.update_source_status(src.id, DocumentStatus.RETIRED)
                logger.info(
                    "version_superseded",
                    old_id=src.id,
                    old_version=src.version,
                    new_version=version
                )
                break

        # --- Create the new DocumentSource ---
        source = DocumentSource(
            filename=filename,
            content_type=content_type,
            content_hash=content_hash,
            version=version,
            parent_version_id=parent_version_id,
            status=DocumentStatus.PROCESSING,
            uploaded_by=uploaded_by,
            file_size_bytes=file_size,
        )
        source = self.doc_repo.create_source(source)

        # --- Register the dedup hash ---
        dedup = DedupHash(
            document_id=source.id,
            hash_type=HashType.SHA256,
            hash_value=content_hash
        )
        self.doc_repo.add_dedup_hash(dedup)

        context["document_id"] = source.id
        context["is_duplicate"] = False
        context["version"] = version

        logger.info(
            "source_registered",
            document_id=source.id,
            filename=filename,
            version=version,
            parent=parent_version_id
        )

        return context
