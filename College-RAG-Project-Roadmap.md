# College Notes RAG Application: Project Roadmap

## Current project status

The project has completed **Phase 3: Build and inspect retrieval**. Phase 4
answer generation is implemented and has passed a small live smoke test, but
still needs evaluation with representative questions. The frontend and backend
live in separate `frontend/` and `backend/` folders.

Completed:

- FastAPI health-check and PDF text-extraction endpoints.
- Text-based PDF upload and page-by-page extraction with page numbers.
- A browser interface to upload a PDF and inspect its extracted pages.
- Validation for empty, unreadable, encrypted, textless, and oversized PDFs.
- Automated tests for the API and key upload error cases.
- Page-aware overlapping chunks, local embeddings, and an in-memory Chroma index.
- Search results that display the retrieved passage with its document and page.
- An answer endpoint and interface that show cited passages or report
  insufficient evidence. Source IDs are checked against retrieved passages.
- A live test of one supported and one unsupported question using a sample PDF.

Not yet evaluated: answer grounding and citation support on representative
questions. A retrieval and answer-quality evaluation set remains future work.

### Issue to revisit: duplicate PDF upload and extraction

The interface sends the same PDF twice: once to display extracted pages, and
again when creating the search index. The backend also extracts the text twice.
Consider a single-upload flow that returns the extracted pages and indexes them,
while accounting for indexing time, errors, and the current option to review
the text before indexing.

### Future hosting

