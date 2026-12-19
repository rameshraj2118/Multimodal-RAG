# Resource-Efficient Multimodal Hybrid RAG: Implementation Plan

## Summary

Evolve the existing React/FastAPI application into a research-oriented retrieval
system without replacing ChromaDB, Ollama embeddings, the SQLite catalog, or existing
HTTP routes. Keep all ingestion and embeddings local by default. Add SQLite FTS5 as
an optional lexical index, combine lexical and semantic rankings with configurable
Reciprocal Rank Fusion (RRF), and preserve source provenance from extraction through
the UI.

The implementation will be incremental and backward-compatible. Existing SQLite
databases and Chroma collections must remain readable; a one-time CLI reindex will
upgrade existing documents without doing expensive reprocessing on every API startup.

## Repository Evidence and Constraints

- `api/app/retrieval/rag_engine.py` currently embeds each query and queries Chroma
  only; `retrieve()` supports document and file-type filters and returns citations.
- `api/app/db.py` currently stores document rows only. SQLite FTS5 is available in
  the current Python runtime.
- `api/app/ingestion/pipeline.py` chunks extracted segments, sends Ollama embeddings
  in batches of eight, and serializes ingestion.
- `api/app/ingestion/parsers.py` extracts PDF/DOCX/image/audio content. PDF pages
  without text are currently skipped; CSV/XLSX and cloud vision are not implemented.
- `api/app/main.py` provides upload, list, search, chat/SSE, source-file, delete,
  health, and legacy `/query` routes. Those routes and their existing response
  contracts will be retained and extended compatibly.
- `src/utils/api.ts` and the existing dashboard/search/answer components consume the
  current API. The frontend already has document-type filters and original-file
  access, but does not show semantic/lexical retrieval provenance.
- The architecture note currently refers to FAISS and a local-only LLM; it is stale
  and will be replaced with a diagram of the actual implementation.
- No evaluation corpus for the user's research domain was supplied. The evaluation
  tool will accept a manually curated dataset and include a clearly labeled template;
  no retrieval-accuracy improvement will be claimed without running it on labeled
  documents.
- Docker, Ollama, Tesseract, FFmpeg, and the target laptop are not available for
  end-to-end or memory benchmarking here. Cloud vision will be disabled by default
  and require explicit configuration/consent. No hard total-host-RAM guarantee will
  be claimed.

## Implementation Phases

### Phase 1 — Backward-Compatible Provenance and Local Index Schema

**Requirements:** REQ-004, REQ-006, REQ-008

1. Extend SQLite with a chunk table, foreign-key cleanup, and FTS5 triggers; keep
   existing document columns and migrate databases in place.
2. Store stable chunk IDs, document/storage references, modality, extraction method,
   filename/type, and structured source-location fields.
3. Keep Chroma metadata scalar and searchable; add a CLI reindex command for old
   uploads. Do not trigger model downloads or reindexing at API startup.
4. Add tests for old-database migration, FTS availability/fallback, document deletion,
   and chunk metadata preservation.

### Phase 2 — Bounded Multimodal Ingestion

**Requirements:** REQ-002, REQ-004, REQ-006, REQ-008

1. Yield PDF pages incrementally and OCR only pages below a configurable extracted
   text threshold, rendering one page at a modest configurable DPI.
2. Preserve existing local Tesseract image OCR. Add cloud image descriptions only
   behind explicit opt-in settings, a configured provider, and documented data
   disclosure; retain OCR text and generated descriptions as distinct extraction
   methods.
3. Add streaming CSV parsing and read-only XLSX parsing with configurable row groups,
   repeated headers, sheet and row citations, and a lazy spreadsheet dependency.
4. Keep current CPU/int8 Whisper behavior and avoid loading new local transformer
   models. Release page/image/workbook/Whisper resources promptly.
5. Test parser output, row/page boundaries, OCR fallback, metadata, and failure cases
   with mocked external services where native binaries are unavailable.

### Phase 3 — Hybrid Retrieval and Optional Reranking

**Requirements:** REQ-001, REQ-003, REQ-004, REQ-006

1. Run Chroma vector and SQLite FTS5 keyword retrieval independently with identical
   document/type filters.
2. Combine ranked candidates with configurable weighted RRF; deduplicate chunks and
   retain `semantic`, `lexical`, or `both` provenance.
3. Keep vector-only mode available and fall back to it with a logged warning when
   FTS5 is unavailable or errors. Make top-K configurable and bounded.
4. Add an opt-in reranking adapter for a small candidate set. Validate returned IDs;
   on configuration, provider, or response failure, retain RRF order and report the
   fallback rather than hiding the error.
5. Preserve source citations and the existing `/query`, `/api/search`, and
   `/api/chat` routes; strengthen prompts to treat retrieved text as untrusted data.
6. Add tests for filters, RRF weights/order, duplicates, fallback, rerank validation,
   and source traceability.

### Phase 4 — Retrieval Evaluation

**Requirements:** REQ-005

1. Add an offline CLI and JSONL dataset format containing queries and expected
   document/source locations.
