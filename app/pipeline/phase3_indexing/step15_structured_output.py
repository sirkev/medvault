"""
Step 15: Structured Interpretation Output

Phase 3: INDEXING & VALIDATION
What: Produce a JSON report summarizing the pipeline run — documents processed, chunks, errors, timing.
Why:  Operators need a machine-readable "receipt" for monitoring, alerting, and audit.
"""

from datetime import datetime
from app.pipeline.base import PipelineStep, PipelineContext
from app.models.pipeline import PipelineRun
from app.models.enums import PipelineStatus, DocumentStatus
from app.db.repositories.pipeline_repo import PipelineRepository
from app.db.repositories.document_repo import DocumentRepository
from app.core.logging import get_logger

logger = get_logger(__name__)


class StructuredOutput(PipelineStep):
    """Produces the final pipeline run report and updates document status."""

    def __init__(self, pipeline_repo: PipelineRepository, document_repo: DocumentRepository):
        super().__init__()
        self.phase = "indexing"
        self.pipeline_repo = pipeline_repo
        self.doc_repo = document_repo

    async def process(self, context: PipelineContext) -> PipelineContext:
        document_id = context.get("document_id", "unknown")
        pipeline_run_id = context.get("pipeline_run_id")
        errors = context.get("errors", [])
        step_results = context.get("step_results", {})

        # --- Determine final status ---
        if context.get("is_duplicate"):
            status = PipelineStatus.COMPLETED
            doc_status = DocumentStatus.ACTIVE  # Already indexed
        elif errors:
            status = PipelineStatus.PARTIAL if context.get("chunks_created", 0) > 0 else PipelineStatus.FAILED
            doc_status = DocumentStatus.ACTIVE if status == PipelineStatus.PARTIAL else DocumentStatus.FAILED
        else:
            status = PipelineStatus.COMPLETED
            doc_status = DocumentStatus.ACTIVE

        # --- Build the report ---
        report = {
            "pipeline_run_id": pipeline_run_id,
            "document_id": document_id,
            "filename": context.get("filename", "unknown"),
            "status": status.value,
            "is_duplicate": context.get("is_duplicate", False),
            "is_near_duplicate": context.get("is_near_duplicate", False),
            "version": context.get("version", 1),
            "chunks_created": context.get("chunks_created", 0),
            "errors_count": len(errors),
            "errors": errors,
            "validation_passed": context.get("validation_passed"),
            "validation_scores": context.get("validation_scores"),
            "step_results": step_results,
            "metadata": {
                entry.key: entry.value
                for entry in context.get("metadata_entries", [])
            } if context.get("metadata_entries") else {},
            "citations_found": len(context.get("citations", [])),
            "structures_detected": len(context.get("structures", [])),
            "completed_at": datetime.utcnow().isoformat(),
        }

        # --- Update PipelineRun record ---
        if pipeline_run_id:
            total_duration = sum(
                r.get("duration_seconds", 0)
                for r in step_results.values()
                if isinstance(r, dict)
            )
            self.pipeline_repo.complete_run(
                run_id=pipeline_run_id,
                status=status,
                chunks_created=context.get("chunks_created", 0),
                errors_count=len(errors),
                phase_results=step_results,
                validation_scores=context.get("validation_scores"),
                duration=total_duration,
            )

        # --- Update DocumentSource status ---
        self.doc_repo.update_source_status(document_id, doc_status)

        context["pipeline_report"] = report

        logger.info(
            "pipeline_complete",
            document_id=document_id,
            status=status.value,
            chunks=context.get("chunks_created", 0),
            errors=len(errors),
            validation=context.get("validation_passed")
        )

        return context
