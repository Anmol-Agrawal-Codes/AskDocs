# College Notes RAG API

The app accepts a text-based PDF, extracts its pages, and lets you search
passages or ask a question with source references. Its source is separated into
`backend/` and `frontend/`.

## Requirements

- Python 3.10 or newer
- An OpenRouter account and API key for answer generation. Local extraction
  and passage search work without one.

## Project layout

- `backend/app/models.py` defines shared domain types: `Document`,
  `DocumentPage`, `TextChunk`, `IndexedDocument`, and `RetrievedChunk`.
- `backend/app/schemas.py` defines Pydantic request and response types for the API.
- `backend/app/` also contains the FastAPI routes, PDF extraction, and retrieval logic.
- `backend/tests/` contains the backend tests.
- `backend/requirements.txt` and `backend/requirements-dev.txt` contain Python dependencies.
- `frontend/` contains the standalone HTML, CSS, and JavaScript interface.
- `College-RAG-Project-Roadmap.md` tracks the implementation milestones and current progress.

## Run locally

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
$env:OPENROUTER_API_KEY = "your-key"
Set-Location backend
python -m uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000/docs` for the interactive API documentation.
Open `http://127.0.0.1:8000/` for the Studyspace PDF upload and extraction interface.
The first time you create a search index, Chroma downloads its default local
embedding model. Documents and embeddings are held in server memory only and
are lost when the server stops.

After indexing a PDF, use **Search** to inspect passages locally, or **Ask for
an answer** to send the question and retrieved passages to OpenRouter. The
backend uses `liquid/lfm-3-1.7b:free`; availability and rate limits may change.
Set the API key as an environment variable, not in source control. Restart the
server after changing it.

## GitHub Pages frontend

The Pages workflow publishes only the `frontend/` folder. In the GitHub
repository, select **Settings > Pages > Build and deployment > GitHub Actions**,
then run the workflow or push frontend changes to `main`. For the AskDocs
repository the expected site is `https://anmol-agrawal-codes.github.io/AskDocs/`;
confirm the URL in GitHub after deployment.

GitHub Pages does not run the Python backend, so PDF uploads, search, and
answers will not work there yet. Once the OCI backend is ready, configure the
frontend to use its HTTPS address and allow the GitHub Pages origin in the
backend's CORS settings. Do not put the OpenRouter API key in frontend files.

## API

- `GET /health` returns `{"status": "ok"}`.
- `POST /documents/extract` accepts a multipart file field named `file`.
  It returns the filename, page count, and extracted text for each page.
- `POST /documents/index` accepts a multipart PDF and returns a temporary
  document ID and the number of indexed passages.
- `POST /documents/search` accepts a document ID, query, and optional `top_k`
  (1-10), returning matching passages with document and page metadata.
- `POST /documents/answer` accepts the same fields and returns an answer,
  an insufficient-evidence flag, and cited source passages.
  PDFs larger than 10 MB, invalid or encrypted PDFs, and PDFs without
  extractable text receive a clear error response from upload endpoints.

The embedding model runs locally. Answer generation sends the question and
retrieved passages to OpenRouter and its inference provider; check their data
handling terms before using private notes. The in-memory index is intended for
a local, single-process demo, not a multi-user deployment.

## How retrieval works

The app splits each PDF page into overlapping passages, creates local embeddings
for those passages, and searches them against your query. Answer generation
sends the retrieved passages to the model and checks that its source numbers
refer to supplied passages. When the model supplies source IDs without inline
markers, the app adds those markers at the end of the answer. A valid reference
does not prove that the passage supports every claim, so check the answer
against the displayed sources.

## Run tests

```powershell
Set-Location backend
python -m pip install -r requirements-dev.txt
python -m pytest
```
# AskDocs