[Render's free web service](https://render.com/docs/free) is a possible demo
host, but this application has not been tested within its 512 MB memory limit.
Before sharing it publicly, verify the resource limits and add suitable access,
usage, and document-isolation controls. Indexes are in memory and disappear on
restart or idle shutdown. Keep the OpenRouter key in hosting secrets. Add the
actual demo URL to the resume only after the app is deployed and verified.

## 1. Project goal

Build an application where students upload their study notes, ask questions, and receive answers grounded in those notes, with citations to the source document and page.

The goal is to make answers as reliable as practical through testing and iteration. Do not promise perfect accuracy: the application should acknowledge when the uploaded material does not contain enough evidence.

## 2. Why this is a strong resume project

This project can demonstrate applied AI, search, full-stack development, testing, and product thinking. It becomes more compelling when you can explain your technical choices and show measured results rather than simply saying that you built a chatbot.

Features that can help it stand out:

- Answers with document and page citations.
- A documented evaluation set based on real study questions.
- Measured improvements to retrieval or answer quality.
- Clear handling of missing information and unsupported documents.
- A usable interface and a deployed or reproducible demo.

## 3. Understand the basic RAG pipeline

Retrieval-augmented generation (RAG) combines search with a language model:

1. **Upload:** A student uploads notes.
2. **Extract:** The application extracts text, preserving document and page metadata.
3. **Chunk:** It splits text into smaller, useful passages.
4. **Embed:** An embedding model converts passages into numerical vectors.
5. **Store:** A vector store indexes the vectors and associated text and metadata.
6. **Retrieve:** A question is used to find relevant passages.
7. **Generate:** A language model answers using the retrieved passages.
8. **Cite:** The application displays the sources used to support the answer.

## 4. Start with a minimum viable product

The first version should:

- Accept a text-based PDF.
- Extract its text and page numbers through a FastAPI endpoint.
- Answer a question using the uploaded material.
- Display source document names and page numbers.
- Say when there is insufficient evidence in the retrieved notes.
- Show clear errors for invalid or unreadable files.

Leave handwritten notes, multiple users, quizzes, advanced search, and other features until the basic flow works and has been evaluated.

### Suggested beginner-friendly stack

| Component | Starting option | Purpose |
| --- | --- | --- |
| Language | Python | Document processing and application logic |
| Backend | FastAPI | File upload and question-answering endpoints |
| Interface | Streamlit | A simple upload and question interface |
| Vector store | Chroma | Store and retrieve document embeddings |
| Models | LLM and embedding APIs, or suitable local models | Create embeddings and generate answers |

FastAPI is the selected backend for this project. The other stack components remain suggestions; compare ease of setup, privacy, cost, and model quality before choosing them. A simple first version can combine components rather than introducing unnecessary services.

**Current Phase 3 choices:** Chroma with its default local `all-MiniLM-L6-v2`
embedding function, an in-memory index, and 180-word chunks with 40-word
overlap. The embedding model is downloaded when first used; document text and
vectors are not persisted to disk.

## 5. Work with a coding agent effectively

Use the agent as a mentor and pair programmer, not as a replacement for understanding the code.

### Suggested working loop

1. Ask for the concept and a small implementation plan.
2. Try implementing a manageable part yourself.
3. Ask the agent to review your code and explain its feedback.
4. Run the application and inspect the results yourself.
5. When something fails, investigate the error with the agent before accepting a fix.
6. Add focused tests and record what you learned.
7. Move on only when you can explain the current stage.

### Initial agent prompt

> Act as my programming mentor. Help me build a college-notes RAG application one milestone at a time. Explain important concepts and trade-offs, ask me to implement small pieces when appropriate, review my work, and help me test it. Do not build the entire application at once.

Useful follow-up prompts:

- "Explain this code line by line and tell me why each component is needed."
- "Give me a hint rather than the complete solution."
- "Review my implementation for bugs and explain how to fix them."
- "What test cases am I missing?"
- "Help me understand this error before changing the code."

## 6. Implementation phases

### Phase 1: Learn RAG and plan the application

**Build or investigate:**

- Understand embeddings, vector search, chunking, and answer generation.
- Draw the data flow from uploaded PDF to cited answer.
- Choose initial components and document their trade-offs.
- Identify privacy and API cost considerations.

**Done when:** You can explain the pipeline in your own words and have a small, achievable first-version scope.

**Agent prompt:**

> Explain this RAG pipeline using a small example from college notes. Help me choose a beginner-friendly stack, identify its trade-offs, and propose milestones. Do not write code yet.

**Learnings:** RAG fundamentals, system architecture, embeddings, vector search, technical decision-making.

### Phase 2: Upload and process documents

**Status: Complete**

**Build:**

- Upload a text-based PDF.
- Extract its text and retain the page number and document name.
- Display or inspect extracted text before adding retrieval.
- Report invalid, empty, or unreadable files clearly.

**Done when:** You can upload a sample PDF and verify that extracted passages match their source pages.

**Agent prompt:**

> Help me implement PDF upload and text extraction with page numbers. Explain the code before we move on, and add tests for empty and invalid PDFs.

**Learnings:** File handling, PDF parsing, metadata, input validation, testing, debugging.

### Phase 3: Build and inspect retrieval

**Status: Complete**

**Build:**

- Split extracted text into chunks while preserving source metadata.
- Create embeddings and store them with the chunks.
- Search using a student's question.
- Display retrieved passages and page metadata before adding answer generation.

**Done when:** You can inspect results for several questions and identify whether the relevant passage was retrieved.

**Agent prompt:**

> Help me implement chunking, embeddings, and retrieval. Show the retrieved chunks and their page metadata for each question. Explain how chunk size and overlap affect results.

**Learnings:** Chunking, embeddings, similarity search, vector stores, metadata, retrieval debugging.

### Phase 4: Generate grounded answers

**Status: Implemented and smoke-tested; representative evaluation pending.** Answer generation
uses OpenRouter's `liquid/lfm-3-1.7b:free`. Questions and retrieved passages are sent
to the hosted service; check its terms before using private notes. Reference
validation checks source IDs, not whether a passage supports a claim.

**Build:**

- Provide the question and retrieved passages to a language model.
- Generate an answer grounded in the supplied passages.
- Display document and page citations.
- Handle insufficient evidence.
- Check that displayed citations correspond to retrieved source material.

Prompting alone does not guarantee that an answer is correct or that a citation supports a claim; inspect and evaluate both.

**Done when:** The application answers representative questions, provides traceable citations, and handles questions that the notes cannot answer.

**Agent prompt:**

> Add answer generation using only retrieved chunks. Include document and page citations, handle insufficient evidence, and write focused tests for the response format and missing evidence.

**Learnings:** LLM APIs, prompt design, grounding, citations, structured responses, hallucination limitations.

### Phase 5: Evaluate accuracy

**Build an evaluation set:**

- Start with roughly 30-50 questions based on real notes.
- Include direct factual questions, questions requiring information from multiple passages, and questions not answered by the notes.
- Record expected answers or supporting passages and pages.

**Evaluate separately:**

1. **Retrieval:** Is a relevant passage among the retrieved results?
2. **Answer quality:** Is the answer correct and supported by the cited passage?
3. **Insufficient evidence:** Does the application avoid inventing an answer when the notes do not support one?

Record a baseline, review failure cases, make one meaningful change, and rerun the same evaluation. Describe the dataset and measurement method when reporting results; a small test set is useful but does not establish universal accuracy.

**Done when:** You have documented a baseline, investigated failures, and compared at least one improvement using the same questions.

**Agent prompt:**

> Help me create an evaluation workflow for retrieval and answer quality. Explain the metrics, identify failure cases, and compare results before and after a retrieval change.

**Learnings:** Evaluation datasets, retrieval metrics, error analysis, experiments, evidence-based iteration.

### Phase 6: Improve the application

Choose improvements based on observed failures rather than adding complexity for its own sake. Options include:

- Adjusting chunk size and overlap.
- Combining keyword and vector search.
- Reranking retrieved passages.
- Improving PDF extraction or source display.
- Reducing response latency or API costs.

Measure each meaningful change against your baseline.

**Done when:** You can explain what problem an improvement addressed and whether the evaluation showed a benefit.

**Agent prompt:**

> Review these evaluation failures with me. Suggest the simplest improvement worth testing, explain its trade-offs, and help me compare it against the baseline.

**Learnings:** Search trade-offs, experiment design, performance, cost management.

### Phase 7: Polish and deploy

**Build:**

- A clear upload and question interface with loading and error states.
- Appropriate upload limits and supported-file guidance.
- Setup, usage, limitations, and evaluation documentation.
- A reproducible local demo or deployment.
- Access controls and document isolation if supporting multiple users.

**Done when:** Another person can follow your instructions, upload supported notes, ask questions, and understand the sources and limitations.

**Agent prompt:**

> Help me prepare this application for a demo. Review usability, error handling, privacy, setup documentation, and deployment. Keep changes focused on the existing scope.

**Learnings:** Frontend/backend integration, deployment, documentation, privacy, access control, product design.

### Optional extensions

Add these only after the core experience works and is evaluated:

- OCR for scanned PDFs, with clear accuracy limitations.
- Handwritten-note support, if suitable OCR is available.
- Accounts and separate document collections for each student.
- Course-wise organization and search.
- Quiz or flashcard generation grounded in uploaded notes.
- Identification of topics that the notes do not cover.

## 7. Learning checklist

| Area | Skills and concepts |
| --- | --- |
| AI and RAG | Embeddings, semantic search, chunking, retrieval, grounding, citations, hallucinations |
| Search quality | Keyword search, vector search, hybrid search, reranking, retrieval evaluation |
| Python and backend | APIs, file uploads, validation, error handling, background jobs when needed |
| Document processing | PDF extraction, metadata, OCR limitations, handling messy documents |
| Frontend | Upload and chat interfaces, loading states, sources, error messages |
| Testing | Unit and integration tests, evaluation sets, regression testing, failure analysis |
| Engineering | Architecture, Git, code review, debugging, documentation, deployment |
| Production concerns | Privacy, access control, API costs, latency, logging, model limitations |
| Product thinking | Defining an MVP, understanding student needs, prioritizing improvements |

## 8. Privacy and responsible use

- Upload only notes you are allowed to use.
- Check an external model or embedding provider's data-handling terms before sending documents to it.
- Do not commit API keys, credentials, or private notes to a public repository.
- If adding multiple users, ensure one user's documents are not accessible to another without authorization.
- Explain the application's limitations: citations and model-generated answers still require verification.

## 9. Presenting the project on a resume

Describe what you built, a relevant technical decision, and a result you actually measured. Do not invent metrics.

**Template:**

> Built a college-notes question-answering application using [your technologies], with document-level and page-level citations. Evaluated it on [describe your question set] and improved [measured metric] from [baseline] to [result] by [change].

If you do not yet have reliable metrics, describe the functionality and evaluation work without claiming a numerical improvement.

Be prepared to explain:

- Why you chose your stack and retrieval approach.
- How document and page citations are preserved.
- How you measured retrieval and answer quality.
- A real failure case and what you changed in response.
- Privacy, cost, and accuracy limitations.
