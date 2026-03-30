"""
API Schemas — Request/Response DTOs for all CareWise AI endpoints.
"""

from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime


# --- Chat ---

class ChatRequest(BaseModel):
    message: str
    session_id: Optional[str] = None
    history: Optional[List[dict]] = None
    model: Optional[str] = None


class ChatResponse(BaseModel):
    response: str
    session_id: Optional[str] = None


# --- Documents ---

class DocumentResponse(BaseModel):
    id: str
    filename: str
    content_type: str
    version: int
    status: str
    uploaded_by: Optional[str] = None
    file_size_bytes: Optional[int] = None
    extraction_method: Optional[str] = None
    created_at: datetime


class DocumentDetailResponse(DocumentResponse):
    metadata: dict = {}
    citations_count: int = 0
    chunks_count: int = 0
    structures_count: int = 0


# --- Pipeline ---

class PipelineReportResponse(BaseModel):
    pipeline_run_id: Optional[str] = None
    document_id: str
    filename: str
    status: str
    is_duplicate: bool = False
    chunks_created: int = 0
    errors_count: int = 0
    errors: List[dict] = []
    validation_passed: Optional[bool] = None
    total_duration_seconds: Optional[float] = None


class PipelineRunResponse(BaseModel):
    id: str
    document_id: str
    status: str
    chunks_created: int = 0
    errors_count: int = 0
    duration_seconds: Optional[float] = None
    started_at: datetime
    completed_at: Optional[datetime] = None


# --- Search ---

class SearchRequest(BaseModel):
    query: str
    limit: int = 5
    document_ids: Optional[List[str]] = None
    include_neighbors: bool = False


class SearchResult(BaseModel):
    chunk_id: int
    content: str
    section_heading: Optional[str] = None
    document_id: str
    score: Optional[float] = None
    metadata: Optional[dict] = None


class SearchResponse(BaseModel):
    query: str
    results: List[SearchResult]
    total_results: int


# --- Ingestion ---

class IngestRequest(BaseModel):
    text: str
    source: str


class IngestResponse(BaseModel):
    chunks_created: int
    message: str


class UploadResponse(BaseModel):
    document_id: str
    filename: str
    status: str
    chunks_created: int
    is_duplicate: bool = False
    message: str


# --- Stats ---

class StatsResponse(BaseModel):
    companies: int
    branches: int
    employees: int
    clients: int
    active_incidents: int
    documents: int
    chunks: int


# --- Session ---

class SessionResponse(BaseModel):
    id: str
    title: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class MessageResponse(BaseModel):
    id: int
    role: str
    content: str
    created_at: datetime
