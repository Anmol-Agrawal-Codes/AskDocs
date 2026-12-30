from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pypdf.errors import FileNotDecryptedError, PdfReadError
from starlette.concurrency import run_in_threadpool

from app.answering import AnswerGenerationError, generate_answer
from app.models import Document
from app.pdf_extractor import (
    EncryptedPDFError,
    NoExtractableTextError,
    extract_pdf_pages,
)
from app.retrieval import RetrievalStore, UnknownDocumentError
from app.schemas import (
    AnswerResponse,
    AnswerSource,
    DocumentExtractionResponse,
    DocumentIndexResponse,
    PageTextResponse,
    SearchMatchResponse,
    SearchRequest,
    SearchResponse,
)

MAX_PDF_SIZE_BYTES = 10 * 1024 * 1024
FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"

app = FastAPI(title="College Notes RAG API")
app.mount("/static", StaticFiles(directory=FRONTEND_DIR / "static"), name="static")
app.state.retrieval_store = RetrievalStore()


async def extract_uploaded_pdf(file: UploadFile) -> Document:
    if not file.filename:
        await file.close()
        raise HTTPException(status_code=422, detail="A filename is required.")

    filename = file.filename
    try:
        content = await file.read(MAX_PDF_SIZE_BYTES + 1)
    finally:
        await file.close()

    if len(content) > MAX_PDF_SIZE_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"PDFs must be no larger than {MAX_PDF_SIZE_BYTES // (1024 * 1024)} MB.",
        )
    if not content:
        raise HTTPException(status_code=422, detail="The uploaded file is empty.")

    try:
        pages = extract_pdf_pages(content)
    except EncryptedPDFError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except NoExtractableTextError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except (FileNotDecryptedError, PdfReadError) as error:
        raise HTTPException(
            status_code=422,
            detail="The uploaded file is not a readable PDF.",
        ) from error

    return Document(filename=filename, pages=pages)


@app.get("/", include_in_schema=False)
def home() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/documents/extract", response_model=DocumentExtractionResponse)
async def extract_document(file: UploadFile = File(...)) -> DocumentExtractionResponse:
    document = await extract_uploaded_pdf(file)
    return DocumentExtractionResponse(
        filename=document.filename,
        page_count=document.page_count,
        pages=[
            PageTextResponse(page_number=page.page_number, text=page.text)
            for page in document.pages
        ],
    )


@app.post("/documents/index", response_model=DocumentIndexResponse)
async def index_document(file: UploadFile = File(...)) -> DocumentIndexResponse:
    document = await extract_uploaded_pdf(file)
    indexed_document = await run_in_threadpool(
        app.state.retrieval_store.index_document,
        document,
    )
    return DocumentIndexResponse(
        document_id=indexed_document.document_id,
        filename=indexed_document.filename,
        page_count=indexed_document.page_count,
        chunk_count=indexed_document.chunk_count,
    )


@app.post("/documents/search", response_model=SearchResponse)
async def search_document(request: SearchRequest) -> SearchResponse:
    try:
        results = await run_in_threadpool(
            app.state.retrieval_store.search,
            request.document_id,
            request.query,
            request.top_k,
        )
    except UnknownDocumentError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    return SearchResponse(
        results=[
            SearchMatchResponse(
                filename=result.filename,
                page_number=result.page_number,
                text=result.text,
            )
            for result in results
        ]
    )


@app.post("/documents/answer", response_model=AnswerResponse)
async def answer_document(request: SearchRequest) -> AnswerResponse:
    try:
        passages = await run_in_threadpool(
            app.state.retrieval_store.search,
            request.document_id,
            request.query,
            request.top_k,
        )
    except UnknownDocumentError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error

    try:
        answer, insufficient_evidence, sources = await run_in_threadpool(
            generate_answer,
            request.query,
            passages,
        )
    except AnswerGenerationError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error

    return AnswerResponse(
        answer=answer,
        insufficient_evidence=insufficient_evidence,
        sources=[
            AnswerSource(
                source_number=number,
                filename=source.filename,
                page_number=source.page_number,
                text=source.text,
            )
            for number, source in sources
        ],
    )
