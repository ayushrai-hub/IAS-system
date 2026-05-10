"""
chunker.py — Document chunking utilities for IAS system.
Handles long documents with overlap, Hindi text boundary awareness.
"""
import re
from typing import Optional
from .config import CHUNK_SIZE, CHUNK_OVERLAP, CHUNK_MIN_SIZE

logger = __import__('logging').getLogger(__name__)

LONG_DOC_THRESHOLD = 6000


def is_long_document(text: str, threshold: Optional[int] = None) -> bool:
    """Check if text exceeds threshold and needs chunking."""
    if threshold is None:
        threshold = LONG_DOC_THRESHOLD
    return len(text) > threshold


def split_at_sentence_boundary(text: str, max_len: int) -> str:
    """Split text at sentence boundary near max_len, preferring Hindi danda."""
    if len(text) <= max_len:
        return text

    # Try Hindi danda (।)
    for sep in ["।\n", "। ", "॥\n", "॥ ", ".\n", ". "]:
        idx = text.rfind(sep, 0, max_len)
        if idx > max_len * 0.5:
            return text[:idx + len(sep.strip())]

    # Fallback: newline
    idx = text.rfind("\n", 0, max_len)
    if idx > max_len * 0.5:
        return text[:idx]

    # Last resort: space
    idx = text.rfind(" ", 0, max_len)
    if idx > max_len * 0.3:
        return text[:idx]

    return text[:max_len]


def chunk_text(text: str, chunk_size: Optional[int] = None,
               overlap: Optional[int] = None,
               min_size: Optional[int] = None) -> list[dict]:
    """
    Chunk text into overlapping segments for AI processing.
    Respects sentence boundaries for Hindi/English.

    Args:
        text: Input text to chunk
        chunk_size: Target chunk size in chars (default: config.CHUNK_SIZE)
        overlap: Overlap between chunks in chars (default: config.CHUNK_OVERLAP)
        min_size: Minimum chunk size to keep (default: config.CHUNK_MIN_SIZE)

    Returns:
        List of dicts: [{"index": 0, "text": "...", "start": 0, "end": 4000}, ...]
    """
    chunk_size = chunk_size or CHUNK_SIZE
    overlap = overlap or CHUNK_OVERLAP
    min_size = min_size or CHUNK_MIN_SIZE

    if not text or len(text.strip()) < min_size:
        return [{"index": 0, "text": text or "", "start": 0, "end": len(text or "")}]

    chunks = []
    start = 0
    index = 0
    text_len = len(text)

    while start < text_len:
        end = min(start + chunk_size, text_len)

        if end < text_len:
            segment = text[start:end]
            split = split_at_sentence_boundary(segment, chunk_size)
            end = start + len(split)
        else:
            segment = text[start:]

        chunk_text_segment = text[start:end].strip()
        if len(chunk_text_segment) >= min_size:
            chunks.append({
                "index": index,
                "text": chunk_text_segment,
                "start": start,
                "end": end,
            })
            index += 1

        next_start = end - overlap
        if next_start <= start:
            next_start = end
        start = next_start

        if index > 100:
            logger.warning(f"Chunking exceeded 100 chunks, truncating")
            break

    if not chunks:
        chunks = [{"index": 0, "text": text[:chunk_size], "start": 0, "end": min(chunk_size, text_len)}]

    logger.info(f"Chunked {text_len} chars → {len(chunks)} chunks (size={chunk_size}, overlap={overlap})")
    return chunks