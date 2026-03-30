# CareWise AI — Healthcare & Compliance Intelligence Platform

A production-grade document-to-vector pipeline with agentic RAG, built for healthcare compliance management.

## 🚀 The Mission

CareWise AI helps healthcare professionals:

1. **Ingest** clinical guidelines, compliance frameworks (e.g. CQC), and care protocols into a vector knowledge base.
2. **Onboard** employees, clients, and staff with structured care data.
3. **Check Readiness** against regulatory frameworks by cross-referencing live branch/incident data with indexed compliance requirements.
4. **Chat** with an AI agent that can reason across both unstructured documents and structured operational data.

## 🛠️ The Stack

- **FastAPI**: Web framework for the API.
- **PostgreSQL + pgvector**: Database with vector similarity search.
- **Google Gemini**: Embeddings (gemini-embedding-001) and LLM reasoning.
- **Next.js (React)**: Frontend dashboard.
- **Docker Compose**: Container orchestration.
- **Alembic**: Database migrations.

## 📂 Architecture (Layered + Pipeline)

```
carewise-ai/
├── app/
│   ├── api/           # Controller Layer — FastAPI routes
│   ├── services/      # Service Layer — Business logic, agent, search
│   ├── pipeline/      # Pipeline Engine — The 15-step document processor
│   │   ├── phase1_acquisition/
│   │   ├── phase2_transformation/
│   │   └── phase3_indexing/
│   ├── db/repositories/  # DAO Layer — Database operations
│   ├── models/        # SQLModel database table definitions
│   ├── schemas/       # Pydantic DTOs for API request/response
│   └── core/          # Config, logging, shared utilities
├── alembic/           # Database migrations
├── data/samples/      # Sample healthcare documents
├── scripts/           # Seed data and CLI tools
├── services/          # Docker Compose
├── tests/             # Unit and integration tests
└── web/               # Next.js frontend
```

---

## 🔬 The Document-to-Vector Pipeline

The pipeline converts raw documents into semantically searchable vectors through **15 steps** organized into **3 phases**.

### Why 3 Phases?

Each phase has a distinct responsibility boundary. This separation means:
- If the **embedding model** changes → only Phase 3 reruns.
- If the **OCR engine** improves → only Phase 1 reruns.
- If **cleaning rules** are updated → only Phase 2 reruns.

This is critical for production maintainability and cost efficiency.

### Phase 1: ACQUISITION
*"The Mailroom" — Receive, register, and open the document.*

| Step | Name | What It Does | Why We Need It |
|------|------|-------------|----------------|
| 1 | **Raw Document Intake** | Accept documents via API upload (TXT, PDF, DOCX). Validate format and stage for processing. | Entry point must reject corrupt/unsupported files early before wasting compute. |
| 2 | **Source Registration & Versioning** | Record origin (who, when, where), assign a content hash (SHA-256), and link versions if the same source is re-uploaded. | Healthcare provenance is non-negotiable. Enables incremental re-processing and audit trails. |
| 3 | **Extraction / OCR** | Convert binary files to raw text. PyMuPDF for PDFs, python-docx for DOCX, Tesseract OCR for scanned images. | Everything downstream operates on text. Poor extraction = poor everything else. |

### Phase 2: TRANSFORMATION
*"The Laboratory" — Clean, analyze, and prepare the specimen.*

| Step | Name | What It Does | Why We Need It |
|------|------|-------------|----------------|
| 4 | **Cleaning** | Remove noise: repeated headers/footers, page numbers, watermarks, excessive whitespace, broken Unicode. | Noise dilutes embedding quality. Repeated "Page X of Y" wastes embedding capacity. |
| 5 | **Normalization** | Standardize encoding (UTF-8), collapse synonyms, normalize dates and medical abbreviations. | Prevents concept fragmentation — "Dr." and "Doctor" should not scatter across distant embeddings. |
| 6 | **Structure Detection** | Identify headings, sections, paragraphs, tables, lists and their hierarchy. | A CQC framework has sections like "Safe", "Effective", "Caring". Chunking must respect these boundaries. |
| 7 | **Citation Preservation** | Extract references, footnotes, cross-references. Map content to exact positions (page, line) in the original. | Every compliance claim must be traceable to its source document and exact location. |
| 8 | **Metadata Enrichment** | Auto-tag with document type, medical specialty, key entities (drug names, conditions), framework type. | Enables filtered retrieval — a cardiology query should not search oncology protocols. |
| 9 | **Dedupe / Lineage Checks** | Check for exact duplicates (SHA-256) and near-duplicates (SimHash). Maintain version lineage chains. | Duplicates dilute retrieval quality. Lineage ensures we query the latest framework version. |

