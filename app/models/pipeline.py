"""
Pipeline Models — New for CareWise AI.
Tracks pipeline execution runs and retrieval validation results.
"""

from typing import Optional, List
from sqlmodel import SQLModel, Field, Relationship, Column, Text, JSON
from datetime import datetime
from app.models.enums import PipelineStatus
import uuid


class PipelineRun(SQLModel, table=True):
    """
    Audit trail record for a single execution of the 15-step pipeline on a document.
    """
    __tablename__ = "pipeline_runs"

    id: str = Field(
        default_factory=lambda: str(uuid.uuid4()),
        primary_key=True
    )
    document_id: str = Field(foreign_key="document_sources.id", index=True)
    status: PipelineStatus = Field(default=PipelineStatus.RUNNING)

    phase_results: Optional[dict] = Field(
        default=None,
        sa_column=Column(JSON, nullable=True)
    )

    chunks_created: int = Field(default=0)
    errors_count: int = Field(default=0)
    validation_scores: Optional[dict] = Field(
        default=None,
        sa_column=Column(JSON, nullable=True)
    )
    duration_seconds: Optional[float] = Field(default=None)

    started_at: datetime = Field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = Field(default=None)

    validation_results: List["ValidationResult"] = Relationship(back_populates="pipeline_run")


class ValidationResult(SQLModel, table=True):
    """
    Individual validation query result from retrieval validation (Step 14).
    """
    __tablename__ = "validation_results"

    id: Optional[int] = Field(default=None, primary_key=True)
    pipeline_run_id: str = Field(foreign_key="pipeline_runs.id", index=True)
    query: str = Field(sa_column=Column(Text))
    expected_sources: Optional[dict] = Field(
        default=None,
        sa_column=Column(JSON, nullable=True)
    )
    actual_sources: Optional[dict] = Field(
        default=None,
        sa_column=Column(JSON, nullable=True)
    )
    recall_at_k: Optional[float] = Field(default=None)
    precision_at_k: Optional[float] = Field(default=None)
    passed: bool = Field(default=False)

    pipeline_run: PipelineRun = Relationship(back_populates="validation_results")
