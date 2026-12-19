# Multimodal Hybrid RAG Research Assistant

A local-first document research application with semantic and keyword retrieval.
The React UI uploads files to a FastAPI service; CPU-local parsers and Ollama
embeddings index source-aware chunks in persistent ChromaDB and SQLite FTS5. Search
uses configurable weighted Reciprocal Rank Fusion (RRF). Answer generation uses a
compatible cloud API by default or local Ollama when configured.

See the [implemented architecture diagram](chat1/sih-25231-rag/docs/architecture.md),
[backend API guide](chat1/sih-25231-rag/README.md), and
[detailed project guide PDF](docs/Hybrid_RAG_Project_Guide.pdf).

## What it supports

- **PDF:** page-wise text extraction; Tesseract OCR only for pages with little
  extractable text.
- **DOCX:** paragraph and table-row extraction with section/row citations.
- **CSV/XLSX:** column-aware row groups, with CSV streaming and XLSX read-only
  worksheet iteration; citations identify sheet and row range.
- **PNG/JPG/JPEG:** local Tesseract OCR. Optional cloud visual descriptions are
  disabled by default and remain distinct from OCR.
- **MP3/WAV/M4A:** CPU `faster-whisper tiny.en` transcription with timestamps.
- **Search:** Chroma semantic results and SQLite FTS5/BM25 keyword results fused with
  configurable RRF. Each result identifies its retrieval signals and original source.
- **Answers:** grounded streaming chat with source citations and original-file access.

Speech/image questions, image-semantic local models, scanned handwriting, and
authentication are not provided. This is a local single-user application; do not
expose it directly to the public internet.

## Windows setup

### External tools

Install Python 3.10+, Node.js 20+, Ollama, Tesseract OCR, and FFmpeg. Tesseract and
FFmpeg are only needed for their corresponding OCR/audio flows. Then pull the local
embedding model:

```powershell
ollama pull nomic-embed-text
```

For offline answer generation, also run `ollama pull llama3.2:1b`. Configure
`OLLAMA_MAX_LOADED_MODELS=1` and `OLLAMA_NUM_PARALLEL=1` before starting Ollama to
limit model residency/concurrency on the 8 GB target.

### Backend and frontend

```powershell
cd chat1\sih-25231-rag\api
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Set `CLOUD_API_KEY` in `api\.env` for cloud chat (default). For local chat, set
`LLM_MODE=local`. Start the API from the `api` directory:

```powershell
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

From the workspace root, start the UI:

```powershell
npm ci
npm run dev
```

Open `http://localhost:3000`. Vite proxies `/api` requests to port 8000.

### Existing installations

The schema migrates existing SQLite document tables in place. Existing Chroma vectors
remain searchable in semantic mode, but their old chunks are not present in the new
FTS index. To rebuild both indexes and populate provenance/FTS metadata once, stop
the API and run from `chat1\sih-25231-rag\api`:

```powershell
python -m app.reindex
```

This reprocesses stored originals and calls local Ollama embeddings. It does not run
automatically at startup.

## Configuration highlights

All settings and safe defaults are in
[api/.env.example](chat1/sih-25231-rag/api/.env.example).

- `LLM_MODE=cloud|local`; cloud chat uses `CLOUD_BASE_URL`, `CLOUD_API_KEY`, and
  `CLOUD_MODEL`; local chat uses Ollama's OpenAI-compatible `/v1` endpoint.
- `RETRIEVAL_TOP_K`, `RETRIEVAL_CANDIDATES`, `VECTOR_WEIGHT`, `LEXICAL_WEIGHT`, and
  `RRF_K` control bounded retrieval and fusion.
- `RERANK_MODE=off|token_overlap` enables an optional, lightweight token-overlap
  reranker. It is not a neural cross-encoder; RRF remains the default.
