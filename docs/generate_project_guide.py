"""Generate the self-contained Hybrid RAG project guide PDF using Python stdlib."""

from __future__ import annotations

import textwrap
import unicodedata
from pathlib import Path

PAGE_WIDTH = 612
PAGE_HEIGHT = 792
LEFT = 54
RIGHT = 558
BOTTOM = 58
OUTPUT = Path(__file__).with_name("Hybrid_RAG_Project_Guide.pdf")

SECTIONS: list[tuple[str, list[tuple[str, str]]]] = [
    (
        "Project overview",
        [
            ("subtitle", "Local-first multimodal document search and grounded Q&A"),
            ("paragraph", "This project is a single-user Retrieval-Augmented Generation (RAG) application. A React dashboard uploads supported files to a FastAPI service. The service extracts text on the local CPU, makes local Ollama embeddings, stores provenance-rich chunks in ChromaDB and SQLite FTS5, combines semantic and keyword results with weighted Reciprocal Rank Fusion (RRF), and asks a language model to answer using the retrieved passages."),
            ("paragraph", "The default hybrid mode keeps document parsing, OCR, transcription, embeddings, vector search, and source files on the machine while sending only a user question and its retrieved excerpts to a compatible cloud chat API. Local mode uses Ollama for chat as well as embeddings and can work offline after all required packages and model files have been downloaded."),
            ("heading", "Architecture at a glance"),
            ("code", "Browser UI (React + Vite)"),
            ("code", "  -> FastAPI routes and SQLite document catalog"),
            ("code", "  -> CPU parsers: PyMuPDF / python-docx / Tesseract / Whisper"),
            ("code", "  -> 450-token chunks with 50-token overlap"),
            ("code", "  -> Ollama nomic-embed-text embeddings"),
            ("code", "  -> Persistent ChromaDB vectors + SQLite FTS5/BM25"),
            ("code", "  -> Weighted RRF, deduplication, optional lightweight reranking"),
            ("code", "  -> Grounded streaming chat: Groq/Gemini-compatible API or Ollama"),
            ("code", "  -> Offline retrieval evaluation CLI (Recall@K / MRR / latency)"),
            ("heading", "Meaning of 'hybrid'"),
            ("paragraph", "Hybrid describes both the retrieval method and deployment split: local semantic and SQLite FTS5/BM25 keyword retrieval are fused with weighted RRF; answer generation is configurable between cloud and local Ollama."),
        ],
    ),
    (
        "What users can do",
        [
            ("bullet", "Upload PDF, DOCX, CSV, XLSX, PNG, JPG, JPEG, MP3, WAV, or M4A files from the dashboard or by drag-and-drop."),
            ("bullet", "See processing state, file size, stored documents, and remove an uploaded document."),
            ("bullet", "Search indexed text with semantic-only or hybrid retrieval; filter file types, choose top-K, and inspect semantic/keyword source indicators."),
            ("bullet", "Generate a streaming answer with inline [filename, location] citations, then open the original source file or download it."),
            ("bullet", "Choose cloud chat (default) or local Ollama chat using LLM_MODE."),
            ("heading", "What it does not do"),
            ("bullet", "It does not accept a spoken or image-based question. Audio and images can be uploaded as documents; audio is transcribed and images are OCR-processed for text search."),
            ("bullet", "It does not understand image semantics, charts without readable text, diagrams, or visual layout. OCR extracts visible characters only."),
            ("bullet", "Scanned PDF OCR only runs on pages with insufficient extracted text. OCR failures are logged; unreadable pages may remain unindexed."),
            ("bullet", "Cloud image descriptions are optional and off by default. Local OCR text and cloud-generated descriptions remain separate evidence."),
            ("bullet", "The browser preview is provided for PDF, common image, and supported audio files. DOCX and spreadsheets remain downloadable with retrieved excerpts."),
            ("heading", "Frontend behavior"),
            ("paragraph", "The React frontend uses the same FastAPI API as the CLI and Docker deployment. In Vite development mode, /api and /query are proxied to localhost:8000. In Docker, Nginx serves the built UI and reverse-proxies requests to the API service. The old Supabase function prototype was removed from the active frontend path."),
        ],
    ),
    (
        "Technology stack",
        [
            ("heading", "Frontend"),
            ("bullet", "React 18 and TypeScript for the dashboard, upload, search results, answer stream, and source preview."),
            ("bullet", "Vite 6 for development and production build; Nginx serves the static production build."),
            ("heading", "Python backend"),
            ("bullet", "FastAPI and Pydantic for HTTP routes, payload validation, and Server-Sent Events (SSE)."),
            ("bullet", "SQLite standard library for document IDs, file metadata, processing state, and storage paths."),
            ("bullet", "ChromaDB persistent local collection for vector search; custom Ollama embeddings are supplied explicitly."),
            ("bullet", "SQLite FTS5 with BM25 ranking for keyword candidates and transactional chunk metadata."),
            ("bullet", "openpyxl read-only mode for XLSX; Python csv streaming for CSV row groups."),
            ("bullet", "OpenAI Python SDK for OpenAI-compatible Groq, Gemini-compatible, or Ollama chat endpoints."),
            ("heading", "Local extraction and models"),
            ("bullet", "PyMuPDF (fitz): page-wise PDF text extraction."),
            ("bullet", "python-docx: paragraphs and table rows."),
            ("bullet", "Pillow plus pytesseract and the external Tesseract binary: image and selectively rendered PDF-page OCR."),
            ("bullet", "faster-whisper tiny.en with CTranslate2 int8 and FFmpeg: CPU audio transcription."),
            ("bullet", "Ollama nomic-embed-text: local vector embeddings; llama3.2:1b is the default local chat model."),
            ("bullet", "Optional vision-capable OpenAI-compatible provider for image descriptions; explicit configuration and upload consent are required."),
            ("bullet", "tiktoken cl100k_base: exact token-based chunk sizing."),
            ("heading", "Persistence"),
            ("bullet", "Uploaded originals: api/uploads (native run) or the Compose uploads volume."),
            ("bullet", "SQLite records: api/data/documents.sqlite3."),
            ("bullet", "ChromaDB vectors: api/chroma_db."),
            ("paragraph", "These stores are local files/directories. They are not encrypted, replicated, or shared across users."),
        ],
    ),
    (
        "Ingestion and chunking",
        [
            ("heading", "Upload processing"),
            ("paragraph", "POST /api/upload validates supported extensions and a size limit (25 MB by default), streams the file to a generated UUID path, creates a SQLite row, extracts text incrementally, and stores stable chunks in both ChromaDB and SQLite. Local Ollama embeddings are requested in bounded batches; SQLite FTS5 triggers maintain the lexical index. The row transitions from processing to ready or failed."),
            ("heading", "Supported extraction"),
            ("bullet", "PDF: text is read page by page. Pages below PDF_OCR_MIN_CHARS are rendered at PDF_OCR_DPI and passed to Tesseract; chunks retain the 1-based page number."),
            ("bullet", "DOCX: non-empty paragraphs and table rows become separate text segments with paragraph/table row labels."),
            ("bullet", "Images: local Tesseract OCR returns recognized text at page 1. Optional cloud descriptions require VISION_MODE=cloud and VISION_ALLOW_UPLOAD=true plus a configured key/model. Images above the 40-million-pixel threshold are rejected by Pillow's protection."),
            ("bullet", "Audio: faster-whisper tiny.en runs on CPU with int8, two CPU threads, one worker, and VAD enabled. Each segment includes a MM:SS start-time location."),
            ("bullet", "CSV/XLSX: column headers are repeated in bounded row groups; CSV streams rows and XLSX uses openpyxl read-only mode. Citations retain sheet and row-range coordinates."),
            ("heading", "Chunk and provenance rules"),
            ("bullet", "The tiktoken tokenizer creates chunks of up to 450 tokens, advancing by 400 tokens for 50 tokens of overlap."),
            ("bullet", "Each chunk stores stable chunk_id/document_id, original filename, file type, storage reference, modality, extraction method, and page/section/sheet/row/timestamp metadata."),
            ("bullet", "Ingestion serializes jobs and sends embedding requests in batches of eight by default; sizes are configurable within validated bounds."),
            ("paragraph", "Embedding requests go to the local Ollama /api/embeddings endpoint. No Python PyTorch or sentence-transformers model is loaded. Ollama embedding weights still consume host RAM while active. SQLite FTS5 indexes the same chunk text for BM25 keyword search."),
            ("heading", "First-run downloads"),
            ("paragraph", "The tiktoken vocabulary and faster-whisper model may be downloaded the first time they are used. Install/cache these assets before going offline. Ollama models must also be pulled separately."),
        ],
    ),
    (
        "Retrieval and grounded answers",
        [
            ("heading", "Hybrid retrieval flow"),
            ("bullet", "The query is embedded through local Ollama with nomic-embed-text while SQLite FTS5 independently ranks matching terms with BM25."),
            ("bullet", "Both retrievers receive the same ready-document and file-type filters. Candidate counts and final top-K are bounded and configurable."),
            ("bullet", "Weighted Reciprocal Rank Fusion merges and deduplicates results by stable chunk ID. Each result records whether it came from semantic search, keyword search, or both."),
            ("bullet", "If FTS5 is unavailable or errors, the API logs the failure and falls back to vector results. Old Chroma collections need a one-time CLI reindex to populate new FTS metadata."),
            ("bullet", "An optional dependency-free token-overlap reranker can reorder a small RRF candidate set. It is off by default and is not a neural cross-encoder."),
            ("bullet", "Search returns source filename, exact page/section/sheet/row/time location, extraction method, retrieval signals, and original-file access."),
            ("heading", "Answer generation"),
            ("paragraph", "A strict system prompt tells the configured LLM to answer only from retrieved context, cite factual claims as [filename, location], and state 'I cannot find this information in your uploaded documents' when context is insufficient. The prompt improves grounding but cannot guarantee the model will always obey."),
            ("bullet", "Cloud mode uses the OpenAI SDK with CLOUD_BASE_URL, CLOUD_API_KEY, and CLOUD_MODEL. Groq is the configured default; another compatible provider can be configured."),
            ("bullet", "Local mode points the OpenAI SDK at Ollama's /v1 endpoint, selects LOCAL_LLM_MODEL, and requests options.num_ctx=2048."),
            ("bullet", "POST /api/chat accepts the same mode, top-K, filters, and rerank options; it streams token events, a sources event containing citation JSON, and a done event. Errors after streaming begins are reported as an error event."),
            ("bullet", "The legacy POST /query remains as a non-streaming JSON endpoint returning answer and citations."),
            ("heading", "Privacy boundary"),
            ("paragraph", "In cloud mode, the query and up to four retrieved chunks are sent to the configured cloud provider for completion. Uploads and the vector database remain on the host. For fully offline answer generation, configure local mode and ensure Ollama models and parser assets are already installed."),
        ],
    ),
    (
        "Configuration and API reference",
        [
            ("heading", "Environment settings"),
            ("bullet", "LLM_MODE: cloud (default) or local."),
            ("bullet", "CLOUD_API_KEY, CLOUD_BASE_URL, CLOUD_MODEL: OpenAI-compatible cloud credentials and model."),
            ("bullet", "OLLAMA_BASE_URL: Ollama root URL (default http://localhost:11434)."),
            ("bullet", "EMBED_MODEL: defaults to nomic-embed-text."),
            ("bullet", "LOCAL_LLM_MODEL: defaults to llama3.2:1b."),
            ("bullet", "MAX_UPLOAD_MB: upload cap, default 25; UPLOAD_DIR, CHROMA_DIR, DATABASE_PATH set local storage locations."),
            ("bullet", "CORS_ORIGINS: explicit allowed origins for browser deployments."),
            ("bullet", "CHUNK_TOKENS, CHUNK_OVERLAP_TOKENS, EMBEDDING_BATCH_SIZE: bounded ingestion sizing."),
            ("bullet", "RETRIEVAL_TOP_K, RETRIEVAL_CANDIDATES, VECTOR_WEIGHT, LEXICAL_WEIGHT, RRF_K: hybrid retrieval settings."),
            ("bullet", "RERANK_MODE=off|token_overlap: optional lightweight reranking; default off."),
            ("bullet", "PDF_OCR_MIN_CHARS and PDF_OCR_DPI: selective scanned-page OCR; SPREADSHEET_ROW_GROUP_SIZE: bounded CSV/XLSX processing."),
            ("bullet", "VISION_MODE=off|cloud, VISION_ALLOW_UPLOAD, VISION_BASE_URL, VISION_API_KEY, VISION_MODEL: optional explicitly authorized image uploads."),
            ("heading", "HTTP routes"),
            ("code", "GET    /health, /api/health"),
            ("code", "POST   /api/upload                 multipart field: file"),
            ("code", "GET    /api/documents"),
            ("code", "GET    /api/documents/{doc_id}/file"),
            ("code", "GET    /api/capabilities"),
            ("code", "POST   /api/search                 {query, filters?, retrieval_mode?, top_k?, rerank?}"),
            ("code", "POST   /api/chat                   {query, doc_ids?, retrieval_mode?, top_k?, rerank?} [SSE]"),
            ("code", "DELETE /api/documents/{doc_id}"),
            ("code", "POST   /query                     legacy {query} JSON"),
            ("heading", "SSE wire format"),
            ("code", "event: token"),
            ("code", "data: {\"token\":\"answer text\"}"),
            ("code", ""),
            ("code", "event: sources"),
            ("code", "data: {\"citations\":[{\"doc_id\":\"...\",\"filename\":\"...\",\"location\":\"page 2\"}]}"),
            ("code", ""),
            ("code", "event: done"),
            ("code", "data: [DONE]"),
            ("paragraph", "A streaming error is sent as event: error with JSON data. Clients should handle token, sources, done, and error events."),
        ],
    ),
    (
        "Installation and operations",
        [
            ("heading", "Native Windows setup"),
            ("code", "1. Install Python 3.10+, Node 20+, Ollama, Tesseract OCR, and FFmpeg."),
            ("code", "2. ollama pull nomic-embed-text"),
            ("code", "3. Optional offline chat: ollama pull llama3.2:1b"),
            ("code", "4. cd chat1\\sih-25231-rag\\api"),
            ("code", "5. python -m venv .venv"),
            ("code", "6. .\\.venv\\Scripts\\Activate.ps1"),
            ("code", "7. python -m pip install -r requirements.txt"),
            ("code", "8. Copy-Item .env.example .env; set CLOUD_API_KEY or LLM_MODE=local"),
            ("code", "9. uvicorn app.main:app --host 127.0.0.1 --port 8000"),
            ("code", "10. From workspace root: npm ci; npm run dev"),
            ("code", "11. Existing corpus: stop API, then run python -m app.reindex from api/."),
            ("code", "12. Evaluation: python -m app.evaluation --dataset ..\\docs\\evaluation\\my-dataset.jsonl"),
            ("heading", "Docker Compose"),
            ("code", "cd chat1\\sih-25231-rag"),
            ("code", "Copy-Item .env.example .env"),
            ("code", "Copy-Item api\\.env.example api\\.env"),
            ("code", "docker compose up --build"),
            ("paragraph", "The UI is at localhost:3000 and the API at localhost:8000. Ollama runs on the host and the default container address is host.docker.internal:11434. Set CLOUD_API_KEY in api\\.env before cloud answer requests. Copy the Compose .env.example to .env to override API/UI CPU and memory limits."),
            ("paragraph", "The API container excludes local environment secrets, uploaded files, model caches, and SQLite/Chroma data from its build context. Persistent data is mounted separately at runtime. To use hybrid retrieval for an existing installation, run python -m app.reindex from api/ after stopping the API."),
            ("heading", "Health and readiness"),
            ("paragraph", "GET /health confirms only that the API process responds; it does not confirm that Ollama, ChromaDB, Tesseract, FFmpeg, or a cloud provider is reachable. The first upload/query is the practical readiness check for each dependency."),
            ("heading", "Persistent data and backups"),
            ("paragraph", "Back up the uploads directory, SQLite database, and ChromaDB directory together. Avoid manually removing or editing Chroma files while the API is running. Deleting a document through the API removes its vectors, stored original, and record."),
        ],
    ),
    (
        "Hardware and memory profile",
        [
            ("heading", "Target machine"),
            ("paragraph", "The target is a Dell Latitude E6430 with a third-generation Intel Core i5, no GPU, and 8 GB system memory. The pipeline is configured for CPU operation, small audio model, int8 inference, two transcription threads, one transcription worker, and small embedding batches."),
            ("heading", "What is bounded"),
            ("bullet", "Compose defaults the API to a 1.5 GB/two-CPU cap and Nginx to 256 MB/one CPU; project .env can override API_MEMORY_LIMIT, API_CPU_LIMIT, FRONTEND_MEMORY_LIMIT, and FRONTEND_CPU_LIMIT."),
            ("bullet", "Uploaded files are limited to 25 MB by default; image OCR has a pixel limit; ingestion is serialized; OCR DPI, spreadsheet row groups, embedding batches, retrieval candidates, and top-K are bounded/configurable."),
            ("bullet", "Local chat asks Ollama for a 2048-token context. Embeddings and chat are separate Ollama requests; exact resident memory depends on Ollama scheduling and model quantization."),
            ("heading", "What is not guaranteed"),
            ("paragraph", "These controls are safeguards, not proof that the whole machine stays below 1.5 GB additional RAM. The Docker API memory cap excludes host Ollama, its model weights, Tesseract/FFmpeg child processes where host-run, Windows, the browser, and other apps. No runtime memory benchmark was available in this environment."),
            ("paragraph", "The 1B local chat model is still a quantized model whose memory depends on Ollama's installed variant. Chroma's native index and Python process also use RAM as data grows. Larger documents or concurrent search/chat requests may increase usage. Monitor Windows Task Manager during realistic documents before treating a specific memory ceiling as certified."),
            ("heading", "Practical low-memory guidance"),
            ("bullet", "Set OLLAMA_MAX_LOADED_MODELS=1 and OLLAMA_NUM_PARALLEL=1 when launching Ollama; use a quantized llama3.2:1b variant."),
            ("bullet", "Use cloud mode for answer generation if local LLM latency or model memory is too high; embeddings and retrieval remain local."),
            ("bullet", "Keep documents below the configured size cap, close other memory-heavy apps, and avoid parallel ingestion."),
            ("bullet", "Use native Windows service processes rather than Docker if container overhead matters; Docker limits do not control host Ollama memory."),
        ],
    ),
    (
        "Limitations, security, and roadmap",
        [
            ("heading", "Known functional limitations"),
            ("bullet", "Scanned-PDF OCR is selective and depends on Tesseract being installed; no legacy DOC, TXT/Markdown/HTML support."),
            ("bullet", "Whisper is tiny.en: English-only, less accurate than larger models, and may be slow on an older dual-core CPU. FFmpeg is an external requirement."),
            ("bullet", "OCR quality depends on image resolution, contrast, orientation, language pack, and Tesseract installation. Optional cloud captions use a configured vision provider; there are no local visual embeddings."),
            ("bullet", "Hybrid retrieval is vector + FTS5 with RRF, but quality depends on the manually labeled evaluation corpus. The token-overlap reranker is heuristic; no neural cross-encoder or feedback loop is included."),
            ("bullet", "A prompt is not a security boundary: uploaded text can contain prompt injection, and LLM grounding/citations can still be wrong."),
            ("heading", "Security and deployment"),
            ("bullet", "The application has no authentication, authorization, tenant separation, audit trail, or rate limiting. Do not expose it directly to the public internet."),
            ("bullet", "Local uploads, SQLite, and Chroma data are not encrypted at rest. Protect Windows account access and backups."),
            ("bullet", "Cloud mode sends retrieved text to the provider. Review provider data handling and avoid confidential uploads unless authorized."),
            ("bullet", "Use loopback/local networking, firewall rules, and private storage. CORS is restricted to configured development origins but is not access control."),
            ("heading", "Recommended next steps"),
            ("bullet", "Run real document integration tests with installed ChromaDB, Ollama, Tesseract, and FFmpeg; profile peak memory on the target laptop."),
            ("bullet", "Add authentication and per-user document authorization before shared or remote deployment."),
            ("bullet", "Profile peak CPU and RAM on the target laptop with representative PDF, spreadsheet, image, and audio workloads; container limits exclude host Ollama."),
            ("bullet", "Create and maintain a curated question/source evaluation set. Compare vector, hybrid, and optional reranked runs before claiming quality gains."),
            ("bullet", "Frontend dependencies are lockfile-pinned and the last npm audit after compatible fixes reported zero known vulnerabilities; continue auditing on updates."),
        ],
    ),
    (
        "Tests and troubleshooting",
        [
            ("heading", "Automated checks"),
            ("code", "Backend: cd chat1\\sih-25231-rag; python -m pytest -q"),
            ("code", "Frontend: npm run build"),
            ("paragraph", "The backend suite exercises chunk/provenance metadata, SQLite migration and FTS indexing, RRF ordering/filters/fallback, parser row/page behavior, opt-in vision configuration, evaluation metrics, API compatibility, and document lifecycle. It uses test doubles for Ollama/Chroma/vision and does not run heavyweight native inference."),
            ("paragraph", "Live Ollama/Chroma inference, Tesseract/FFmpeg binaries, Docker Compose, cloud vision, and target-laptop memory were not verified because these external runtimes or credentials were unavailable in the execution environment."),
            ("heading", "Troubleshooting"),
            ("bullet", "Ollama connection refused: start Ollama and verify OLLAMA_BASE_URL. In Docker, use host.docker.internal rather than localhost."),
            ("bullet", "Embedding model not found: run ollama pull nomic-embed-text."),
            ("bullet", "Cloud answer fails: verify LLM_MODE=cloud, CLOUD_API_KEY, CLOUD_BASE_URL, and CLOUD_MODEL."),
            ("bullet", "Local answer fails: pull llama3.2:1b, set LLM_MODE=local, and verify Ollama exposes its /v1 OpenAI-compatible endpoint."),
            ("bullet", "Image OCR fails: install Tesseract and confirm its executable is on PATH; use a supported image format."),
            ("bullet", "Audio ingestion fails: install FFmpeg; confirm supported audio format and English speech; allow first-run model download."),
            ("bullet", "PDF has no extracted text: the file may be scanned or image-only; scanned PDF OCR is not implemented."),
            ("bullet", "Frontend cannot reach API: start FastAPI on port 8000, or update VITE_API_PROXY_TARGET; in Docker inspect API health and compose logs."),
            ("bullet", "Legacy documents return semantic-only results: stop the API and run python -m app.reindex from api/ to rebuild provenance and FTS indexes."),
            ("bullet", "No keyword results: verify SQLite FTS5 support and inspect API logs; vector retrieval remains available if lexical indexing fails."),
            ("bullet", "Cloud image descriptions remain absent: check VISION_MODE, VISION_ALLOW_UPLOAD, credentials, base URL, and vision-capable VISION_MODEL; local OCR is independent."),
            ("heading", "Detailed documentation"),
            ("paragraph", "The workspace README files document exact Windows setup, Docker Compose instructions, API payload shapes, data directories, and supported file types. Configuration defaults are in api/.env.example."),
        ],
    ),
]


