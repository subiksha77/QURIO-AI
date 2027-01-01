"""
Document upload ingestion pipeline.

Responsibilities:
- Validate file type and size.
- Extract text from PDF (with optional OCR for scanned pages), DOCX, and TXT.
- Preserve page-number metadata for every extracted chunk.
- Split extracted text into overlapping chunks and return chunk metadata.
- Save a local copy of the raw upload for later download.

External dependencies:
- PyMuPDF (pymupdf)  — always required for PDF.
- Tesseract OCR      — optional; needed only when a PDF page contains no digital text.
                       Install via: https://github.com/tesseract-ocr/tesseract
- Language packs     — required by Tesseract for Tamil (tam) and Hindi (hin).
                       Install via: sudo apt install tesseract-ocr-tam tesseract-ocr-hin
                       or the equivalent for your OS.
"""

import re
import shutil
import uuid
import zipfile
from io import BytesIO
from pathlib import Path

import pymupdf
from docx import Document as WordDocument
from fastapi import HTTPException, UploadFile

from . import config
from .services import chunk_text

ALLOWED_EXTENSIONS = {"pdf", "docx", "txt"}

# ---------------------------------------------------------------------------
# Filename sanitisation
# ---------------------------------------------------------------------------

def safe_filename(value: str) -> str:
    """Strip path components and dangerous characters from an upload filename."""
    name = value.replace("\\", "/").rsplit("/", 1)[-1]
    name = re.sub(r"[^A-Za-z0-9._ -]", "_", name).strip(" .")
    return (name[:255] or "document")


# ---------------------------------------------------------------------------
# Main extraction entry point
# ---------------------------------------------------------------------------

async def extract_uploaded_file(
    upload: UploadFile,
) -> tuple[str, str, str, list[dict], Path]:
    """
    Validate, read, extract, and chunk an uploaded document.

    Returns
    -------
    (filename, extension, full_text, chunks, local_temp_path)

    ``chunks`` is a list of dicts with keys:
        content     : str   — chunk text
        page_number : int | None
        section     : str | None
    """
    filename = safe_filename(upload.filename or "document")
    extension = Path(filename).suffix.lower().lstrip(".")
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=415,
            detail="Only PDF, DOCX, and TXT files are supported.",
        )

    max_upload_bytes = config.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    content = await upload.read(max_upload_bytes + 1)
    if not content:
        raise HTTPException(status_code=422, detail="The uploaded file is empty.")
    if len(content) > max_upload_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"Files must be {config.MAX_UPLOAD_SIZE_MB} MB or smaller.",
        )

    try:
        if extension == "pdf":
            page_texts = _extract_pdf(content)
            # Join all pages for the full-text field, using a form-feed separator
            full_text = "\n".join(page_text for _, page_text in page_texts)
            chunks = _chunk_pages(page_texts)
        elif extension == "docx":
            full_text = _extract_docx(content)
            chunks = [{"content": c, "page_number": None, "section": None}
                      for c in chunk_text(full_text)]
        else:
            full_text = content.decode("utf-8-sig")
            chunks = [{"content": c, "page_number": None, "section": None}
                      for c in chunk_text(full_text)]
    except HTTPException:
        raise
    except Exception as error:
        raise HTTPException(
            status_code=422,
            detail="The file is corrupt, encrypted, or could not be processed.",
        ) from error

    full_text = re.sub(r"\x00", "", full_text).strip()
    if not full_text:
        raise HTTPException(
            status_code=422,
            detail="No readable text was found in the document.",
        )

    # Save the raw bytes for later download
    config.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    destination = config.UPLOAD_DIR / f"{uuid.uuid4().hex}.{extension}"
    destination.write_bytes(content)
    return filename, extension, full_text, chunks, destination


# ---------------------------------------------------------------------------
# PDF extraction (with optional per-page OCR fallback)
# ---------------------------------------------------------------------------

def _extract_pdf(content: bytes) -> list[tuple[int, str]]:
    """
    Extract text from every PDF page, returning (1-based page number, text) pairs.

    For pages with no digital text (scanned), falls back to Tesseract OCR if
    available.  Returns a 503 HTTPException with a clear installation note when
    Tesseract or the required language data is missing.
    """
    if not content.startswith(b"%PDF-"):
        raise ValueError("File signature does not match PDF.")

    page_texts: list[tuple[int, str]] = []

    with pymupdf.open(stream=content, filetype="pdf") as document:
        if document.is_encrypted:
            raise ValueError("Encrypted PDFs are not supported.")

        for page_index, page in enumerate(document):
            page_number = page_index + 1  # 1-based
            page_text = page.get_text()

            if not page_text.strip():
                # Try OCR for this page
                tesseract_path = shutil.which("tesseract")
                if not tesseract_path:
                    raise HTTPException(
                        status_code=503,
                        detail=(
                            "Scanned PDF OCR is unavailable because Tesseract OCR is not installed. "
                            "Install Tesseract OCR from https://github.com/tesseract-ocr/tesseract and "
                            f"the language data for OCR_LANGUAGES={config.OCR_LANGUAGES!r}."
                        ),
                    )
                try:
                    text_page = page.get_textpage_ocr(
                        language=config.OCR_LANGUAGES,
                        dpi=300,
                        full=True,
                    )
                    page_text = page.get_text("text", textpage=text_page)
                except HTTPException:
                    raise
                except Exception as error:
                    raise HTTPException(
                        status_code=503,
                        detail=(
                            "This scanned PDF requires Tesseract OCR and the configured language data. "
                            f"Configured OCR_LANGUAGES={config.OCR_LANGUAGES!r}. "
                            "Install the required Tesseract OCR language packs and retry."
                        ),
                    ) from error

            page_texts.append((page_number, page_text))

    return page_texts


# ---------------------------------------------------------------------------
# DOCX extraction
# ---------------------------------------------------------------------------

def _extract_docx(content: bytes) -> str:
    """Extract paragraph text from a DOCX file, validating it is a valid archive."""
    with zipfile.ZipFile(BytesIO(content)) as archive:
        if "word/document.xml" not in archive.namelist():
            raise ValueError("DOCX document body is missing.")
    word = WordDocument(BytesIO(content))
    return "\n".join(paragraph.text for paragraph in word.paragraphs)


# ---------------------------------------------------------------------------
# Page-aware chunking
# ---------------------------------------------------------------------------

def _chunk_pages(page_texts: list[tuple[int, str]]) -> list[dict]:
    """
    Chunk each page's text independently so every chunk carries the correct
    page_number.  Uses the same overlap-based splitting as chunk_text() but
    preserves page boundaries: a chunk never spans two pages.
    """
    result: list[dict] = []
    for page_number, text in page_texts:
        page_text = re.sub(r"\x00", "", text).strip()
        if not page_text:
            continue
        for chunk_content in chunk_text(page_text):
            result.append({
                "content": chunk_content,
                "page_number": page_number,
                "section": None,
            })
    return result
