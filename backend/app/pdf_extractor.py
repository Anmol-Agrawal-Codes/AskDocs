from io import BytesIO

from pypdf import PdfReader
from pypdf.errors import FileNotDecryptedError, PdfReadError

from app.models import DocumentPage


class EncryptedPDFError(ValueError):
    pass


class NoExtractableTextError(ValueError):
    pass


def extract_pdf_pages(content: bytes) -> tuple[DocumentPage, ...]:
    reader = PdfReader(BytesIO(content), strict=False)
    if reader.is_encrypted and not reader.decrypt(""):
        raise EncryptedPDFError("Password-protected PDFs are not supported.")

    pages = tuple(
        DocumentPage(page_number=page_number, text=page.extract_text() or "")
        for page_number, page in enumerate(reader.pages, start=1)
    )
    if not any(page.text.strip() for page in pages):
        raise NoExtractableTextError("No extractable text was found in the PDF.")
    return pages
