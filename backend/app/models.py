"""Shared domain types for PDF documents and retrieval results."""

from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True, slots=True)
class DocumentPage:
    """Extracted text and its one-based source page number."""

    page_number: int
    text: str


@dataclass(frozen=True, slots=True)
class Document:
    """A named PDF represented by its extracted pages."""

    filename: str
    pages: tuple[DocumentPage, ...]

    @property
    def page_count(self) -> int:
        return len(self.pages)


@dataclass(frozen=True, slots=True)
class TextChunk:
    """An overlapping passage and the page it came from."""

    text: str
    page_number: int
    chunk_index: int


@dataclass(frozen=True, slots=True)
class IndexedDocument:
    """Temporary index metadata used to scope searches to one PDF."""

    document_id: UUID
    filename: str
    page_count: int
    chunk_count: int


@dataclass(frozen=True, slots=True)
class RetrievedChunk:
    """A matched passage with its source document and page."""

    filename: str
    page_number: int
    text: str