def _ascii(text: str) -> str:
    """Reduce input to PDF-safe ASCII while preserving common punctuation."""
    replacements = {
        "\u2013": "-",
        "\u2014": "-",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2022": "-",
        "\u2192": "->",
    }
    for source, target in replacements.items():
        text = text.replace(source, target)
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")


def _pdf_string(text: str) -> str:
    """Escape a string literal for a PDF text drawing operator."""
    return _ascii(text).replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _wrap(text: str, width: int) -> list[str]:
    """Wrap prose to a stable character width for built-in PDF fonts."""
    normalized = " ".join(_ascii(text).split())
    return textwrap.wrap(normalized, width=width) or [""]


def _make_pages() -> list[tuple[str, list[tuple[str, str]]]]:
    """Lay out section text into pages with consistent margins and typography."""
    pages: list[tuple[str, list[tuple[str, str]]]] = [
        (
            "HYBRID MULTIMODAL RAG",
            [
                ("subtitle", "PROJECT GUIDE"),
                ("paragraph", "Local-first document ingestion, semantic retrieval, and grounded answers"),
                ("paragraph", "Project documentation | 16 December 2026"),
                ("heading", "Purpose"),
                ("paragraph", "A complete implementation and operation guide for the React + FastAPI Hybrid RAG project. It describes what works, how data moves through the system, what must be installed, where data is stored, and what remains limited or unverified."),
                ("heading", "At a glance"),
                ("bullet", "Upload PDF, DOCX, image, and audio files to a local-first pipeline."),
                ("bullet", "Run extraction, OCR, transcription, embeddings, and vector retrieval on CPU."),
                ("bullet", "Generate grounded answers with a cloud API by default or local Ollama."),
                ("bullet", "Use inline file/page/time citations and view the original source."),
                ("paragraph", "Target platform: Dell Latitude E6430, 3rd Gen Intel Core i5, 8 GB RAM, no GPU."),
                ("paragraph", "Important: the API container has a 1.5 GB cap in Compose, but this does not cap host Ollama or certify total machine RAM."),
            ],
        )
    ]

    for section_title, blocks in SECTIONS:
        page_title = section_title
        page_blocks: list[tuple[str, str]] = []
        y = 690
        pages.append((page_title, page_blocks))
        for kind, text in blocks:
            if kind in {"heading", "subtitle"}:
                wrapped = [_ascii(text)]
            elif kind == "code":
                wrapped = textwrap.wrap(_ascii(text), width=86, subsequent_indent="  ") or [""]
            else:
                width = 90 if kind == "bullet" else 96
                wrapped = _wrap(text, width)
                if kind == "bullet":
                    wrapped = textwrap.wrap(
                        _ascii(text),
                        width=86,
                        initial_indent="- ",
                        subsequent_indent="  ",
                    )

            height = (18 if kind == "heading" else 22 if kind == "subtitle" else 12 * len(wrapped) + 8)
            if y - height < BOTTOM + 15:
                page_title = f"{section_title} (continued)"
                page_blocks = []
                pages.append((page_title, page_blocks))
                y = 690

            page_blocks.append((kind, "\n".join(wrapped)))
            y -= height
    return pages


