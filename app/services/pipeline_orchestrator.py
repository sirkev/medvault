"""
Pipeline Orchestrator — Chains all 15 steps and manages the pipeline lifecycle.
"""

import time
from sqlmodel import Session
import structlog
from app.pipeline.base import PipelineContext
from app.pipeline.phase1_acquisition.step01_intake import RawDocumentIntake
from app.pipeline.phase1_acquisition.step02_registration import SourceRegistration
from app.pipeline.phase1_acquisition.step03_extraction import Extraction
from app.pipeline.phase2_transformation.step04_cleaning import Cleaning
from app.pipeline.phase2_transformation.step05_normalization import Normalization
from app.pipeline.phase2_transformation.step06_structure_detection import StructureDetection
from app.pipeline.phase2_transformation.step07_citation_preservation import CitationPreservation
from app.pipeline.phase2_transformation.step08_metadata_enrichment import MetadataEnrichment
from app.pipeline.phase2_transformation.step09_dedup_lineage import DedupLineageCheck
from app.pipeline.phase3_indexing.step10_chunking import StructureAwareChunking
from app.pipeline.phase3_indexing.step11_chunk_enrichment import ChunkMetadataEnrichment
from app.pipeline.phase3_indexing.step12_embedding import EmbeddingGeneration
from app.pipeline.phase3_indexing.step13_vector_indexing import VectorIndexing
from app.pipeline.phase3_indexing.step14_retrieval_validation import RetrievalValidation
from app.pipeline.phase3_indexing.step15_structured_output import StructuredOutput
from app.models.pipeline import PipelineRun
from app.db.repositories.document_repo import DocumentRepository
from app.db.repositories.chunk_repo import ChunkRepository
from app.db.repositories.pipeline_repo import PipelineRepository
from app.core.logging import get_logger

logger = get_logger(__name__)


class PipelineOrchestrator:
    """
    Orchestrates the full 15-step document-to-vector pipeline.
    
    Usage:
        orchestrator = PipelineOrchestrator(db_session)
        report = await orchestrator.run(file_bytes, filename, content_type)
    """

    def __init__(self, db: Session):
        self.db = db
        self.doc_repo = DocumentRepository(db)
        self.chunk_repo = ChunkRepository(db)
        self.pipeline_repo = PipelineRepository(db)

    async def run(
        self,
        file_bytes: bytes,
        filename: str,
        content_type: str = "text/plain",
        uploaded_by: str = "system"
    ) -> dict:
        """
        Execute the full pipeline on a document.
        Returns the structured pipeline report (Step 15 output).
        """
        logger.info("pipeline_start", filename=filename, content_type=content_type)
        start_time = time.time()

        # --- Initialize pipeline context ---
        context = PipelineContext({
            "file_bytes": file_bytes,
            "filename": filename,
            "content_type": content_type,
            "uploaded_by": uploaded_by,
            "errors": [],
            "step_results": {},
        })

        # --- Build the step chain ---
        steps = [
            # Phase 1: Acquisition
            RawDocumentIntake(),
            SourceRegistration(self.doc_repo),
            Extraction(self.doc_repo),
            # Phase 2: Transformation
            Cleaning(),
            Normalization(),
            StructureDetection(self.doc_repo),
            CitationPreservation(self.doc_repo),
            MetadataEnrichment(self.doc_repo),
            DedupLineageCheck(self.doc_repo),
            # Phase 3: Indexing & Validation
            StructureAwareChunking(),
            ChunkMetadataEnrichment(),
            EmbeddingGeneration(),
            VectorIndexing(self.chunk_repo),
            RetrievalValidation(self.chunk_repo),
            StructuredOutput(self.pipeline_repo, self.doc_repo),
        ]

        # --- Create PipelineRun record ---
        # We need document_id first, so we'll create it after Step 2
        pipeline_run = None

        # --- Execute each step ---
        for i, step in enumerate(steps):
            context = await step.execute(context)

            # After registration (Step 2), create the PipelineRun
            if i == 1 and context.get("document_id") and not context.get("is_duplicate"):
                structlog.contextvars.bind_contextvars(document_id=context["document_id"])
                pipeline_run = PipelineRun(document_id=context["document_id"])
                pipeline_run = self.pipeline_repo.create_run(pipeline_run)
                context["pipeline_run_id"] = pipeline_run.id

            # If the document is an exact duplicate, skip remaining steps
            if context.get("is_duplicate") and i >= 1:
                logger.info(
                    "pipeline_skipped_duplicate",
                    document_id=context["document_id"]
                )
                break

        total_duration = time.time() - start_time

        # Build final report
        report = context.get("pipeline_report", {
            "document_id": context.get("document_id"),
            "filename": filename,
            "status": "completed" if not context.get("errors") else "partial",
            "is_duplicate": context.get("is_duplicate", False),
            "chunks_created": context.get("chunks_created", 0),
            "errors": context.get("errors", []),
            "duration_seconds": round(total_duration, 2),
        })

        report["total_duration_seconds"] = round(total_duration, 2)

        logger.info(
            "pipeline_finished",
            filename=filename,
            duration=f"{total_duration:.2f}s",
            chunks=context.get("chunks_created", 0),
            errors=len(context.get("errors", []))
        )

        return report
