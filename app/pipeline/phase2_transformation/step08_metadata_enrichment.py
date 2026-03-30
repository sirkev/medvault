"""
Step 08: Metadata Enrichment

Phase 2: TRANSFORMATION
What: Auto-tag document with derived metadata — type, specialty, key entities, framework type.
Why:  Enables filtered retrieval. A CQC query should not search drug formularies.
"""

import re
from typing import List
from app.pipeline.base import PipelineStep, PipelineContext
from app.models.document import DocumentMetadata
from app.db.repositories.document_repo import DocumentRepository
from app.core.logging import get_logger

logger = get_logger(__name__)

# Document type indicators (keyword -> classification)
DOC_TYPE_INDICATORS = {
    "guideline": ["guideline", "guidance", "best practice", "recommended"],
    "protocol": ["protocol", "procedure", "standard operating"],
    "framework": ["framework", "regulation", "requirement", "compliance", "cqc", "kloe"],
    "formulary": ["formulary", "medication", "drug list", "prescription"],
    "policy": ["policy", "terms", "governance"],
    "care_plan": ["care plan", "support plan", "individual plan"],
    "incident_report": ["incident", "accident", "near miss", "safeguarding"],
}

# Medical specialty indicators
SPECIALTY_INDICATORS = {
    "general_care": ["personal care", "domiciliary", "residential", "home care"],
    "mental_health": ["mental health", "dementia", "cognitive", "psychiatric"],
    "cardiology": ["cardiac", "heart", "cardiovascular", "blood pressure"],
    "medication_management": ["medication", "prescribing", "dosage", "pharmacy"],
    "safeguarding": ["safeguarding", "abuse", "neglect", "protection"],
    "infection_control": ["infection", "hygiene", "ppe", "sterilisation"],
}


class MetadataEnrichment(PipelineStep):
    """Classifies document type, specialty, and extracts key entities."""

    def __init__(self, document_repo: DocumentRepository):
        super().__init__()
        self.phase = "transformation"
        self.doc_repo = document_repo

    async def process(self, context: PipelineContext) -> PipelineContext:
        if context.get("is_duplicate"):
            return context

        text = context.get("normalized_text", "")
        document_id = context["document_id"]
        filename = context.get("filename", "")

        if not text:
            return context

        metadata_entries = []
        text_lower = text.lower()

        # 1. Classify document type
        doc_type, doc_type_confidence = self._classify_document_type(text_lower, filename)
        metadata_entries.append(DocumentMetadata(
            document_id=document_id,
            key="document_type",
            value=doc_type,
            value_type="string",
            confidence=doc_type_confidence
        ))

        # 2. Detect medical specialty
        specialty, spec_confidence = self._detect_specialty(text_lower)
        metadata_entries.append(DocumentMetadata(
            document_id=document_id,
            key="specialty",
            value=specialty,
            value_type="string",
            confidence=spec_confidence
        ))

        # 3. Count approximate word count
        word_count = len(text.split())
        metadata_entries.append(DocumentMetadata(
            document_id=document_id,
            key="word_count",
            value=str(word_count),
            value_type="integer",
            confidence=1.0
        ))

        # 4. Detect if it's a regulatory framework
        is_framework = doc_type == "framework"
        metadata_entries.append(DocumentMetadata(
            document_id=document_id,
            key="is_regulatory_framework",
            value=str(is_framework).lower(),
            value_type="boolean",
            confidence=doc_type_confidence
        ))

        # 5. Extract key entity mentions (simple keyword spotting)
        entities = self._extract_key_entities(text_lower)
        if entities:
            metadata_entries.append(DocumentMetadata(
                document_id=document_id,
                key="key_entities",
                value=", ".join(entities[:20]),  # Limit to 20
                value_type="json",
                confidence=0.7
            ))

        # Persist
        self.doc_repo.add_metadata(metadata_entries)
        context["metadata_entries"] = metadata_entries

        logger.info(
            "metadata_enrichment_complete",
            document_id=document_id,
            doc_type=doc_type,
            specialty=specialty,
            word_count=word_count,
            entities_count=len(entities) if entities else 0
        )

        return context

    def _classify_document_type(self, text_lower: str, filename: str) -> tuple:
        """Classify document type by keyword frequency."""
        scores = {}
        for doc_type, keywords in DOC_TYPE_INDICATORS.items():
            score = sum(text_lower.count(kw) for kw in keywords)
            # Boost if keyword in filename
            for kw in keywords:
                if kw in filename.lower():
                    score += 5
            scores[doc_type] = score

        if not scores or max(scores.values()) == 0:
            return "unknown", 0.3

        best_type = max(scores, key=scores.get)
        max_score = scores[best_type]
        confidence = min(1.0, max_score / 10)  # Rough confidence scaling
        return best_type, round(confidence, 2)

    def _detect_specialty(self, text_lower: str) -> tuple:
        """Detect medical specialty by keyword frequency."""
        scores = {}
        for specialty, keywords in SPECIALTY_INDICATORS.items():
            score = sum(text_lower.count(kw) for kw in keywords)
            scores[specialty] = score

        if not scores or max(scores.values()) == 0:
            return "general", 0.3

        best = max(scores, key=scores.get)
        confidence = min(1.0, scores[best] / 8)
        return best, round(confidence, 2)

    def _extract_key_entities(self, text_lower: str) -> List[str]:
        """Simple keyword-based entity extraction."""
        entity_patterns = [
            r"\b(cqc|care quality commission)\b",
            r"\b(safeguarding)\b",
            r"\b(medication management)\b",
            r"\b(risk assessment)\b",
            r"\b(infection control)\b",
            r"\b(manual handling)\b",
            r"\b(mental capacity)\b",
            r"\b(duty of candour)\b",
            r"\b(whistleblowing)\b",
            r"\b(data protection|gdpr)\b",
        ]

        entities = set()
        for pattern in entity_patterns:
            if re.search(pattern, text_lower):
                match = re.search(pattern, text_lower)
                entities.add(match.group(0))

        return sorted(entities)