def _page_stream(
    title: str, blocks: list[tuple[str, str]], page_number: int, page_count: int
) -> bytes:
    """Render a page using standard PDF fonts and vector text operators."""
    commands = [
        "q",
        "0.12 0.25 0.42 rg",
        f"BT /F2 9 Tf {LEFT} 760 Td (HYBRID RAG  |  PROJECT GUIDE) Tj ET",
        "0.55 0.65 0.75 RG 0.8 w",
        f"{LEFT} 750 m {RIGHT} 750 l S",
        "0.08 0.18 0.3 rg",
        f"BT /F2 20 Tf {LEFT} 718 Td ({_pdf_string(title)}) Tj ET",
        "0.55 0.65 0.75 RG 0.8 w",
        f"{LEFT} 48 m {RIGHT} 48 l S",
        "0.35 0.4 0.46 rg",
        f"BT /F1 8 Tf {LEFT} 33 Td (Hybrid Multimodal RAG  |  Local-first CPU pipeline) Tj ET",
        f"BT /F1 8 Tf {RIGHT - 54} 33 Td (Page {page_number} of {page_count}) Tj ET",
    ]
    y = 690
    for kind, block_text in blocks:
        lines = block_text.split("\n")
        if kind == "heading":
            y -= 3
            font, size, leading = "F2", 12, 16
            color = "0.10 0.30 0.48 rg"
        elif kind == "subtitle":
            font, size, leading = "F2", 12, 16
            color = "0.18 0.36 0.52 rg"
        elif kind == "code":
            font, size, leading = "F3", 8, 11
            color = "0.14 0.18 0.22 rg"
        else:
            font, size, leading = "F1", 9, 12
            color = "0.10 0.12 0.15 rg"
        commands.append(color)
        for line in lines:
            commands.append(
                f"BT /{font} {size} Tf {LEFT} {y} Td ({_pdf_string(line)}) Tj ET"
            )
            y -= leading
        y -= 6 if kind == "heading" else 5
    commands.append("Q")
    return ("\n".join(commands) + "\n").encode("ascii")


