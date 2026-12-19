"""Application settings and lightweight `.env` loading."""

from __future__ import annotations

import math
import os
from dataclasses import dataclass
from pathlib import Path


def load_env_file(env_path: Path | None = None) -> None:
    """Load simple KEY=VALUE pairs without overriding existing environment values."""
    path = env_path or Path(".env")
    if not path.is_file():
        return

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip("\"'")
        if key:
            os.environ.setdefault(key, value)


@dataclass(frozen=True)
class Settings:
    """Validated configuration used by API, ingestion, and retrieval modules."""

    llm_mode: str
    cloud_api_key: str
    cloud_base_url: str
    cloud_model: str
    ollama_base_url: str
    embed_model: str
    local_llm_model: str
    upload_dir: Path
    chroma_dir: Path
    database_path: Path
    max_upload_bytes: int
    cors_origins: list[str]
    chunk_tokens: int
    chunk_overlap_tokens: int
    embedding_batch_size: int
    retrieval_top_k: int
    retrieval_candidates: int
    rrf_k: int
    vector_weight: float
    lexical_weight: float
    pdf_ocr_min_chars: int
    pdf_ocr_dpi: int
    spreadsheet_row_group_size: int
    rerank_mode: str
    rerank_candidate_limit: int
    vision_mode: str
    vision_allow_upload: bool
    vision_base_url: str
    vision_api_key: str
    vision_model: str
    vision_max_image_bytes: int


