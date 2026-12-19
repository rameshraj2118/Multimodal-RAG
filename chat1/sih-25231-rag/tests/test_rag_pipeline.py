import tiktoken

from api.app.ingestion.parsers import ExtractedSegment
from api.app.ingestion.pipeline import iter_chunks


def test_chunking_overlaps_and_preserves_source_metadata():
    """Keep 450-token chunks, exact overlap, and original source location."""
    tokenizer = tiktoken.get_encoding("cl100k_base")
    repeated_token = tokenizer.encode(" apple")[0]
    text = tokenizer.decode([repeated_token] * 900)
    segments: list[ExtractedSegment] = [
        {"text": text, "location": {"page": 3}}
    ]

    chunks = list(iter_chunks(segments, "doc-1", "manual.pdf", "pdf"))
    chunk_tokens = [tokenizer.encode(chunk["text"]) for chunk in chunks]

    assert [len(tokens) for tokens in chunk_tokens] == [450, 450, 100]
    assert chunk_tokens[0][-50:] == chunk_tokens[1][:50]
    metadata = chunks[0]["metadata"]
    assert metadata["doc_id"] == "doc-1"
    assert metadata["document_id"] == "doc-1"
    assert metadata["filename"] == "manual.pdf"
    assert metadata["original_filename"] == "manual.pdf"
    assert metadata["file_type"] == "pdf"
    assert metadata["location"] == "page 3"
    assert metadata["page"] == 3
    assert metadata["page_number"] == 3
    assert metadata["modality"] == "document"
    assert metadata["extraction_method"] == "pymupdf"
    assert metadata["storage_ref"] == "manual.pdf"
    assert chunks[0]["id"] == metadata["chunk_id"]
    assert chunks[0]["id"] == list(
        iter_chunks(segments, "doc-1", "manual.pdf", "pdf")
    )[0]["id"]


def test_chunking_keeps_segments_at_distinct_locations():
    """Never merge segments whose source locations differ."""
    segments: list[ExtractedSegment] = [
        {"text": "first page text", "location": {"page": 1}},
        {"text": "second page text", "location": {"page": 2}},
    ]

    chunks = list(iter_chunks(segments, "doc-2", "book.pdf", "pdf"))

    assert [chunk["metadata"]["location"] for chunk in chunks] == [
        "page 1",
        "page 2",
    ]