def _write_pdf(pages: list[tuple[str, list[tuple[str, str]]]]) -> None:
    """Write a valid multipage PDF with built-in fonts and a cross-reference table."""
    objects: list[bytes | None] = [None] * 5
    objects[2] = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"
    objects[3] = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>"
    objects[4] = b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier >>"
    page_ids: list[int] = []

    for page_number, (title, blocks) in enumerate(pages, start=1):
        stream = _page_stream(title, blocks, page_number, len(pages))
        stream_id = len(objects) + 1
        objects.append(
            b"<< /Length "
            + str(len(stream)).encode("ascii")
            + b" >>\nstream\n"
            + stream
            + b"endstream"
        )
        page_id = len(objects) + 1
        page_ids.append(page_id)
        objects.append(
            (
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {PAGE_WIDTH} {PAGE_HEIGHT}] "
                f"/Resources << /Font << /F1 3 0 R /F2 4 0 R /F3 5 0 R >> >> "
                f"/Contents {stream_id} 0 R >>"
            ).encode("ascii")
        )

    objects[0] = b"<< /Type /Catalog /Pages 2 0 R >>"
    objects[1] = (
        f"<< /Type /Pages /Kids [{' '.join(f'{page_id} 0 R' for page_id in page_ids)}] "
        f"/Count {len(page_ids)} >>"
    ).encode("ascii")

    output = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for object_number, body in enumerate(objects, start=1):
        if body is None:
            raise RuntimeError(f"PDF object {object_number} was not generated.")
        offsets.append(len(output))
        output.extend(f"{object_number} 0 obj\n".encode("ascii"))
        output.extend(body)
        output.extend(b"\nendobj\n")

    xref_offset = len(output)
    output.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    output.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        output.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    output.extend(
        (
            f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref_offset}\n%%EOF\n"
        ).encode("ascii")
    )
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_bytes(output)


def main() -> None:
    """Generate the project guide PDF in the sibling docs directory."""
    pages = _make_pages()
    _write_pdf(pages)
    print(f"Generated {OUTPUT} ({len(pages)} pages, {OUTPUT.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
