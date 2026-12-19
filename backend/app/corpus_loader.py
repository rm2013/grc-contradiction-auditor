"""Corpus loading, section parsing, chunking, and token estimation."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from .config import CORPUS_DIR

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
_TOKEN_RE = re.compile(r"\w+|[^\w\s]")


def estimate_tokens(text: str) -> int:
    """Deterministic, tokenizer-agnostic estimate for cost and context sizing.

    Words are split into roughly four-character units and punctuation counts as
    one token.  The estimate is deliberately conservative and is replaced with
    provider-reported usage whenever the live API returns it.
    """
    if not text:
        return 0
    total = 0
    for token in _TOKEN_RE.findall(text):
        if token[0].isalnum() or token[0] == "_":
            total += max(1, math.ceil(len(token) / 4))
        else:
            total += 1
    return total


@dataclass(frozen=True, slots=True)
class Section:
    heading: str
    level: int
    line_start: int
    line_end: int
    text: str
    body: str
    tokens: int


@dataclass(frozen=True, slots=True)
class CorpusDocument:
    doc_id: str
    file_name: str
    title: str
    raw_text: str
    sections: tuple[Section, ...]
    tokens: int


@dataclass(frozen=True, slots=True)
class Chunk:
    id: str
    doc_name: str
    section: str
    text: str
    line_start: int
    tokens: int


def _title_from_text(text: str, fallback: str) -> str:
    for line in text.splitlines():
        match = _HEADING_RE.match(line)
        if match and len(match.group(1)) == 1:
            return match.group(2).strip()
    return fallback


def _parse_sections(raw_text: str) -> tuple[Section, ...]:
    lines = raw_text.splitlines()
    heading_positions: list[tuple[int, int, str]] = []
    for index, line in enumerate(lines):
        match = _HEADING_RE.match(line)
        if match:
            heading_positions.append((index, len(match.group(1)), match.group(2).strip()))

    if not heading_positions:
        text = raw_text.strip()
        return (
            Section(
                heading="Document",
                level=1,
                line_start=1,
                line_end=max(1, len(lines)),
                text=text,
                body=text,
                tokens=estimate_tokens(text),
            ),
        )

    sections: list[Section] = []
    if heading_positions[0][0] > 0:
        preamble = "\n".join(lines[: heading_positions[0][0]]).strip()
        if preamble:
            sections.append(
                Section(
                    heading="Document Header",
                    level=0,
                    line_start=1,
                    line_end=heading_positions[0][0],
                    text=preamble,
                    body=preamble,
                    tokens=estimate_tokens(preamble),
                )
            )

    for position, (line_index, level, heading) in enumerate(heading_positions):
        end_index = (
            heading_positions[position + 1][0]
            if position + 1 < len(heading_positions)
            else len(lines)
        )
        section_lines = lines[line_index:end_index]
        text = "\n".join(section_lines).strip()
        body = "\n".join(section_lines[1:]).strip()
        sections.append(
            Section(
                heading=heading,
                level=level,
                line_start=line_index + 1,
                line_end=end_index,
                text=text,
                body=body,
                tokens=estimate_tokens(text),
            )
        )
    return tuple(sections)


@lru_cache(maxsize=4)
def load_corpus(corpus_dir: str | Path = CORPUS_DIR) -> tuple[CorpusDocument, ...]:
    """Load every Markdown/text document in the corpus directory, sorted by name."""
    directory = Path(corpus_dir)
    if not directory.exists():
        raise FileNotFoundError(f"Corpus directory does not exist: {directory}")

    paths = sorted(
        [path for path in directory.iterdir() if path.is_file() and path.suffix.lower() in {".md", ".txt"}],
        key=lambda path: path.name,
    )
    if not paths:
        raise FileNotFoundError(f"No Markdown or text documents found in {directory}")

    documents: list[CorpusDocument] = []
    for path in paths:
        raw_text = path.read_text(encoding="utf-8")
        sections = _parse_sections(raw_text)
        documents.append(
            CorpusDocument(
                doc_id=path.stem,
                file_name=path.name,
                title=_title_from_text(raw_text, path.stem.replace("_", " ").title()),
                raw_text=raw_text,
                sections=sections,
                tokens=estimate_tokens(raw_text),
            )
        )
    return tuple(documents)


def document_map(documents: tuple[CorpusDocument, ...] | None = None) -> dict[str, CorpusDocument]:
    docs = documents if documents is not None else load_corpus()
    return {doc.file_name: doc for doc in docs}


def _split_oversized(text: str, max_chars: int, overlap: int) -> list[str]:
    pieces: list[str] = []
    start = 0
    while start < len(text):
        end = min(len(text), start + max_chars)
        if end < len(text):
            boundary = text.rfind("\n", start, end)
            if boundary > start + max_chars // 2:
                end = boundary
        pieces.append(text[start:end].strip())
        if end >= len(text):
            break
        start = max(start + 1, end - overlap)
    return [piece for piece in pieces if piece]


def chunk_documents(
    documents: tuple[CorpusDocument, ...] | None = None,
    max_chars: int = 900,
    overlap: int = 120,
) -> list[Chunk]:
    """Chunk by policy section, preserving headings and clause context."""
    docs = documents if documents is not None else load_corpus()
    chunks: list[Chunk] = []
    for doc in docs:
        for section in doc.sections:
            if len(section.text) <= max_chars:
                pieces = [section.text]
            else:
                pieces = _split_oversized(section.text, max_chars, overlap)
            for index, piece in enumerate(pieces):
                chunks.append(
                    Chunk(
                        id=f"{doc.file_name}::{section.line_start}::{index}",
                        doc_name=doc.file_name,
                        section=section.heading,
                        text=piece,
                        line_start=section.line_start,
                        tokens=estimate_tokens(piece),
                    )
                )
    return chunks


def corpus_stats(
    documents: tuple[CorpusDocument, ...] | None = None,
    chunks: list[Chunk] | None = None,
) -> dict[str, int]:
    docs = documents if documents is not None else load_corpus()
    chunk_list = chunks if chunks is not None else chunk_documents(docs)
    return {
        "documents": len(docs),
        "sections": sum(len(doc.sections) for doc in docs),
        "chunks": len(chunk_list),
        "total_tokens": sum(doc.tokens for doc in docs),
        "total_characters": sum(len(doc.raw_text) for doc in docs),
    }


def normalize_text(text: str) -> str:
    """Normalize whitespace for grounded-citation checks."""
    return re.sub(r"\s+", " ", text).strip().lower()


def quote_is_grounded(document: CorpusDocument, quote: str) -> bool:
    if quote.strip() in document.raw_text:
        return True
    return normalize_text(quote) in normalize_text(document.raw_text)
