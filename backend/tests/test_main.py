from io import BytesIO
import json
from typing import Any

import httpx
import pytest
from chromadb.api.types import Documents, EmbeddingFunction, Embeddings
from fastapi.testclient import TestClient

from app.main import MAX_PDF_SIZE_BYTES, app
from app.models import Document, DocumentPage
from app.retrieval import RetrievalStore, chunk_pages

client = TestClient(app)


class TopicEmbeddingFunction(EmbeddingFunction[Documents]):
    def __init__(self) -> None:
        pass

    @staticmethod
    def name() -> str:
        return "topic-test"

    @staticmethod
    def get_config() -> dict[str, Any]:
        return {}

    @staticmethod
    def build_from_config(config: dict[str, Any]) -> "TopicEmbeddingFunction":
        return TopicEmbeddingFunction()

    def __call__(self, input: Documents) -> Embeddings:
        vectors = []
        for text in input:
            lowered = text.lower()
            vectors.append(
                [
                    float("photosynthesis" in lowered),
                    float("mitochondria" in lowered),
                ]
            )
        return vectors


def test_health_check() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_homepage_serves_studyspace_frontend() -> None:
    response = client.get("/")

    assert response.status_code == 200
    assert "Studyspace — your notes, in focus" in response.text
    assert client.get("/static/app.js").status_code == 200


def make_pdf(*page_texts: str) -> bytes:
    page_ids = [3 + 2 * index for index in range(len(page_texts))]
    font_id = 3 + 2 * len(page_texts)
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        (
            f"<< /Type /Pages /Kids [{' '.join(f'{page_id} 0 R' for page_id in page_ids)}] "
            f"/Count {len(page_texts)} >>"
        ).encode(),
    ]
    for page_id, text in zip(page_ids, page_texts):
        escaped_text = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        stream = f"BT /F1 12 Tf 72 720 Td ({escaped_text}) Tj ET".encode()
        objects.extend(
            [
                (
                    f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
                    f"/Resources << /Font << /F1 {font_id} 0 R >> >> "
                    f"/Contents {page_id + 1} 0 R >>"
                ).encode(),
                f"<< /Length {len(stream)} >>\nstream\n".encode()
                + stream
                + b"\nendstream",
            ]
        )
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")

    pdf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for object_id, body in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf.extend(f"{object_id} 0 obj\n".encode() + body + b"\nendobj\n")

    xref_offset = len(pdf)
    pdf.extend(f"xref\n0 {len(objects) + 1}\n".encode())
    pdf.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        pdf.extend(f"{offset:010} 00000 n \n".encode())
    pdf.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref_offset}\n%%EOF\n".encode()
    )
    return bytes(pdf)


def test_extract_returns_text_and_page_numbers() -> None:
    response = client.post(
        "/documents/extract",
        files={"file": ("lecture.pdf", make_pdf("First page", "Second page"), "application/pdf")},
    )

    assert response.status_code == 200
    assert response.json() == {
        "filename": "lecture.pdf",
        "page_count": 2,
        "pages": [
            {"page_number": 1, "text": "First page"},
            {"page_number": 2, "text": "Second page"},
        ],
    }


def test_extract_rejects_invalid_pdf() -> None:
    response = client.post(
        "/documents/extract",
        files={"file": ("notes.pdf", b"not a PDF", "application/pdf")},
    )

    assert response.status_code == 422
    assert response.json()["detail"] == "The uploaded file is not a readable PDF."


def test_extract_rejects_pdf_without_text() -> None:
    response = client.post(
        "/documents/extract",
        files={"file": ("scan.pdf", make_pdf(""), "application/pdf")},
    )

    assert response.status_code == 422
    assert response.json()["detail"] == "No extractable text was found in the PDF."


def test_extract_rejects_empty_file() -> None:
    response = client.post(
        "/documents/extract",
        files={"file": ("empty.pdf", b"", "application/pdf")},
    )

    assert response.status_code == 422
    assert response.json()["detail"] == "The uploaded file is empty."


def test_extract_rejects_oversized_pdf() -> None:
    response = client.post(
        "/documents/extract",
        files={
            "file": (
                "large.pdf",
                b"x" * (MAX_PDF_SIZE_BYTES + 1),
                "application/pdf",
            )
        },
    )

    assert response.status_code == 413


