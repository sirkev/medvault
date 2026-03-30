"""
Step 01: Raw Document Intake

Phase 1: ACQUISITION
What: Accept documents via upload, validate format and size, stage for processing.
Why:  The entry point must reject corrupt/unsupported files early before wasting compute.
"""

import hashlib
from app.pipeline.base import PipelineStep, PipelineContext
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

# Allowed MIME types
ALLOWED_TYPES = {
    "text/plain": [".txt"],
    "application/pdf": [".pdf"],
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": [".docx"],
}


class RawDocumentIntake(PipelineStep):
    """Validates and stages an incoming document for pipeline processing."""

    def __init__(self):
        super().__init__()
        self.phase = "acquisition"

    async def process(self, context: PipelineContext) -> PipelineContext:
        file_bytes = context.get("file_bytes")
        filename = context.get("filename", "unknown")
        content_type = context.get("content_type", "application/octet-stream")

        if not file_bytes:
            raise ValueError("No file content provided.")

        # --- Validate file size ---
        file_size = len(file_bytes)
        max_size = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
        if file_size > max_size:
            raise ValueError(
                f"File '{filename}' is {file_size / (1024*1024):.1f}MB, "
                f"exceeds limit of {settings.MAX_UPLOAD_SIZE_MB}MB."
            )

        # --- Resolve content type from extension if generic ---
        if content_type == "application/octet-stream":
            ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
            ext_map = {
                "pdf": "application/pdf",
                "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                "txt": "text/plain",
            }
            content_type = ext_map.get(ext, content_type)

        # --- Validate content type ---
        if content_type not in ALLOWED_TYPES:
            raise ValueError(
                f"Unsupported file type: '{content_type}'. "
                f"Supported: {', '.join(ALLOWED_TYPES.keys())}"
            )

        # --- Compute content hash for dedup ---
        content_hash = hashlib.sha256(file_bytes).hexdigest()

        # --- Stage results into context ---
        context["content_type"] = content_type
        context["content_hash"] = content_hash
        context["file_size_bytes"] = file_size

        logger.info(
            "intake_complete",
            filename=filename,
            content_type=content_type,
            size_bytes=file_size,
            hash=content_hash[:12]
        )

        return context
