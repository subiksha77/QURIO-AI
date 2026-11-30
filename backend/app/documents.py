import re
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
    content = await upload.read(config.MAX_UPLOAD_SIZE_MB * 1024 * 1024 + 1)
    if not content:
        raise HTTPException(status_code=422, detail="The uploaded file is empty.")
    if len(content) > config.MAX_UPLOAD_SIZE_MB * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"File size exceeds the {config.MAX_UPLOAD_SIZE_MB} MB limit.")

    try:
        if extension == "pdf":
            if not content.startswith(b"%PDF-"):
                raise ValueError("File signature does not match PDF.")
            with pymupdf.open(stream=content, filetype="pdf") as document:
                if document.is_encrypted:
                    raise ValueError("Encrypted PDFs are not supported.")
                text = "\n".join(page.get_text() for page in document)
        elif extension == "docx":
            with zipfile.ZipFile(BytesIO(content)) as archive:
                if "word/document.xml" not in archive.namelist():
                    raise ValueError("DOCX document body is missing.")
            word = WordDocument(BytesIO(content))
            text = "\n".join(paragraph.text for paragraph in word.paragraphs)
        else:
            text = content.decode("utf-8-sig")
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