def test_chunk_pages_overlaps_chunks_and_preserves_page_numbers() -> None:
    document = Document(
        filename="notes.pdf",
        pages=(
            DocumentPage(
                page_number=4,
                text=" ".join(f"word{index}" for index in range(450)),
            ),
            DocumentPage(page_number=5, text="A separate page"),
        ),
    )

    chunks = chunk_pages(document)

    assert [chunk.page_number for chunk in chunks] == [4, 4, 4, 5]
    assert chunks[0].text.split()[-40:] == chunks[1].text.split()[:40]
    assert chunks[1].text.split()[-40:] == chunks[2].text.split()[:40]
    assert chunks[3].text == "A separate page"

    short_tail = chunk_pages(
        Document(
            filename="short.pdf",
            pages=(
                DocumentPage(
                    page_number=6,
                    text=" ".join(f"word{index}" for index in range(181)),
                ),
            ),
        )
    )
    assert len(short_tail) == 1


def test_index_and_search_returns_matching_passage_with_page_citation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    store = RetrievalStore(embedding_function=TopicEmbeddingFunction())
    monkeypatch.setattr(app.state, "retrieval_store", store, raising=False)
    pdf = make_pdf(
        "Photosynthesis converts light energy into chemical energy.",
        "Mitochondria produce energy for the cell.",
    )

    index_response = client.post(
        "/documents/index",
        files={"file": ("biology.pdf", pdf, "application/pdf")},
    )
    assert index_response.status_code == 200
    indexed = index_response.json()
    assert indexed["chunk_count"] == 2

    search_response = client.post(
        "/documents/search",
        json={"document_id": indexed["document_id"], "query": "photosynthesis", "top_k": 2},
    )

    assert search_response.status_code == 200
    assert search_response.json()["results"][0] == {
        "filename": "biology.pdf",
        "page_number": 1,
        "text": "Photosynthesis converts light energy into chemical energy.",
    }


def test_search_rejects_unknown_document_and_blank_query(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        app.state,
        "retrieval_store",
        RetrievalStore(embedding_function=TopicEmbeddingFunction()),
        raising=False,
    )

    missing_document = client.post(
        "/documents/search",
        json={
            "document_id": "5e919206-2b80-4dde-aead-a8e678d73628",
            "query": "notes",
        },
    )
    blank_query = client.post(
        "/documents/search",
        json={
            "document_id": "5e919206-2b80-4dde-aead-a8e678d73628",
            "query": "   ",
        },
    )

    assert missing_document.status_code == 404
    assert blank_query.status_code == 422


@pytest.fixture
def indexed_biology_document(monkeypatch: pytest.MonkeyPatch) -> str:
    store = RetrievalStore(embedding_function=TopicEmbeddingFunction())
    monkeypatch.setattr(app.state, "retrieval_store", store, raising=False)
    document = store.index_document(
        Document(
            filename="biology.pdf",
            pages=(
                DocumentPage(
                    page_number=1,
                    text="Photosynthesis converts light energy into chemical energy.",
                ),
                DocumentPage(page_number=2, text="Mitochondria produce energy."),
            ),
        )
    )
    return str(document.document_id)


def test_answer_uses_retrieved_passages_and_returns_cited_sources(
    monkeypatch: pytest.MonkeyPatch, indexed_biology_document: str
) -> None:
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")

    def fake_post(url: str, **kwargs: Any) -> httpx.Response:
        body = kwargs["json"]
        context = json.loads(body["messages"][1]["content"])
        assert context["question"] == "photosynthesis"
        assert context["passages"][0]["text"].startswith("Photosynthesis")
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={
                "choices": [{
                    "message": {
                        "content": json.dumps({
                            "answer": "Plants convert light into chemical energy [1].",
                            "insufficient_evidence": False,
                            "citation_ids": [1],
                        })
                    }
                }]
            },
        )

    monkeypatch.setattr("app.answering.httpx.post", fake_post)
    response = client.post(
        "/documents/answer",
        json={"document_id": indexed_biology_document, "query": "photosynthesis"},
    )

    assert response.status_code == 200
    assert response.json() == {
        "answer": "Plants convert light into chemical energy [1].",
        "insufficient_evidence": False,
        "sources": [{
            "source_number": 1,
            "filename": "biology.pdf",
            "page_number": 1,
            "text": "Photosynthesis converts light energy into chemical energy.",
        }],
    }


