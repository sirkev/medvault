"""
Base Pipeline Step — Abstract class that all 15 pipeline steps inherit from.

Each step:
- Has a name and phase identifier
- Receives a PipelineContext dict and returns it (enriched)
- Logs execution time and status
- Catches and reports errors without crashing the entire pipeline
"""

import time
from abc import ABC, abstractmethod
from typing import Any, Dict
from app.core.logging import get_logger

logger = get_logger(__name__)


class PipelineContext(dict):
    """
    A dictionary that flows through the entire pipeline, accumulating results.
    Each step reads what it needs and writes its outputs.
    
    Standard keys:
        - file_bytes: bytes              (set by intake)
        - filename: str                  (set by intake)
        - content_type: str              (set by intake)
        - document_id: str               (set by registration)
        - raw_text: str                  (set by extraction)
        - cleaned_text: str              (set by cleaning)
        - normalized_text: str           (set by normalization)
        - structures: list               (set by structure detection)
        - citations: list                (set by citation preservation)
        - metadata_entries: list         (set by metadata enrichment)
        - is_duplicate: bool             (set by dedup)
        - chunks: list                   (set by chunking)
        - enriched_chunks: list          (set by chunk enrichment)
        - embedded_chunks: list          (set by embedding)
        - chunk_ids: list                (set by vector indexing)
        - validation_passed: bool        (set by retrieval validation)
        - pipeline_report: dict          (set by structured output)
        - errors: list                   (accumulated by any failing step)
        - step_results: dict             (timing and status per step)
    """
    pass


class PipelineStep(ABC):
    """Abstract base class for all pipeline steps."""

    def __init__(self):
        self.step_name = self.__class__.__name__
        self.phase = "unknown"

    @abstractmethod
    async def process(self, context: PipelineContext) -> PipelineContext:
        """
        Execute the step's logic.
        Read inputs from context, write outputs back to context, return context.
        """
        pass

    async def execute(self, context: PipelineContext) -> PipelineContext:
        """
        Wrapper that adds logging, timing, and error handling around process().
        """
        logger.info(
            "pipeline_step_start",
            step=self.step_name,
            phase=self.phase,
            document_id=context.get("document_id", "unknown")
        )

        start_time = time.time()
        step_result = {"step": self.step_name, "phase": self.phase, "status": "running"}

        try:
            context = await self.process(context)
            duration = time.time() - start_time
            step_result["status"] = "completed"
            step_result["duration_seconds"] = round(duration, 3)

            logger.info(
                "pipeline_step_complete",
                step=self.step_name,
                phase=self.phase,
                duration=f"{duration:.3f}s"
            )

        except Exception as e:
            duration = time.time() - start_time
            step_result["status"] = "failed"
            step_result["duration_seconds"] = round(duration, 3)
            step_result["error"] = str(e)

            # Accumulate errors but don't crash the pipeline
            if "errors" not in context:
                context["errors"] = []
            context["errors"].append({
                "step": self.step_name,
                "error": str(e),
                "phase": self.phase
            })

            logger.error(
                "pipeline_step_failed",
                step=self.step_name,
                phase=self.phase,
                error=str(e),
                exc_info=True
            )

        # Record step result
        if "step_results" not in context:
            context["step_results"] = {}
        context["step_results"][self.step_name] = step_result

        return context