2. Report Recall@K, Precision@K, MRR, retrieval latency, optional answer latency,
   and whether generated inline citations match retrieved sources.
3. Compare vector-only, hybrid RRF, and optional reranked runs against the same
   dataset; avoid mandatory cloud calls.
4. Include a dataset template and synthetic test cases, not fabricated claims about
   the user's production corpus.

### Phase 5 — Research-Aware Frontend

**Requirements:** REQ-007, REQ-004

1. Add a visible hybrid/vector mode indicator and conservative advanced settings for
   mode, top-K, and opt-in reranking.
2. Preserve and expose document-type filters, original-file links, page/section/row/
   timestamp citations, and modality/extraction metadata.
3. Show whether each result came from semantic search, keyword search, or both, and
   keep processing/OCR/transcription failure states explicit.
4. Keep current route navigation, SSE streaming, and source preview behavior.

### Phase 6 — Reliability and Resource-Safety Review

**Requirements:** REQ-006, REQ-008

1. Make ingestion chunk persistence restart-safe and clean partial Chroma/SQLite data
   on failure; add recoverable deleting/failed states where cross-store atomicity is
   impossible.
2. Keep uploads bounded and ingestion serialized; configure candidate counts,
   timeouts, OCR DPI, row-group sizes, reranking limits, and embedding batch size.
3. Review duplicate-upload behavior, prompt-injection boundaries, and source file
   access. Preserve the existing single-user workflow; do not imply public deployment
   is secured.
4. Measure only in environments that can run the relevant processes. Document that
   total laptop RAM remains unverified until tested on the E6430.

### Phase 7 — Documentation, Diagram, and Full Validation

**Requirements:** REQ-001 through REQ-008

1. Replace the stale architecture note with a Mermaid diagram matching the actual
   frontend, API, parsers, Ollama, SQLite/FTS5, Chroma, optional providers, and
   evaluation CLI.
2. Update root/backend READMEs, `.env.example`, dependency pins, and the project
   guide PDF for formats, privacy boundaries, migrations, evaluation, and limitations.
3. Run focused backend tests, Python compilation, frontend production build, and npm
   audit. Run Docker/native model checks only when their external prerequisites exist.

## Planned Files

- Backend: `api/app/config.py`, `db.py`, `main.py`,
  `ingestion/parsers.py`, `ingestion/pipeline.py`, `retrieval/rag_engine.py`,
  `retrieval/store.py`; likely new `app/evaluation.py` and `app/reindex.py`.
- Tests: existing API/database/parser/retrieval tests plus focused FTS5, RRF,
  spreadsheet/OCR, evaluation, and reindex tests.
- Frontend: `src/utils/api.ts`, `src/App.tsx`,
  `src/components/QueryInterface.tsx`, `SearchResults.tsx`, `AnswerGeneration.tsx`,
  `Dashboard.tsx`, and `FileExplorer.tsx`.
- Operations/docs: `api/requirements.txt`, `api/.env.example`, backend/root README,
  `docs/architecture.md`, project-guide generator/PDF, and an evaluation dataset
  template.

## Requirement Mapping

| Requirement | Scope | Plan phases | Evidence |
|---|---|---|---|
| REQ-001 Genuine hybrid retrieval | Chroma + FTS5, weighted RRF, filters, fallback | 1, 3, 7 | `db.py`, `rag_engine.py`, retrieval tests |
| REQ-002 Multimodal extraction | Scanned-PDF OCR, image captions, CSV/XLSX | 2, 7 | parser modules and parser tests |
| REQ-003 Optional reranking | Bounded opt-in reranker with RRF fallback | 3, 5 | retrieval adapter/tests and UI settings |
| REQ-004 Source provenance | Stable chunk/source metadata and original-file links | 1–5 | Chroma/SQLite chunk metadata, API/UI tests |
| REQ-005 Retrieval evaluation | Offline dataset and ranking/latency/citation metrics | 4, 7 | evaluation CLI and tests |
| REQ-006 Hardware efficiency | Incremental parsing, controls, bounded work, honest measurements | 1–3, 6–7 | configuration, parser/retrieval tests, docs |
| REQ-007 Frontend improvements | Modes, type/source indicators, filters, settings | 5, 7 | React components and frontend build |
| REQ-008 Reliability/security | Consistency, recovery, validation, privacy boundaries | 1–3, 6–7 | lifecycle tests, API behavior, docs |

## Acceptance and Verification

- Existing route paths remain available and their existing response fields remain
  compatible; added search/chat fields are optional or additive.
- Every indexed chunk has a stable ID, originating document, extraction method,
  modality, and source location; retrieved citations derive only from stored metadata.
- Hybrid retrieval demonstrably combines separately retrieved vector/lexical candidate
  rankings; vector-only remains selectable and is the fallback when FTS fails.
- Native OCR, Whisper, Ollama, Chroma, Docker, cloud providers, and target-machine RAM
  are reported as unverified when those dependencies cannot run in the test
  environment.