@pytest.mark.parametrize(
    ("model_result", "expected_status", "insufficient"),
    [
        (
            {"answer": "", "insufficient_evidence": True, "citation_ids": []},
            200,
            True,
        ),
        (
            {"answer": "Unsupported [3].", "insufficient_evidence": False, "citation_ids": [3]},
            503,
            False,
        ),
        (
            {"answer": "Wrong citation [2].", "insufficient_evidence": False, "citation_ids": [1]},
            503,
            False,
        ),
    ],
)
def test_answer_handles_insufficient_evidence_and_invalid_citations(
    monkeypatch: pytest.MonkeyPatch,
    indexed_biology_document: str,
    model_result: dict[str, Any],
    expected_status: int,
    insufficient: bool,
) -> None:
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")

    def fake_post(url: str, **kwargs: Any) -> httpx.Response:
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={"choices": [{"message": {"content": json.dumps(model_result)}}]},
        )

    monkeypatch.setattr("app.answering.httpx.post", fake_post)
    response = client.post(
        "/documents/answer",
        json={"document_id": indexed_biology_document, "query": "photosynthesis"},
    )

    assert response.status_code == expected_status
    if insufficient:
        assert response.json()["insufficient_evidence"] is True
        assert response.json()["sources"] == []


def test_answer_adds_citation_markers_from_valid_model_source_ids(
    monkeypatch: pytest.MonkeyPatch, indexed_biology_document: str
) -> None:
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")

    def fake_post(url: str, **kwargs: Any) -> httpx.Response:
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={
                "choices": [{
                    "message": {
                        "content": json.dumps({
                            "answer": "Plants use light.",
                            "insufficient_evidence": False,
                            "citation_ids": [1],
                        })
                    }
                }]
            },
        )

    monkeypatch.setattr("app.answering.httpx.post", fake_post)
    response = client.post(
        "/documents/answer",
        json={"document_id": indexed_biology_document, "query": "photosynthesis"},
    )

    assert response.status_code == 200
    assert response.json()["answer"] == "Plants use light. [1]"
    assert response.json()["sources"][0]["page_number"] == 1


def test_answer_reports_missing_configuration_and_unknown_document(
    monkeypatch: pytest.MonkeyPatch, indexed_biology_document: str
) -> None:
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    missing_key = client.post(
        "/documents/answer",
        json={"document_id": indexed_biology_document, "query": "photosynthesis"},
    )
    unknown_document = client.post(
        "/documents/answer",
        json={
            "document_id": "5e919206-2b80-4dde-aead-a8e678d73628",
            "query": "photosynthesis",
        },
    )

    assert missing_key.status_code == 503
    assert "OPENROUTER_API_KEY" in missing_key.json()["detail"]
    assert unknown_document.status_code == 404


@pytest.mark.parametrize("provider_status", [429, 500])
def test_answer_surfaces_provider_errors(
    monkeypatch: pytest.MonkeyPatch,
    indexed_biology_document: str,
    provider_status: int,
) -> None:
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")

    def fake_post(url: str, **kwargs: Any) -> httpx.Response:
        return httpx.Response(provider_status, request=httpx.Request("POST", url))

    monkeypatch.setattr("app.answering.httpx.post", fake_post)
    response = client.post(
        "/documents/answer",
        json={"document_id": indexed_biology_document, "query": "photosynthesis"},
    )

    assert response.status_code == 503
    assert "answer service" in response.json()["detail"]


def test_answer_without_retrieved_passages_does_not_call_provider(
    monkeypatch: pytest.MonkeyPatch, indexed_biology_document: str
) -> None:
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.setattr(app.state.retrieval_store, "search", lambda *args: [])

    response = client.post(
        "/documents/answer",
        json={"document_id": indexed_biology_document, "query": "photosynthesis"},
    )

    assert response.status_code == 200
    assert response.json()["insufficient_evidence"] is True
    assert response.json()["sources"] == []


def test_answer_rejects_malformed_provider_response(
    monkeypatch: pytest.MonkeyPatch, indexed_biology_document: str
) -> None:
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")

    def fake_post(url: str, **kwargs: Any) -> httpx.Response:
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={"choices": [{"message": {"content": "not valid JSON"}}]},
        )

    monkeypatch.setattr("app.answering.httpx.post", fake_post)
    response = client.post(
        "/documents/answer",
        json={"document_id": indexed_biology_document, "query": "photosynthesis"},
    )

    assert response.status_code == 503
    assert response.json()["detail"] == "The answer service returned an invalid response."
