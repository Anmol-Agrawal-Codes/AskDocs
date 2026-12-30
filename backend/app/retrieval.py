"""Page-aware chunking and in-memory vector retrieval for uploaded PDFs."""

from threading import RLock
from uuid import UUID, uuid4

from chromadb import EphemeralClient
from chromadb.api.types import Documents, EmbeddingFunction
from chromadb.utils.embedding_functions import DefaultEmbeddingFunction

from app.models import Document, IndexedDocument, RetrievedChunk, TextChunk

CHUNK_SIZE_WORDS = 180
CHUNK_OVERLAP_WORDS = 40


class UnknownDocumentError(ValueError):
    pass


def chunk_pages(document: Document) -> list[TextChunk]:
    """Split pages into overlapping passages without losing page citations."""
    chunks: list[TextChunk] = []
    step = CHUNK_SIZE_WORDS - CHUNK_OVERLAP_WORDS

    for page in document.pages:
        words = page.text.split()
        page_number = page.page_number
        start = 0
        while start < len(words):
            end = min(start + CHUNK_SIZE_WORDS, len(words))
            if len(words) - end <= CHUNK_OVERLAP_WORDS:
                end = len(words)

            chunks.append(
                TextChunk(
                    text=" ".join(words[start:end]),
                    page_number=page_number,
                    chunk_index=len(chunks),
                )
            )
            if end == len(words):
                break
            start = end - CHUNK_OVERLAP_WORDS

    return chunks


class RetrievalStore:
    """Index documents in process memory and search only within the chosen document."""

    def __init__(
        self,
        embedding_function: EmbeddingFunction[Documents] | None = None,
    ) -> None:
        self._client = EphemeralClient()
        self._collection = self._client.create_collection(
            name=f"studyspace_{uuid4().hex}",
            embedding_function=embedding_function or DefaultEmbeddingFunction(),
            metadata={"hnsw:space": "cosine"},
        )
        self._documents: dict[UUID, IndexedDocument] = {}
        self._lock = RLock()

    def index_document(
        self,
        document: Document,
    ) -> IndexedDocument:
        chunks = chunk_pages(document)
        if not chunks:
            raise ValueError("The document contains no text to index.")

        document_id = uuid4()
        with self._lock:
            self._collection.add(
                ids=[f"{document_id}:{chunk.chunk_index}" for chunk in chunks],
                documents=[chunk.text for chunk in chunks],
                metadatas=[
                    {
                        "document_id": str(document_id),
                        "filename": document.filename,
                        "page_number": chunk.page_number,
                        "chunk_index": chunk.chunk_index,
                    }
                    for chunk in chunks
                ],
            )
            indexed_document = IndexedDocument(
                document_id=document_id,
                filename=document.filename,
                page_count=document.page_count,
                chunk_count=len(chunks),
            )
            self._documents[document_id] = indexed_document
            return indexed_document

    def search(
        self,
        document_id: UUID,
        query: str,
        top_k: int,
    ) -> list[RetrievedChunk]:
        with self._lock:
            document = self._documents.get(document_id)
            if document is None:
                raise UnknownDocumentError("The indexed document was not found.")

            matches = self._collection.query(
                query_texts=[query],
                n_results=min(top_k, document.chunk_count),
                where={"document_id": str(document_id)},
                include=["documents", "metadatas"],
            )

        documents = matches["documents"]
        metadatas = matches["metadatas"]
        if not documents or not metadatas or documents[0] is None or metadatas[0] is None:
            return []

        return [
            RetrievedChunk(
                filename=str(metadata["filename"]),
                page_number=int(metadata["page_number"]),
                text=text,
            )
            for text, metadata in zip(documents[0], metadatas[0])
        ]
