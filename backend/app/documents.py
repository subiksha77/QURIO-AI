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


def safe_filename(value: str) -> str:
    name = value.replace("\\", "/").rsplit("/", 1)[-1]
    name = re.sub(r"[^A-Za-z0-9._ -]", "_", name).strip(" .")
    return (name[:255] or "document")


async def extract_uploaded_file(upload: UploadFile) -> tuple[str, str, str, list[str], Path]:
    filename = safe_filename(upload.filename or "document")
    extension = Path(filename).suffix.lower().lstrip(".")
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=415, detail="Only PDF, DOCX, and TXT files are supported.")
    max_upload_bytes = config.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    content = await upload.read(max_upload_bytes + 1)
    if not content:
        raise HTTPException(status_code=422, detail="The uploaded file is empty.")
    if len(content) > max_upload_bytes:
        raise HTTPException(status_code=413, detail=f"Files must be {config.MAX_UPLOAD_SIZE_MB} MB or smaller.")

    try:
        if extension == "pdf":
            if not content.startswith(b"%PDF-"):
                raise ValueError("File signature does not match PDF.")
            with pymupdf.open(stream=content, filetype="pdf") as document:
                if document.is_encrypted:
                    raise ValueError("Encrypted PDFs are not supported.")
                page_texts = []
                for page in document:
                    page_text = page.get_text()
                    if not page_text.strip():
                        try:
                            if not shutil.which("tesseract"):
                                raise HTTPException(
                                    status_code=503,
                                    detail="Scanned PDF OCR is unavailable because Tesseract is not installed.",
                                )
                            text_page = page.get_textpage_ocr(
                                language=config.OCR_LANGUAGES,
                                dpi=300,
                                full=True,
                            )
                            page_text = page.get_text("text", textpage=text_page)
                        except Exception as error:
                            raise HTTPException(
                                status_code=503,
                                detail="This scanned PDF needs Tesseract OCR and the configured language data.",
                            ) from error
                    page_texts.append(page_text)
                text = "\n".join(page_texts)
        elif extension == "docx":
            with zipfile.ZipFile(BytesIO(content)) as archive:
                if "word/document.xml" not in archive.namelist():
                    raise ValueError("DOCX document body is missing.")
            word = WordDocument(BytesIO(content))
            text = "\n".join(paragraph.text for paragraph in word.paragraphs)
        else:
            text = content.decode("utf-8-sig")
    except HTTPException:
        raise
    except Exception as error:
        raise HTTPException(status_code=422, detail="The file is corrupt, encrypted, or could not be processed.") from error

    text = re.sub(r"\x00", "", text).strip()
    if not text:
        raise HTTPException(status_code=422, detail="No readable text was found in the document.")
    chunks = chunk_text(text)

    config.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    destination = config.UPLOAD_DIR / f"{uuid.uuid4().hex}.{extension}"
    destination.write_bytes(content)
    return filename, extension, text, chunks, destination
