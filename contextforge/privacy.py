from __future__ import annotations

import re
from typing import Any

from .models import MemoryRecord

_SECRET_PATTERNS = (
    (re.compile(r"(?i)\b(?:bearer|api[_ -]?key|token|secret)\s*[:=]\s*[^\s,;]+"), "[REDACTED_SECRET]"),
    (re.compile(r"\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b"), "[REDACTED_EMAIL]"),
    (re.compile(r"(?<!\d)(?:\+?\d[\s-]?){9,14}\d(?!\d)"), "[REDACTED_PHONE]"),
)


def redact_text(value: str) -> str:
    for pattern, replacement in _SECRET_PATTERNS:
        value = pattern.sub(replacement, value)
    return value


def redact_value(value: Any) -> Any:
    if isinstance(value, str):
        return redact_text(value)
    if isinstance(value, list):
        return [redact_value(item) for item in value]
    if isinstance(value, dict):
        return {str(key): redact_value(item) for key, item in value.items()}
    return value


def redact_memory(record: MemoryRecord) -> MemoryRecord:
    return record.model_copy(
        update={
            "source_observation": redact_text(record.source_observation),
            "source_context": redact_value(record.source_context),
            "source_action": redact_text(record.source_action),
            "source_outcome": redact_text(record.source_outcome),
            "generalized_experience": redact_text(record.generalized_experience),
            "concise_lessons": [redact_text(lesson) for lesson in record.concise_lessons],
            "tags": [redact_text(tag) for tag in record.tags],
            "provenance": redact_value(record.provenance),
        }
    )