def load_settings() -> Settings:
    """Load environment configuration, validate the LLM mode, and set safe defaults."""
    load_env_file()
    llm_mode = os.getenv("LLM_MODE", "cloud").strip().lower()
    if llm_mode not in {"cloud", "local"}:
        raise ValueError("LLM_MODE must be either 'cloud' or 'local'.")

    max_upload_mb = int(os.getenv("MAX_UPLOAD_MB", "25"))
    if max_upload_mb < 1:
        raise ValueError("MAX_UPLOAD_MB must be a positive integer.")

    chunk_tokens = int(os.getenv("CHUNK_TOKENS", "450"))
    chunk_overlap_tokens = int(os.getenv("CHUNK_OVERLAP_TOKENS", "50"))
    if chunk_tokens < 1 or not 0 <= chunk_overlap_tokens < chunk_tokens:
        raise ValueError(
            "CHUNK_TOKENS must be positive and CHUNK_OVERLAP_TOKENS must be "
            "non-negative and smaller than CHUNK_TOKENS."
        )

    def positive_int(name: str, default: str) -> int:
        """Parse a positive integer environment value with a clear setting name."""
        value = int(os.getenv(name, default))
        if value < 1:
            raise ValueError(f"{name} must be a positive integer.")
        return value

    def positive_float(name: str, default: str) -> float:
        """Parse a positive floating-point environment value."""
        value = float(os.getenv(name, default))
        if not math.isfinite(value) or value <= 0:
            raise ValueError(f"{name} must be a positive number.")
        return value

    def env_bool(name: str, default: str) -> bool:
        """Parse an explicit true/false setting rather than relying on truthiness."""
        value = os.getenv(name, default).strip().lower()
        if value not in {"true", "false"}:
            raise ValueError(f"{name} must be 'true' or 'false'.")
        return value == "true"

    rerank_mode = os.getenv("RERANK_MODE", "off").strip().lower()
    if rerank_mode not in {"off", "token_overlap"}:
        raise ValueError("RERANK_MODE must be 'off' or 'token_overlap'.")

    vision_mode = os.getenv("VISION_MODE", "off").strip().lower()
    if vision_mode not in {"off", "cloud"}:
        raise ValueError("VISION_MODE must be 'off' or 'cloud'.")
    vision_allow_upload = env_bool("VISION_ALLOW_UPLOAD", "false")
    if vision_mode == "cloud" and not vision_allow_upload:
        raise ValueError(
            "VISION_ALLOW_UPLOAD=true is required when VISION_MODE=cloud."
        )

    vector_weight = positive_float("VECTOR_WEIGHT", "1.0")
    lexical_weight = positive_float("LEXICAL_WEIGHT", "1.0")
    embedding_batch_size = positive_int("EMBEDDING_BATCH_SIZE", "8")
    retrieval_top_k = positive_int("RETRIEVAL_TOP_K", "4")
    retrieval_candidates = positive_int("RETRIEVAL_CANDIDATES", "16")
    rerank_candidate_limit = positive_int("RERANK_CANDIDATE_LIMIT", "8")
    pdf_ocr_dpi = positive_int("PDF_OCR_DPI", "120")
    spreadsheet_row_group_size = positive_int(
        "SPREADSHEET_ROW_GROUP_SIZE", "20"
    )
    vision_max_image_mb = positive_int("VISION_MAX_IMAGE_MB", "5")
    maximums = {
        "EMBEDDING_BATCH_SIZE": (embedding_batch_size, 32),
        "RETRIEVAL_TOP_K": (retrieval_top_k, 40),
        "RETRIEVAL_CANDIDATES": (retrieval_candidates, 100),
        "RERANK_CANDIDATE_LIMIT": (rerank_candidate_limit, 16),
        "PDF_OCR_DPI": (pdf_ocr_dpi, 300),
        "SPREADSHEET_ROW_GROUP_SIZE": (spreadsheet_row_group_size, 100),
        "VISION_MAX_IMAGE_MB": (vision_max_image_mb, max_upload_mb),
    }
    for name, (value, maximum) in maximums.items():
        if value > maximum:
            raise ValueError(f"{name} cannot exceed {maximum}.")
    vision_base_url = (
        os.getenv("VISION_BASE_URL")
        or os.getenv("CLOUD_BASE_URL", "https://api.groq.com/openai/v1")
    ).rstrip("/")
    vision_api_key = (
        os.getenv("VISION_API_KEY") or os.getenv("CLOUD_API_KEY", "")
    ).strip()
    vision_model = os.getenv("VISION_MODEL", "").strip()
    if vision_mode == "cloud" and not vision_api_key:
        raise ValueError(
            "VISION_API_KEY or CLOUD_API_KEY is required when cloud vision is enabled."
        )
    if vision_mode == "cloud" and not vision_model:
        raise ValueError(
            "VISION_MODEL must name a vision-capable model when cloud vision is enabled."
        )

    return Settings(
        llm_mode=llm_mode,
        cloud_api_key=os.getenv("CLOUD_API_KEY", "").strip(),
        cloud_base_url=os.getenv(
            "CLOUD_BASE_URL", "https://api.groq.com/openai/v1"
        ).rstrip("/"),
        cloud_model=os.getenv("CLOUD_MODEL", "llama-3.3-70b-versatile").strip(),
        ollama_base_url=os.getenv(
            "OLLAMA_BASE_URL", "http://localhost:11434"
        ).rstrip("/"),
        embed_model=os.getenv("EMBED_MODEL", "nomic-embed-text").strip(),
        local_llm_model=os.getenv(
            "LOCAL_LLM_MODEL", "llama3.2:1b"
        ).strip(),
        upload_dir=Path(os.getenv("UPLOAD_DIR", "./uploads")),
        chroma_dir=Path(os.getenv("CHROMA_DIR", "./chroma_db")),
        database_path=Path(
            os.getenv("DATABASE_PATH", "./data/documents.sqlite3")
        ),
        max_upload_bytes=max_upload_mb * 1024 * 1024,
        cors_origins=[
            origin.strip()
            for origin in os.getenv(
                "CORS_ORIGINS",
                "http://localhost:3000,http://127.0.0.1:3000",
            ).split(",")
            if origin.strip()
        ],
        chunk_tokens=chunk_tokens,
        chunk_overlap_tokens=chunk_overlap_tokens,
        embedding_batch_size=embedding_batch_size,
        retrieval_top_k=retrieval_top_k,
        retrieval_candidates=retrieval_candidates,
        rrf_k=positive_int("RRF_K", "60"),
        vector_weight=vector_weight,
        lexical_weight=lexical_weight,
        pdf_ocr_min_chars=positive_int("PDF_OCR_MIN_CHARS", "20"),
        pdf_ocr_dpi=pdf_ocr_dpi,
        spreadsheet_row_group_size=spreadsheet_row_group_size,
        rerank_mode=rerank_mode,
        rerank_candidate_limit=rerank_candidate_limit,
        vision_mode=vision_mode,
        vision_allow_upload=vision_allow_upload,
        vision_base_url=vision_base_url,
        vision_api_key=vision_api_key,
        vision_model=vision_model,
        vision_max_image_bytes=vision_max_image_mb * 1024 * 1024,
    )


settings = load_settings()
