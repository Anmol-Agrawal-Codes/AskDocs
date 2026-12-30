const fileInput = document.querySelector("#file-input");
const dropzone = document.querySelector("#dropzone");
const feedback = document.querySelector("#upload-feedback");
const emptyState = document.querySelector("#empty-state");
const documentResult = document.querySelector("#document-result");
const pagesList = document.querySelector("#pages-list");
const resultsCount = document.querySelector("#results-count");
const noteCount = document.querySelector("#note-count");
const indexButton = document.querySelector("#index-button");
const searchPanel = document.querySelector("#search-panel");
const searchForm = document.querySelector("#search-form");
const queryInput = document.querySelector("#query-input");
const searchFeedback = document.querySelector("#search-feedback");
const searchResults = document.querySelector("#search-results");
const searchButton = searchForm.querySelector("button[type='submit']");
const answerButton = document.querySelector("#answer-button");
const answerResult = document.querySelector("#answer-result");
const answerText = document.querySelector("#answer-text");
const answerSources = document.querySelector("#answer-sources");

let selectedFile = null;
let indexedDocumentId = null;

function showFeedback(message, state = "error") {
  feedback.textContent = message;
  feedback.className = message ? `upload-feedback is-${state}` : "upload-feedback";
}

function formatBytes(bytes) {
  return bytes < 1024 * 1024
    ? `${Math.max(1, Math.round(bytes / 1024))} KB`
    : `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function renderDocument(result, file) {
  selectedFile = file;
  indexedDocumentId = null;
  document.querySelector("#document-name").textContent = result.filename;
  document.querySelector("#document-info").textContent =
    `${result.page_count} ${result.page_count === 1 ? "page" : "pages"} · extracted just now`;
  pagesList.replaceChildren();

  for (const page of result.pages) {
    const row = document.createElement("article");
    row.className = "page-row";
    const label = document.createElement("strong");
    label.className = "page-label";
    label.textContent = `PAGE ${page.page_number}`;
    const text = document.createElement("p");
    text.className = `page-text${page.text.trim() ? "" : " is-empty"}`;
    text.textContent = page.text.trim() || "No text on this page.";
    row.append(label, text);
    pagesList.append(row);
  }

  emptyState.hidden = true;
  documentResult.hidden = false;
  indexButton.hidden = false;
  searchPanel.hidden = true;
  searchResults.replaceChildren();
  answerResult.hidden = true;
  answerSources.replaceChildren();
  searchFeedback.textContent = "";
  resultsCount.textContent = `${result.page_count} ${result.page_count === 1 ? "PAGE" : "PAGES"} EXTRACTED`;
  noteCount.textContent = "1";
  documentResult.scrollIntoView({ behavior: "smooth", block: "nearest" });
}

async function uploadFile(file) {
  if (!file) return;
  if (!file.name.toLowerCase().endsWith(".pdf")) {
    showFeedback("Choose a PDF file to get started.");
    return;
  }
  if (file.size > 10 * 1024 * 1024) {
    showFeedback("This PDF is larger than 10 MB. Choose a smaller file.");
    return;
  }

  showFeedback(`Reading ${file.name}…`, "loading");
  dropzone.setAttribute("aria-busy", "true");
  const formData = new FormData();
  formData.append("file", file);

  try {
    const response = await fetch("/documents/extract", { method: "POST", body: formData });
    const result = await response.json();
    if (!response.ok) {
      showFeedback(result.detail || "We couldn't read this PDF. Try another file.");
      return;
    }

    renderDocument(result, file);
    showFeedback(`${result.filename} · ${formatBytes(file.size)} · ready to review`, "success");
  } catch {
    showFeedback("Couldn't reach the app. Check your connection and try again.");
  } finally {
    dropzone.removeAttribute("aria-busy");
    fileInput.value = "";
  }
}

async function indexDocument() {
  if (!selectedFile) return;

  indexButton.disabled = true;
  showFeedback("Creating a local search index. The first run may download the embedding model…", "loading");
  const formData = new FormData();
  formData.append("file", selectedFile);

  try {
    const response = await fetch("/documents/index", { method: "POST", body: formData });
    const result = await response.json();
    if (!response.ok) {
      showFeedback(result.detail || "We couldn't create a search index for this PDF.");
      return;
    }

    indexedDocumentId = result.document_id;
    indexButton.hidden = true;
    searchPanel.hidden = false;
    showFeedback(`${result.chunk_count} passages indexed for ${result.filename}.`, "success");
    queryInput.focus();
  } catch {
    showFeedback("Couldn't create the search index. Check the server and try again.");
  } finally {
    indexButton.disabled = false;
  }
}

function renderSearchResults(results) {
  searchResults.replaceChildren();
  if (!results.length) {
    const message = document.createElement("p");
    message.className = "no-search-results";
    message.textContent = "No matching passages were found.";
    searchResults.append(message);
    return;
  }

  results.forEach((result, index) => {
    const article = document.createElement("article");
    article.className = "search-result";
    const source = document.createElement("strong");
    source.className = "search-result-source";
    source.textContent = `MATCH ${index + 1} · ${result.filename} · PAGE ${result.page_number}`;
    const passage = document.createElement("p");
    passage.textContent = result.text;
    article.append(source, passage);
    searchResults.append(article);
  });
}

async function searchNotes(event) {
  event.preventDefault();
  if (!indexedDocumentId) return;

  const documentId = indexedDocumentId;
  searchFeedback.textContent = "Searching indexed passages…";
  answerResult.hidden = true;
  searchResults.replaceChildren();
  searchButton.disabled = true;
  answerButton.disabled = true;

  try {
    const response = await fetch("/documents/search", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        document_id: documentId,
        query: queryInput.value,
        top_k: 5,
      }),
    });
    const result = await response.json();
    if (documentId !== indexedDocumentId) return;
    if (!response.ok) {
      searchFeedback.textContent =
        typeof result.detail === "string" ? result.detail : "Enter a valid search question.";
      return;
    }

    searchFeedback.textContent = `${result.results.length} matching passages`;
    renderSearchResults(result.results);
  } catch {
    if (documentId === indexedDocumentId) {
      searchFeedback.textContent = "Couldn't reach the search service. Try again.";
    }
  } finally {
    searchButton.disabled = false;
    answerButton.disabled = false;
  }
}

async function askNotes() {
  if (!indexedDocumentId || !searchForm.reportValidity()) return;

  const documentId = indexedDocumentId;
  answerButton.disabled = true;
  searchButton.disabled = true;
  answerResult.hidden = true;
  searchResults.replaceChildren();
  searchFeedback.textContent = "Finding passages and generating an answer…";

  try {
    const response = await fetch("/documents/answer", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        document_id: documentId,
        query: queryInput.value,
        top_k: 5,
      }),
    });
    const result = await response.json();
    if (documentId !== indexedDocumentId) return;
    if (!response.ok) {
      searchFeedback.textContent =
        typeof result.detail === "string" ? result.detail : "We couldn't generate an answer.";
      return;
    }

    answerText.textContent = result.answer;
    answerSources.replaceChildren();
    for (const source of result.sources) {
      const article = document.createElement("article");
      article.className = "search-result";
      const label = document.createElement("strong");
      label.className = "search-result-source";
      label.textContent = `[${source.source_number}] ${source.filename} · PAGE ${source.page_number}`;
      const passage = document.createElement("p");
      passage.textContent = source.text;
      article.append(label, passage);
      answerSources.append(article);
    }
    searchFeedback.textContent = result.insufficient_evidence ? "Not enough evidence." : "Answer ready.";
    answerResult.hidden = false;
  } catch {
    if (documentId === indexedDocumentId) {
      searchFeedback.textContent = "Couldn't reach the app. Check your connection and try again.";
    }
  } finally {
    answerButton.disabled = false;
    searchButton.disabled = false;
  }
}

indexButton.addEventListener("click", indexDocument);
searchForm.addEventListener("submit", searchNotes);
answerButton.addEventListener("click", askNotes);
dropzone.addEventListener("click", () => fileInput.click());
dropzone.addEventListener("keydown", (event) => {
  if (event.key === "Enter" || event.key === " ") {
    event.preventDefault();
    fileInput.click();
  }
});
fileInput.addEventListener("change", () => uploadFile(fileInput.files[0]));

for (const eventName of ["dragenter", "dragover"]) {
  dropzone.addEventListener(eventName, (event) => {
    event.preventDefault();
    dropzone.classList.add("is-dragging");
  });
}
for (const eventName of ["dragleave", "drop"]) {
  dropzone.addEventListener(eventName, (event) => {
    event.preventDefault();
    dropzone.classList.remove("is-dragging");
  });
}
dropzone.addEventListener("drop", (event) => uploadFile(event.dataTransfer.files[0]));
