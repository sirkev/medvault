"""
Enumerations shared across CareWise AI models.
"""

from enum import Enum


# --- Care Enums (Imported from curriculo-rag-agent) ---

class BranchStatus(str, Enum):
    OPERATING = "Operating"
    CLOSED = "Closed"


class ClientStatus(str, Enum):
    ACTIVE = "Active"
    INACTIVE = "Inactive"


class ShiftStatus(str, Enum):
    SCHEDULED = "Scheduled"
    COMPLETED = "Completed"
    CANCELLED = "Cancelled"


class IncidentSeverity(str, Enum):
    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"
    CRITICAL = "Critical"


class IncidentStatus(str, Enum):
    OPEN = "Open"
    UNDER_INVESTIGATION = "Under Investigation"
    RESOLVED = "Resolved"


# --- Document Pipeline Enums ---

class DocumentStatus(str, Enum):
    """Lifecycle status of a document source."""
    PENDING = "Pending"          # Uploaded, not yet processed
    PROCESSING = "Processing"    # Pipeline is running
    ACTIVE = "Active"            # Successfully processed, vectors indexed
    FAILED = "Failed"            # Pipeline failed
    RETIRED = "Retired"          # Superseded by a newer version


class ElementType(str, Enum):
    """Types of structural elements detected in a document."""
    HEADING = "heading"
    PARAGRAPH = "paragraph"
    TABLE = "table"
    LIST = "list"
    FOOTNOTE = "footnote"
    CITATION = "citation"
    CODE_BLOCK = "code_block"
    UNKNOWN = "unknown"


class PipelineStatus(str, Enum):
    """Status of a pipeline run."""
    RUNNING = "Running"
    COMPLETED = "Completed"
    FAILED = "Failed"
    PARTIAL = "Partial"  # Some steps succeeded, some failed


class HashType(str, Enum):
    """Types of hashes used for deduplication."""
    SHA256 = "sha256"
    SIMHASH = "simhash"
