"""
CareWise AI API Router — All endpoints.
"""

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlmodel import Session, select, func
from app.db.session import get_db
from app.db.repositories.chunk_repo import ChunkRepository
from app.db.repositories.document_repo import DocumentRepository
from app.db.repositories.pipeline_repo import PipelineRepository
from app.db.repositories.chat_repo import ChatRepository
from app.services.rag_service import RAGService
from app.services.agent_service import AgentService
from app.services.pipeline_orchestrator import PipelineOrchestrator
from app.models.care import Company, Branch, Employee, Client, QCIncident
from app.models.enums import IncidentStatus, DocumentStatus
from app.models.document import DocumentSource
from app.models.chunk import Chunk
from app.schemas.api_models import (
    ChatRequest, ChatResponse,
    IngestRequest, IngestResponse, UploadResponse,
    StatsResponse,
    DocumentResponse, DocumentDetailResponse,
    PipelineRunResponse, PipelineReportResponse,
    SearchRequest, SearchResponse, SearchResult,
    SessionResponse, MessageResponse,
)
from typing import List

router = APIRouter()


# --- Dependency Factories ---

def get_chat_repo(db: Session = Depends(get_db)) -> ChatRepository:
    return ChatRepository(db)


def get_chunk_repo(db: Session = Depends(get_db)) -> ChunkRepository:
    return ChunkRepository(db)


def get_doc_repo(db: Session = Depends(get_db)) -> DocumentRepository:
    return DocumentRepository(db)


def get_rag_service(db: Session = Depends(get_db)) -> RAGService:
    return RAGService(ChunkRepository(db))


def get_agent_service(db: Session = Depends(get_db)) -> AgentService:
    rag = RAGService(ChunkRepository(db))
    chat_repo = ChatRepository(db)
    return AgentService(rag, chat_repo)


def get_pipeline(db: Session = Depends(get_db)) -> PipelineOrchestrator:
    return PipelineOrchestrator(db)


# ============================================================
# STATS
# ============================================================

