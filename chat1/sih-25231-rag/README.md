# Hybrid RAG Backend

The API keeps the legacy `POST /query` route and serves the React client through
FastAPI. It performs text extraction, OCR/transcription, chunking, Ollama embeddings,
SQLite FTS5 indexing, and Chroma vector search locally. Search fuses semantic and
keyword results using configurable RRF. Answer generation uses a compatible cloud
API by default or Ollama when `LLM_MODE=local`.

The current system diagram is in [docs/architecture.md](docs/architecture.md).

## Setup on Windows

Install Python 3.10+, Ollama, Tesseract OCR, and FFmpeg. Tesseract and FFmpeg are
only required for OCR/audio files. From this directory:

```powershell
cd api
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
ollama pull nomic-embed-text
```

Set `CLOUD_API_KEY` in `api\.env` for cloud answers. Local answer generation requires
`ollama pull llama3.2:1b` and `LLM_MODE=local`. Start from the `api` directory:

```powershell
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

## Existing installations and reindexing

SQLite migration adds chunk metadata and FTS5 structures without dropping the
existing document catalog. Chroma vectors from an older version remain readable, but
they lack the new relational/lexical chunk index. Stop the API and run once from the
`api` directory:

```powershell
python -m app.reindex
```

The command rebuilds vectors and FTS rows from stored originals using local Ollama
embeddings. It is not run automatically during startup.

## Supported extraction

- PDF: incremental page text; pages below `PDF_OCR_MIN_CHARS` are rendered at
  `PDF_OCR_DPI` and passed to Tesseract. OCR failures are logged and other pages
  continue.
- DOCX: paragraphs and table rows with paragraph/table/row metadata.
- CSV: streamed rows grouped by `SPREADSHEET_ROW_GROUP_SIZE`, with headers repeated.
- XLSX: `openpyxl` read-only sheet iteration, grouped rows and sheet/row references.
- PNG/JPG/JPEG: local Tesseract OCR. Optional cloud visual descriptions require
  `VISION_MODE=cloud`, `VISION_ALLOW_UPLOAD=true`, a configured API key, base URL,
  and vision model. The UI discloses this setting; image uploads are off by default.
- MP3/WAV/M4A: `faster-whisper tiny.en`, CPU/int8, two threads, one worker.

All chunks retain stable IDs, document IDs, original names, storage references,
modality, extraction method, and source locations. Chroma stores vector metadata;
SQLite stores chunk text/metadata and FTS5's BM25 keyword index. FTS errors are logged
and trigger vector-only fallback.

## Retrieval, answer generation, and evaluation

`POST /api/search` and `/api/chat` accept optional filters, `retrieval_mode` (`hybrid`
or `vector`), `top_k`, and `rerank`. `RERANK_MODE=token_overlap` enables a bounded
dependency-free reranker; the default is `off`. Weights and RRF `k` are in
`.env.example`. `GET /api/capabilities` exposes non-secret feature flags.

The grounding prompt treats retrieved text as untrusted and asks for citations
`[filename, location]`; prompting is not a security guarantee. Cloud mode sends the
query and retrieved excerpts to the configured provider. Local mode uses Ollama's
OpenAI-compatible endpoint and 2048-token context.

Answer generation requires `CLOUD_API_KEY` when `LLM_MODE=cloud`. For offline
generation, pull the configured chat model (default `llama3.2:1b`) and set
`LLM_MODE=local` in `api/.env`, then restart the API. `nomic-embed-text` is only the
embedding model and cannot generate answers. Searches with no matching passages
return the grounded no-information response without calling an LLM.

Use the offline evaluation CLI from `api/`:

```powershell
python -m app.evaluation --dataset ..\docs\evaluation\my-dataset.jsonl --output evaluation-report.json
```

The JSONL dataset format and template are in `docs/evaluation/`. Default evaluation
does not call an LLM; `--include-generation` opts into response timing and citation
checks. Scores represent only the manually labeled dataset.

## API routes

- `POST /api/upload` — upload a supported file, index it locally, and return status.
- `GET /api/documents` — list source metadata and status.
- `GET /api/documents/{doc_id}/file` — original file preview/download.
- `GET /api/capabilities` — supported formats and non-secret settings.
- `POST /api/search` — ranked source-aware chunks with retrieval signals.
- `POST /api/chat` — SSE token stream, source citations, and completion event.
- `DELETE /api/documents/{doc_id}` — recoverable deletion of vectors, file, and row.
- `POST /query` — legacy JSON response.
- `GET /health`, `GET /api/health`.

## Resource boundaries and limitations

Uploads default to 25 MB; PDF OCR DPI, spreadsheet row groups, chunk/batch sizes,
retrieval candidates, and top-K are bounded and configurable. Ingestion is serialized.
Compose caps API memory at 1.5 GB by default and UI memory at 256 MB; these container
limits exclude host Ollama and do not certify total host RAM. The E6430 has not been
benchmarked in this environment.

There is no authentication, user isolation, encryption-at-rest, or internet-facing
hardening. Identical uploads are retained as separate document IDs to preserve
independent source identity. Cloud vision remains opt-in. Whisper is English-only,
CPU latency may be high, OCR quality varies, and a model can still produce incorrect
answers or citations.

## Development

```powershell
python -m pytest -q
python -m compileall -q api\app tests
```

Run `npm run build` from the workspace root for the frontend. The automated suite
uses test doubles for Ollama/Chroma/vision; run realistic integration tests with the
external tools installed before deployment.
