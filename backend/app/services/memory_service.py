"""Memory suggestion and user-scoped management helpers."""

import re
from typing import List

from app.schemas.memory import MemoryCategory, MemorySuggestionOut


_PATTERNS: list[tuple[re.Pattern[str], MemoryCategory]] = [
    (re.compile(r"\b(?:respond|reply|speak|write)\s+in\s+[A-Za-z]+", re.I), "language"),
    (re.compile(r"\b(?:prefer|use|always\s+use)\s+(?:python|typescript|react|fastapi|sql|rust|go)\b", re.I), "technical"),
    (re.compile(r"\b(?:working\s+on|building|my\s+project)\b", re.I), "project"),
    (re.compile(r"\b(?:concise|brief|detailed|step-by-step|bullet\s+points)\b", re.I), "style"),
    (re.compile(r"\b(?:always|never|remember\s+that|from\s+now\s+on)\b", re.I), "instruction"),
]


def extract_memory_suggestions(text: str) -> List[MemorySuggestionOut]:
    """Identify candidate user preferences from text for explicit user approval."""
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]
    suggestions: List[MemorySuggestionOut] = []
    seen = set()

    for sentence in sentences:
        if len(sentence) < 8 or len(sentence) > 280:
            continue
        for pattern, category in _PATTERNS:
            if pattern.search(sentence):
                normalized = sentence.lower()
                if normalized not in seen:
                    seen.add(normalized)
                    suggestions.append(
                        MemorySuggestionOut(
                            memory_content=sentence,
                            memory_category=category,
                        )
                    )
                break

    return suggestions[:5]
