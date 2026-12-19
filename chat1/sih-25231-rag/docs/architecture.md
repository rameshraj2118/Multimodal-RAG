# Hybrid RAG Architecture

The diagram reflects the implemented data flow. Parsing, OCR/ASR, chunking,
embeddings, both retrieval indexes, and evaluation run locally. Cloud chat is
configurable; cloud image captioning is off unless explicitly opted in.

```mermaid
flowchart LR
    Browser["React + TypeScript UI"]
    API["FastAPI API<br/>upload / search / SSE chat / documents"]
    Pipeline["Serialized ingestion pipeline<br/>chunking + stable provenance"]
    Retriever["Hybrid retrieval service<br/>filters + bounded candidates"]
    Catalog["SQLite catalog<br/>documents + chunk metadata"]
    FTS["SQLite FTS5<br/>BM25 keyword index"]
    Chroma["Persistent ChromaDB<br/>local vector index"]
    Ollama["Ollama on CPU<br/>nomic-embed-text"]
    Parsers["Incremental local parsers<br/>PyMuPDF + optional page OCR<br/>DOCX + CSV + read-only XLSX<br/>Tesseract + faster-whisper"]
    Originals["Local original files"]
    RRF["Weighted Reciprocal Rank Fusion<br/>dedupe + optional token-overlap rerank"]
    Answer["Grounded streaming answer"]
    LLM["Cloud OpenAI-compatible chat<br/>or local Ollama chat"]
    Vision["Optional cloud vision<br/>explicit upload opt-in"]
    Eval["Offline evaluation CLI<br/>Recall@K / Precision@K / MRR / latency"]
    Reindex["One-time reindex CLI"]

    Browser -->|"Upload / search / ask"| API
    API --> Originals
    API --> Catalog
    API --> Pipeline
    Pipeline --> Parsers
    Parsers -->|"segments + source locations"| Pipeline
    Pipeline -->|"local embeddings"| Ollama
    Pipeline -->|"chunk text + metadata"| Chroma
    Pipeline -->|"chunk text + metadata"| Catalog
    Catalog --> FTS
    API --> Retriever
    Retriever -->|"query embedding"| Ollama
    Chroma -->|"semantic candidates"| Retriever
    FTS -->|"lexical candidates"| Retriever
    Retriever --> RRF
    RRF -->|"ranked, source-labeled chunks"| API
    API --> Answer
    Answer --> LLM
    LLM -->|"tokens + source citations"| API
    API --> Browser
    Parsers -. "only with VISION_MODE=cloud and VISION_ALLOW_UPLOAD=true" .-> Vision
    Vision -. "visual description; OCR remains separate" .-> API
    Reindex -->|"rebuild old chunks/indexes from originals"| Pipeline
    Eval -->|"same vector / hybrid / reranked paths"| RRF
    Eval -->|"optional, explicit generation timing"| LLM
```

## Index and source lifecycle

1. `/api/upload` streams an upload to a generated local path and inserts a SQLite
   document row.
2. The serialized ingestion pipeline consumes parser segments incrementally. Every
   segment retains its extraction method, modality, and page/section/sheet/row/time
   location.
3. Token chunks use stable IDs and persist matching metadata to ChromaDB and SQLite.
   SQLite FTS5 triggers index the text column. Chroma uses embeddings obtained through
   the local Ollama HTTP API; it does not load a Python embedding model.
4. Search runs the semantic and lexical retrievers separately with the same filters.
   Weighted RRF merges by chunk ID, records `semantic`, `lexical`, or `both`, and
   returns stored source citations. If FTS5 is unavailable, the service logs the
   problem and returns vector-ranked results.
5. After a code upgrade, run `python -m app.reindex` from `api/` to replace legacy
   vector metadata and populate FTS for already uploaded documents. Startup never
   re-embeds the corpus.
6. `/api/chat` uses retrieved excerpts only and streams tokens followed by citations.
   The cloud receives the question and retrieved excerpts in cloud mode; local mode
   uses Ollama. A grounding prompt is not a guarantee against model mistakes or
   malicious document instructions.

## Resource and privacy boundaries

- PDF pages and spreadsheet row groups are processed incrementally; images are
  rendered one page at a time and image OCR uses the existing pixel limit.
- Audio remains faster-whisper `tiny.en`, CPU/int8, two threads, one worker.
- Ingestion remains serialized. Chunk, batch, top-K, OCR DPI, row-group, and container
  limits are configurable within validated safe bounds.
- Vision mode defaults off. Both `VISION_MODE=cloud` and
  `VISION_ALLOW_UPLOAD=true` plus credentials/model configuration are required; the
  dashboard displays a disclosure while it is active.
- API/UI container limits do not include host Ollama or certify total machine RAM.
  No target-laptop resource benchmark is claimed.
