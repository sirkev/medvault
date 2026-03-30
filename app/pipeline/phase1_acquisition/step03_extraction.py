"""
Step 03: Extraction / OCR

Phase 1: ACQUISITION
What: Convert binary files to raw text. PyMuPDF for PDFs, python-docx for DOCX, direct decode for TXT.
Why:  Everything downstream operates on text. Poor extraction = poor everything else.
"""

import io
from app.pipeline.base import PipelineStep, PipelineContext
from app.db.repositories.document_repo import DocumentRepository
from app.core.logging import get_logger

logger = get_logger(__name__)


def extract_txt(file_bytes: bytes) -> tuple:
    """Decode plain text file."""
    text = file_bytes.decode("utf-8")
    return text, "text_direct", 1.0


def extract_pdf(file_bytes: bytes) -> tuple:
    """Extract text from PDF using PyMuPDF."""
    import fitz
    text_parts = []
    with fitz.open(stream=file_bytes, filetype="pdf") as doc:
        for page in doc:
            text_parts.append(page.get_text())
    text = "\n".join(text_parts)
    confidence = 1.0 if text.strip() else 0.0
    return text, "pymupdf", confidence


def extract_docx(file_bytes: bytes) -> tuple:
    """Extract text from DOCX using python-docx."""
    from docx import Document
    doc = Document(io.BytesIO(file_bytes))
    text = "\n".join([para.text for para in doc.paragraphs if para.text.strip()])
    return text, "python_docx", 1.0


EXTRACTORS = {
    "text/plain": extract_txt,
    "application/pdf": extract_pdf,
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": extract_docx,
}


class Extraction(PipelineStep):
    """Extracts raw text from the staged document."""

    def __init__(self, document_repo: DocumentRepository):
        super().__init__()
        self.phase = "acquisition"
        self.doc_repo = document_repo

    async def process(self, context: PipelineContext) -> PipelineContext:
        # Skip if duplicate
        if context.get("is_duplicate"):
            logger.info("extraction_skipped_duplicate", document_id=context["document_id"])
            return context

        content_type = context["content_type"]
        file_bytes = context["file_bytes"]
        filename = context.get("filename", "unknown")

        extractor = EXTRACTORS.get(content_type)
        if not extractor:
            raise ValueError(f"No extractor for content type: {content_type}")

        text, method, confidence = extractor(file_bytes)

        if not text.strip():
            raise ValueError(
                f"No text content extracted from '{filename}'. "
                f"The file may be scanned/image-based (OCR not available)."
            )

        # --- Persist raw text to DocumentSource ---
        source = self.doc_repo.get_source(context["document_id"])
        if source:
            source.raw_text = text
            source.extraction_method = method
            source.extraction_confidence = confidence
            self.doc_repo.update_source(source)

        context["raw_text"] = text
        context["extraction_method"] = method
        context["extraction_confidence"] = confidence

        logger.info(
            "extraction_complete",
            filename=filename,
            method=method,
            confidence=confidence,
            chars=len(text)
        )

        return context
