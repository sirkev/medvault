"""
Pipeline Repository — CRUD for PipelineRun and ValidationResult.
"""

from sqlmodel import Session, select
from app.models.pipeline import PipelineRun, ValidationResult
from app.models.enums import PipelineStatus
from typing import List, Optional
from datetime import datetime


class PipelineRepository:
    def __init__(self, db: Session):
        self.db = db

    def create_run(self, run: PipelineRun) -> PipelineRun:
        self.db.add(run)
        self.db.commit()
        self.db.refresh(run)
        return run

    def get_run(self, run_id: str) -> Optional[PipelineRun]:
        return self.db.get(PipelineRun, run_id)

    def update_run(self, run: PipelineRun):
        self.db.add(run)
        self.db.commit()
        self.db.refresh(run)

    def complete_run(self, run_id: str, status: PipelineStatus, chunks_created: int = 0,
                     errors_count: int = 0, phase_results: dict = None,
                     validation_scores: dict = None, duration: float = None):
        run = self.get_run(run_id)
        if run:
            run.status = status
            run.chunks_created = chunks_created
            run.errors_count = errors_count
            run.phase_results = phase_results
            run.validation_scores = validation_scores
            run.duration_seconds = duration
            run.completed_at = datetime.utcnow()
            self.db.add(run)
            self.db.commit()

    def list_runs(self, document_id: Optional[str] = None, limit: int = 20) -> List[PipelineRun]:
        statement = select(PipelineRun)
        if document_id:
            statement = statement.where(PipelineRun.document_id == document_id)
        statement = statement.order_by(PipelineRun.started_at.desc()).limit(limit)
        return self.db.exec(statement).all()

    def add_validation_result(self, result: ValidationResult):
        self.db.add(result)
        self.db.commit()

    def get_validation_results(self, run_id: str) -> List[ValidationResult]:
        statement = select(ValidationResult).where(
            ValidationResult.pipeline_run_id == run_id
        )
        return self.db.exec(statement).all()
