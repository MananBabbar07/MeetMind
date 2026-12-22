import importlib
import re
from dataclasses import dataclass, field
from typing import Any, Protocol

from app.db.models.policy import PIIMode

_PATTERNS: dict[str, re.Pattern[str]] = {
    "EMAIL_ADDRESS": re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
    "PHONE_NUMBER": re.compile(r"\b(?:\+?\d{1,3}[\s.-]?)?\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4}\b"),
    "CREDIT_CARD": re.compile(r"\b(?:\d[ -]*?){13,16}\b"),
    "US_SSN": re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
}


@dataclass(frozen=True, slots=True)
class PIIMappingEntry:
    placeholder: str
    entity_type: str
    original_value: str


@dataclass(frozen=True, slots=True)
class PIIRedactionResult:
    redacted_text: str
    mappings: list[PIIMappingEntry] = field(default_factory=list)


class PIIRedactor(Protocol):
    def redact(
        self,
        text: str,
        *,
        entity_types: list[str],
        mode: PIIMode,
        existing_mappings: dict[str, str] | None = None,
    ) -> PIIRedactionResult: ...


def restore_placeholders(text: str, mappings: dict[str, str]) -> str:
    restored = text
    for placeholder, original in mappings.items():
        restored = restored.replace(placeholder, original)
    return restored


def _apply_spans(
    text: str,
    spans: list[tuple[int, int, str]],
    *,
    mode: PIIMode,
    existing_mappings: dict[str, str] | None,
) -> PIIRedactionResult:
    if not spans:
        return PIIRedactionResult(redacted_text=text, mappings=[])

    spans_sorted = sorted(spans, key=lambda item: (item[0], -(item[1] - item[0])))
    filtered: list[tuple[int, int, str]] = []
    last_end = -1
    for start, end, entity_type in spans_sorted:
        if start < last_end:
            continue
        filtered.append((start, end, entity_type))
        last_end = end

    value_to_placeholder: dict[str, str] = {}
    if existing_mappings:
        for placeholder, original in existing_mappings.items():
            value_to_placeholder[original] = placeholder

    counters: dict[str, int] = {}
    new_mappings: list[PIIMappingEntry] = []
    parts: list[str] = []
    cursor = 0

    for start, end, entity_type in filtered:
        parts.append(text[cursor:start])
        original = text[start:end]
        if mode == PIIMode.MASK:
            parts.append("*" * len(original))
        else:
            existing = value_to_placeholder.get(original)
            if existing is None:
                counters[entity_type] = counters.get(entity_type, 0) + 1
                placeholder = f"<{entity_type}_{counters[entity_type]}>"
                while existing_mappings and placeholder in existing_mappings:
                    counters[entity_type] += 1
                    placeholder = f"<{entity_type}_{counters[entity_type]}>"
                value_to_placeholder[original] = placeholder
                new_mappings.append(
                    PIIMappingEntry(
                        placeholder=placeholder,
                        entity_type=entity_type,
                        original_value=original,
                    )
                )
            else:
                placeholder = existing
            parts.append(placeholder)
        cursor = end

    parts.append(text[cursor:])
    return PIIRedactionResult(redacted_text="".join(parts), mappings=new_mappings)


class RegexPIIRedactor:
    def redact(
        self,
        text: str,
        *,
        entity_types: list[str],
        mode: PIIMode,
        existing_mappings: dict[str, str] | None = None,
    ) -> PIIRedactionResult:
        if mode == PIIMode.OFF or not entity_types:
            return PIIRedactionResult(redacted_text=text, mappings=[])
        spans: list[tuple[int, int, str]] = []
        for entity_type in entity_types:
            pattern = _PATTERNS.get(entity_type)
            if pattern is None:
                continue
            for match in pattern.finditer(text):
                spans.append((match.start(), match.end(), entity_type))
        return _apply_spans(text, spans, mode=mode, existing_mappings=existing_mappings)


class PresidioPIIRedactor:
    def __init__(self) -> None:
        self._analyzer: Any = None

    def _load(self) -> Any:
        if self._analyzer is None:
            module = importlib.import_module("presidio_analyzer")
            self._analyzer = module.AnalyzerEngine()
        return self._analyzer

    def redact(
        self,
        text: str,
        *,
        entity_types: list[str],
        mode: PIIMode,
        existing_mappings: dict[str, str] | None = None,
    ) -> PIIRedactionResult:
        if mode == PIIMode.OFF or not entity_types:
            return PIIRedactionResult(redacted_text=text, mappings=[])
        analyzer = self._load()
        results = analyzer.analyze(text=text, entities=entity_types, language="en")
        spans = [(int(res.start), int(res.end), str(res.entity_type)) for res in results]
        return _apply_spans(text, spans, mode=mode, existing_mappings=existing_mappings)


def build_pii_redactor(backend: str) -> PIIRedactor:
    if backend == "presidio":
        return PresidioPIIRedactor()
    return RegexPIIRedactor()