### Phase 3: INDEXING & VALIDATION
*"The Pharmacy" — Package, shelve, and quality-check.*

| Step | Name | What It Does | Why We Need It |
|------|------|-------------|----------------|
| 10 | **Structure-Aware Chunking** | Split text respecting structural boundaries. Never break mid-sentence, mid-table, or mid-section. 10-15% overlap at boundaries. | Fixed-size chunking produces semantically incoherent chunks. Structure-aware keeps meaning intact. |
| 11 | **Chunk Metadata Enrichment** | Attach parent section heading, document source, page range, chunk position, neighbor chunk IDs. | The LLM needs context beyond raw text. "This is from Section 3.2: Dosage Guidelines" is far more useful. |
| 12 | **Embedding** | Convert chunks to 3072-dimension vectors using Gemini `models/gemini-embedding-001`. | Vectors enable semantic similarity search — finding content by meaning, not keywords. |
| 13 | **Vector Indexing** | Store in PostgreSQL pgvector with HNSW index for fast approximate nearest neighbor search. | Without HNSW, similarity search is O(n) brute-force — unacceptable at scale. |
| 14 | **Retrieval Validation** | Run test queries against new vectors. Compute recall@K. Flag if quality drops below threshold. | Quality gate. Bad OCR or chunking can silently degrade the system for months without this. |
| 15 | **Structured Interpretation Output** | Produce JSON report: documents processed, chunks created, validation scores, errors, timing. | Operators need a machine-readable "receipt" for monitoring, alerting, and audit. |

---

## 🗄️ Database Design

The database combines **operational care data** (imported from curriculo-rag-agent) with the **document pipeline schema**:

### Operational Tables (Imported)
- `company` — Healthcare organizations
- `branch` — Regional branches/locations
- `employee` — Staff members
- `client` — Service users/patients
- `care_plan` — Client care plans
- `shift` — Employee shift schedules
- `qcincident` — Quality/compliance incidents
- `chat_sessions` / `chat_messages` — Conversation memory

### Document Pipeline Tables (New)
- `document_sources` — Source documents with versioning and content hashes
- `document_structures` — Detected structural elements (headings, sections, tables)
- `document_citations` — Extracted references with position mapping
- `document_metadata` — Key-value metadata tags with confidence scores
- `chunks` — Text chunks with pgvector embeddings and linked-list pointers
- `pipeline_runs` — Audit trail of pipeline executions per document
- `validation_results` — Retrieval quality scores per pipeline run
- `dedup_hashes` — Multiple hash types for deduplication

### Key Design Decisions

| Decision | Rationale |
|----------|-----------|
| **UUIDs for document IDs** | Supports distributed ingestion without ID coordination. |
| **Separate `document_structures` table** | Structure detection can be recomputed independently when the algorithm improves. |
| **Key-value `document_metadata`** | Healthcare documents have wildly varying metadata. Fixed schema would be too rigid. |
| **Content hashes on both sources and chunks** | Source-level for file dedup. Chunk-level for skipping re-embedding unchanged chunks. |
| **Linked-list chunk pointers** | Enables context window expansion — show neighboring chunks for broader context. |
| **Self-referencing version chain** | Simple `parent_version_id` avoids a separate versioning table. `status` marks ACTIVE vs RETIRED. |

---

## ⚙️ Setup

### 1. Environment Variables

Create a `.env` file in the root directory:

```env
GOOGLE_API_KEY=your_gemini_api_key_here
DATABASE_URL=postgresql://postgres:postgres@localhost:5450/carewise_db
```

### 2. Install Dependencies

```bash
poetry install
```

### 3. Start Services

```bash
cd services && docker compose up -d
```

### 4. Run Migrations

```bash
poetry run alembic upgrade head
```

### 5. Seed Test Data

```bash
poetry run python scripts/seed_data.py
```

## 🛠️ Commands

- **Start the Server**: `poetry run uvicorn app.main:app --reload`
- **Run Tests**: `poetry run pytest`
- **Start All (Docker)**: `cd services && docker compose up --build`