- `CHUNK_TOKENS`, `CHUNK_OVERLAP_TOKENS`, and `EMBEDDING_BATCH_SIZE` bound ingestion.
- `PDF_OCR_MIN_CHARS` and `PDF_OCR_DPI` control scanned-page OCR; spreadsheet row
  memory is bounded by `SPREADSHEET_ROW_GROUP_SIZE`.
- Cloud vision requires `VISION_MODE=cloud`, `VISION_ALLOW_UPLOAD=true`, a
  vision-capable `VISION_MODEL`, and credentials. This explicitly sends eligible
  image bytes to the configured endpoint. The dashboard warns when enabled; the
  feature is off by default. `VISION_MAX_IMAGE_MB` bounds each image request.
- `MAX_UPLOAD_MB` defaults to 25. `UPLOAD_DIR`, `CHROMA_DIR`, and `DATABASE_PATH`
  select local storage.

## Docker Compose

```powershell
cd chat1\sih-25231-rag
Copy-Item .env.example .env
Copy-Item api\.env.example api\.env
# Add CLOUD_API_KEY to api\.env if using cloud chat.
docker compose up --build
```

The frontend is at `http://localhost:3000`; the API is at
`http://localhost:8000`. Configure Compose resource defaults in the project `.env`
using `API_MEMORY_LIMIT`, `API_CPU_LIMIT`, `FRONTEND_MEMORY_LIMIT`, and
`FRONTEND_CPU_LIMIT`. The default API container cap is 1.5 GB and the UI cap is
256 MB. These limits do not include host Ollama or prove total laptop RAM usage.
See the [Compose and operations guide](chat1/sih-25231-rag/README.md).

## API

- `POST /api/upload` — multipart field `file`
- `GET /api/documents` and `GET /api/documents/{doc_id}/file`
- `GET /api/capabilities` — supported extensions and non-secret feature flags
- `POST /api/search` — query, type filters, retrieval mode, top-K, optional rerank
- `POST /api/chat` — same retrieval options; streams answer tokens, source citations,
  and a final done event
- `DELETE /api/documents/{doc_id}`
- `POST /query` — retained legacy JSON endpoint
- `GET /health` and `GET /api/health`

Search filters are `document`, `spreadsheet`, `image`, and `audio`. Search and chat
default to hybrid; vector-only mode is available to compare retrieval strategies.
When FTS5 is missing or fails, the API logs the error and falls back to semantic
results.

## Evaluation

Create a curated JSONL dataset using the
[evaluation dataset instructions](chat1/sih-25231-rag/docs/evaluation/README.md), then
run from the `api` directory:

```powershell
python -m app.evaluation --dataset ..\docs\evaluation\dataset.example.jsonl --output evaluation-report.json
```

The report compares vector, hybrid RRF, and configured reranking using Recall@K,
Precision@K, MRR, and retrieval latency. Add `--include-generation` only when you
want actual LLM response latency and inline-citation checks; in cloud mode it sends
the query and retrieved passages to the configured provider. No retrieval accuracy
improvement is claimed until this is run on representative labeled documents.

## Validation and known limitations

Run backend tests from the backend project directory with
`python -m pytest -q`; run `python -m compileall -q api\app tests` there and
`npm run build` from the workspace root.

The system has no user authentication, tenant isolation, encryption-at-rest, or
public-internet hardening. Cloud chat sends the question and retrieved excerpts to
the configured provider. Prompt instructions and citations reduce unsupported
answers but cannot guarantee correctness or eliminate prompt injection.

The target is a Dell Latitude E6430, 3rd-gen Core i5, 8 GB RAM, no GPU. Audio uses
English-only tiny Whisper and may be slow. Tesseract accuracy depends on image/page
quality and installed language data. XLSX parsing requires the pinned `openpyxl`
dependency. Chroma/FTS indexes grow with the corpus. No target-laptop memory or
latency benchmark has been run, and the 1.5 GB API-container cap is not a total-host
memory guarantee.