@router.get("/stats", response_model=StatsResponse)
async def get_stats(db: Session = Depends(get_db)):
    """Get core metrics for the CareWise AI Dashboard."""
    try:
        companies = db.exec(select(func.count(Company.id))).one()
        branches = db.exec(select(func.count(Branch.id))).one()
        employees = db.exec(select(func.count(Employee.id))).one()
        clients = db.exec(select(func.count(Client.id))).one()
        active_incidents = db.exec(
            select(func.count(QCIncident.id))
            .where(QCIncident.status != IncidentStatus.RESOLVED)
        ).one()
        documents = db.exec(
            select(func.count(DocumentSource.id))
            .where(DocumentSource.status == DocumentStatus.ACTIVE)
        ).one()
        chunks = db.exec(select(func.count(Chunk.id))).one()

        return StatsResponse(
            companies=companies, branches=branches, employees=employees,
            clients=clients, active_incidents=active_incidents,
            documents=documents, chunks=chunks
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================
# CHAT (Agentic RAG)
# ============================================================

@router.post("/chat", response_model=ChatResponse)
async def chat_with_agent(request: ChatRequest, agent: AgentService = Depends(get_agent_service)):
    """Interact with CareWise AI AI agent. Pass session_id to continue a conversation."""
    try:
        response_text, session_id = await agent.chat(
            request.message,
            session_id=request.session_id,
            history=request.history,
            model_name=request.model
        )
        return ChatResponse(response=response_text, session_id=session_id)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================
# DOCUMENT UPLOAD & PIPELINE
# ============================================================

@router.post("/documents/upload", response_model=UploadResponse)
async def upload_document(
    file: UploadFile = File(...),
    pipeline: PipelineOrchestrator = Depends(get_pipeline)
):
    """Upload a document and run the full 15-step pipeline."""
    try:
        file_bytes = await file.read()
        report = await pipeline.run(
            file_bytes=file_bytes,
            filename=file.filename,
            content_type=file.content_type or "application/octet-stream",
        )
        return UploadResponse(
            document_id=report.get("document_id", ""),
            filename=file.filename,
            status=report.get("status", "unknown"),
            chunks_created=report.get("chunks_created", 0),
            is_duplicate=report.get("is_duplicate", False),
            message=f"Pipeline completed: {report.get('chunks_created', 0)} chunks created."
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/documents", response_model=List[DocumentResponse])
async def list_documents(doc_repo: DocumentRepository = Depends(get_doc_repo)):
    """List all ingested documents."""
    sources = doc_repo.list_sources(limit=100)
    return [
        DocumentResponse(
            id=s.id, filename=s.filename, content_type=s.content_type,
            version=s.version, status=s.status.value if hasattr(s.status, 'value') else s.status,
            uploaded_by=s.uploaded_by, file_size_bytes=s.file_size_bytes,
            extraction_method=s.extraction_method, created_at=s.created_at
        )
        for s in sources
    ]


@router.get("/documents/{document_id}", response_model=DocumentDetailResponse)
async def get_document_detail(
    document_id: str,
    doc_repo: DocumentRepository = Depends(get_doc_repo),
    chunk_repo: ChunkRepository = Depends(get_chunk_repo),
):
    """Get detailed info about a specific document."""
    source = doc_repo.get_source(document_id)
    if not source:
        raise HTTPException(status_code=404, detail="Document not found.")

    metadata = doc_repo.get_metadata(document_id)
    citations = doc_repo.get_citations(document_id)
    structures = doc_repo.get_structures(document_id)
    chunks_count = chunk_repo.count_by_document(document_id)

    return DocumentDetailResponse(
        id=source.id, filename=source.filename, content_type=source.content_type,
        version=source.version, status=source.status.value if hasattr(source.status, 'value') else source.status,
        uploaded_by=source.uploaded_by, file_size_bytes=source.file_size_bytes,
        extraction_method=source.extraction_method, created_at=source.created_at,
        metadata={m.key: m.value for m in metadata},
        citations_count=len(citations),
        chunks_count=chunks_count,
        structures_count=len(structures),
    )


# ============================================================
# PIPELINE RUNS
# ============================================================

@router.get("/pipeline/runs", response_model=List[PipelineRunResponse])
async def list_pipeline_runs(db: Session = Depends(get_db)):
    """List recent pipeline runs."""
    repo = PipelineRepository(db)
    runs = repo.list_runs(limit=20)
    return [
        PipelineRunResponse(
            id=r.id, document_id=r.document_id,
            status=r.status.value if hasattr(r.status, 'value') else r.status,
            chunks_created=r.chunks_created, errors_count=r.errors_count,
            duration_seconds=r.duration_seconds,
            started_at=r.started_at, completed_at=r.completed_at,
        )
        for r in runs
    ]


# ============================================================
# SEARCH (RAG Retrieval)
# ============================================================

@router.post("/search", response_model=SearchResponse)
async def search_knowledge_base(
    request: SearchRequest,
    chunk_repo: ChunkRepository = Depends(get_chunk_repo),
    rag: RAGService = Depends(get_rag_service),
):
    """Search the vector knowledge base with optional document filtering."""
    import google.generativeai as genai
    from app.core.config import settings

    genai.configure(api_key=settings.GOOGLE_API_KEY)
    query_embedding = genai.embed_content(
        model=settings.EMBEDDING_MODEL,
        content=request.query,
        task_type="retrieval_query"
    )["embedding"]

    if request.document_ids:
        chunks = chunk_repo.search_similar_filtered(
            query_embedding, document_ids=request.document_ids, limit=request.limit
        )
    else:
        chunks = chunk_repo.search_similar(query_embedding, limit=request.limit)

    results = [
        SearchResult(
            chunk_id=c.id, content=c.content,
            section_heading=c.section_heading,
            document_id=c.document_id,
            metadata=c.metadata
        )
        for c in chunks
    ]

    return SearchResponse(
        query=request.query,
        results=results,
        total_results=len(results)
    )


# ============================================================
# INGESTION (Simple RAG ingest — backwards compatibility)
# ============================================================

@router.post("/ingest", response_model=IngestResponse)
async def ingest_content(request: IngestRequest, rag: RAGService = Depends(get_rag_service)):
    """Ingest text content directly into the knowledge base (bypasses pipeline)."""
    try:
        chunks = await rag.ingest_text(request.text, request.source)
        return IngestResponse(
            chunks_created=chunks,
            message=f"Successfully ingested content from {request.source}."
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================
# SESSION MANAGEMENT
# ============================================================

@router.get("/sessions", response_model=List[SessionResponse])
async def list_sessions(chat_repo: ChatRepository = Depends(get_chat_repo)):
    """List all chat sessions."""
    sessions = chat_repo.list_sessions()
    return [SessionResponse(
        id=s.id, title=s.title, created_at=s.created_at, updated_at=s.updated_at
    ) for s in sessions]


@router.get("/sessions/{session_id}/messages", response_model=List[MessageResponse])
async def get_session_messages(session_id: str, chat_repo: ChatRepository = Depends(get_chat_repo)):
    """Get all messages for a specific chat session."""
    session = chat_repo.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found.")
    messages = chat_repo.get_messages(session_id)
    return [MessageResponse(
        id=m.id, role=m.role, content=m.content, created_at=m.created_at
    ) for m in messages]


@router.delete("/sessions/{session_id}")
async def delete_session(session_id: str, chat_repo: ChatRepository = Depends(get_chat_repo)):
    """Delete a chat session and all its messages."""
    deleted = chat_repo.delete_session(session_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Session not found.")
    return {"message": f"Session {session_id} deleted."}
