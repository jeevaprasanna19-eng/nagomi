"""Token estimation, text chunking, and lexical relevance scoring utilities."""

import math
import re
from collections import Counter
from typing import Dict, Iterable, List

_WORD_RE = re.compile(r"[a-zA-Z0-9_]+")
_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "has",
    "he", "in", "is", "it", "its", "of", "on", "that", "the", "to", "was",
    "were", "will", "with", "what", "when", "where", "which", "who", "why",
    "how", "this", "these", "those", "you", "your", "i", "me", "my", "we",
    "our", "they", "their", "or", "but", "not", "can", "could", "should",
    "would", "do", "does", "did", "please", "about",
}


def estimate_tokens(text: str) -> int:
    """Estimate token count conservatively (~3.5 characters per token + framing)."""
    if not text:
        return 0
    return max(1, math.ceil(len(text) / 3.5))


def estimate_messages_tokens(messages: Iterable[Dict[str, str]]) -> int:
    """Estimate total prompt tokens across OpenAI-style chat messages."""
    total = 3  # Conversation priming overhead
    for msg in messages:
        total += 4  # Role/message envelope overhead
        total += estimate_tokens(msg.get("role", ""))
        total += estimate_tokens(msg.get("content", ""))
    return total


def tokenize_terms(text: str) -> List[str]:
    """Extract normalized non-stopword search terms from text."""
    words = [w.lower() for w in _WORD_RE.findall(text)]
    filtered = [w for w in words if len(w) > 1 and w not in _STOPWORDS]
    return filtered if filtered else words


def score_text_relevance(query: str, candidate: str) -> float:
    """Compute bounded lexical similarity + phrase match score in [0.0, 1.0+]."""
    q_terms = tokenize_terms(query)
    c_terms = tokenize_terms(candidate)
    if not q_terms or not c_terms:
        return 0.0

    q_counts = Counter(q_terms)
    c_counts = Counter(c_terms)
    shared = set(q_counts.keys()) & set(c_counts.keys())
    if not shared:
        return 0.0

    dot = sum(q_counts[t] * c_counts[t] for t in shared)
    q_norm = math.sqrt(sum(v * v for v in q_counts.values()))
    c_norm = math.sqrt(sum(v * v for v in c_counts.values()))
    cosine = dot / (q_norm * c_norm) if q_norm and c_norm else 0.0

    coverage = len(shared) / len(set(q_terms))
    phrase_bonus = 0.2 if query.strip().lower() in candidate.lower() else 0.0
    return round((0.65 * cosine) + (0.35 * coverage) + phrase_bonus, 4)


def chunk_text(
    text: str,
    chunk_size_tokens: int = 360,
    overlap_tokens: int = 50,
) -> List[str]:
    """Split extracted document text into overlapping chunks respecting paragraph bounds."""
    cleaned = re.sub(r"\r\n?", "\n", text).strip()
    if not cleaned:
        return []

    max_chars = max(200, int(chunk_size_tokens * 3.5))
    overlap_chars = max(0, min(max_chars // 2, int(overlap_tokens * 3.5)))

    paragraphs = [p.strip() for p in re.split(r"\n{2,}", cleaned) if p.strip()]
    chunks: List[str] = []
    current = ""

    def flush_long_block(block: str) -> None:
        start = 0
        step = max(100, max_chars - overlap_chars)
        while start < len(block):
            piece = block[start : start + max_chars].strip()
            if piece:
                chunks.append(piece)
            if start + max_chars >= len(block):
                break
            start += step

    for para in paragraphs:
        if len(para) > max_chars:
            if current:
                chunks.append(current.strip())
                current = ""
            flush_long_block(para)
            continue

        candidate = f"{current}\n\n{para}".strip() if current else para
        if len(candidate) <= max_chars:
            current = candidate
        else:
            if current:
                chunks.append(current.strip())
                tail = current[-overlap_chars:].strip() if overlap_chars else ""
                current = f"{tail}\n\n{para}".strip() if tail else para
            else:
                current = para

    if current.strip():
        chunks.append(current.strip())

    return chunks
