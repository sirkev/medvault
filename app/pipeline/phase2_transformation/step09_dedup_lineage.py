"""
Step 09: Dedupe / Lineage Checks

Phase 2: TRANSFORMATION
What: Check for exact and near-duplicate documents. Maintain version lineage chains.
Why:  Duplicates dilute retrieval quality. Lineage ensures we query the latest framework version.
"""

import hashlib
from app.pipeline.base import PipelineStep, PipelineContext
from app.models.document import DedupHash
from app.models.enums import HashType
from app.db.repositories.document_repo import DocumentRepository
from app.core.logging import get_logger

logger = get_logger(__name__)


class DedupLineageCheck(PipelineStep):
    """Performs deduplication checks and updates lineage metadata."""

    def __init__(self, document_repo: DocumentRepository):
        super().__init__()
        self.phase = "transformation"
        self.doc_repo = document_repo

    async def process(self, context: PipelineContext) -> PipelineContext:
        # Exact duplicates were already caught in Step 2 (registration).
        # Here we do content-level dedup on the normalized text (catches
        # cases where the same content arrives in different file formats).
        if context.get("is_duplicate"):
            logger.info("dedup_already_flagged", document_id=context["document_id"])
            return context

        document_id = context["document_id"]
        normalized_text = context.get("normalized_text", "")

        if not normalized_text:
            return context

        # --- Compute a normalized content hash ---
        # This differs from the file-level hash in Step 1/2: it's computed
        # on the cleaned+normalized text, so two different files with the
        # same actual content (e.g., .txt vs .docx of same guideline) match.
        content_hash = hashlib.sha256(normalized_text.encode("utf-8")).hexdigest()

        # Check if this normalized content already exists
        existing = self.doc_repo.find_by_hash(content_hash, HashType.SIMHASH)
        if existing and existing.document_id != document_id:
            logger.warning(
                "near_duplicate_detected",
                document_id=document_id,
                duplicate_of=existing.document_id,
                hash=content_hash[:12]
            )
            context["is_near_duplicate"] = True
            context["near_duplicate_of"] = existing.document_id
            # We don't block processing — flag it and let the operator decide

        # Register the normalized content hash
        dedup = DedupHash(
            document_id=document_id,
            hash_type=HashType.SIMHASH,  # Using this type for normalized-content hashes
            hash_value=content_hash
        )
        self.doc_repo.add_dedup_hash(dedup)

        # --- Log lineage summary ---
        source = self.doc_repo.get_source(document_id)
        lineage = []
        if source and source.parent_version_id:
            current = source
            while current and current.parent_version_id:
                lineage.append(current.parent_version_id)
                current = self.doc_repo.get_source(current.parent_version_id)

        context["lineage_chain"] = lineage

        logger.info(
            "dedup_lineage_complete",
            document_id=document_id,
            is_near_duplicate=context.get("is_near_duplicate", False),
            lineage_depth=len(lineage)
        )

        return context
