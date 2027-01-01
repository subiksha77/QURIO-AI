import logging
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models
from ..database import get_db
from ..dependencies import current_user
from ..documents import extract_uploaded_file
from ..services import detect_suspicious_instructions, touch_activity
from ..security import record_security_event
from ..storage import StorageUnavailable, delete_document as delete_stored_document
from ..storage import local_document_path
from ..storage import read_document as read_stored_document
from ..storage import store_document

router = APIRouter(prefix="/api/documents", tags=["documents"])
logger = logging.getLogger(__name__)


def public_document(document: models.Document) -> dict:
    return {
        "id": document.id,
        "filename": document.filename,
        "file_type": document.file_type,
        "created_at": document.created_at.isoformat(),
        "status": document.status,
    }


@router.get("")
def list_documents(user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    documents = db.scalars(select(models.Document).where(
        models.Document.user_id == user.id
    ).order_by(models.Document.created_at.desc())).all()
    return {"documents": [public_document(document) for document in documents]}


@router.post("/upload", status_code=201)
async def upload_document(
    file: UploadFile = File(...),
    user: models.User = Depends(current_user),
    db: Session = Depends(get_db),
):
    filename, extension, text, chunks, storage_path = await extract_uploaded_file(file)
    document = models.Document(
        user_id=user.id,
        filename=filename,
        file_type=extension,
        storage_path=str(storage_path),
        status="completed",
        extracted_text=text,
    )
    try:
        db.add(document)
        db.flush()
        document.storage_path = store_document(storage_path, user.id, document.id)
        if document.storage_path.startswith("s3://"):
            storage_path.unlink(missing_ok=True)
        for ordinal, chunk_meta in enumerate(chunks):
            if isinstance(chunk_meta, dict):
                db.add(models.DocumentChunk(
                    document_id=document.id,
                    ordinal=ordinal,
                    content=chunk_meta["content"],
                    page_number=chunk_meta.get("page_number"),
                    section=chunk_meta.get("section"),
                ))
            else:
                # Backward-compatible plain string chunks
                db.add(models.DocumentChunk(document_id=document.id, ordinal=ordinal, content=chunk_meta))
        touch_activity(db, user.id, documents_processed=1)
        if detect_suspicious_instructions(text):
            record_security_event(
                db, user.id, "Suspicious document instructions",
                "Uploaded document contains text resembling instruction override attempts. Content remains untrusted.",
                "warning", "document_prompt_injection",
            )
        db.commit()
    except StorageUnavailable as error:
        db.rollback()
        storage_path.unlink(missing_ok=True)
        raise HTTPException(status_code=503, detail=str(error)) from error
    except Exception:
        db.rollback()
        if document.storage_path != str(storage_path):
            try:
                delete_stored_document(document.storage_path, user.id)
            except StorageUnavailable:
                logger.exception("Failed to clean up uploaded document after database failure.")
        try:
            storage_path.unlink(missing_ok=True)
        except OSError:
            logger.exception("Failed to clean up the temporary uploaded document.")
        raise
    db.refresh(document)
    return {"document": public_document(document)}


@router.get("/{document_id}/download")
def download_document(
    document_id: str,
    user: models.User = Depends(current_user),
    db: Session = Depends(get_db),
):
    document = db.scalar(select(models.Document).where(
        models.Document.id == document_id,
        models.Document.user_id == user.id,
    ))
    if not document:
        raise HTTPException(status_code=404, detail="Document not found.")
    media_types = {
        "pdf": "application/pdf",
        "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "txt": "text/plain; charset=utf-8",
    }
    media_type = media_types.get(document.file_type, "application/octet-stream")
    if document.storage_path.startswith("s3://"):
        return Response(
            content=read_stored_document(document.storage_path, user.id),
            media_type=media_type,
            headers={"Content-Disposition": f'attachment; filename="{document.filename}"'},
        )
    path = local_document_path(document.storage_path)
    return FileResponse(path, media_type=media_type, filename=document.filename)


@router.delete("/{document_id}")
def delete_document(
    document_id: str,
    user: models.User = Depends(current_user),
    db: Session = Depends(get_db),
):
    document = db.scalar(select(models.Document).where(
        models.Document.id == document_id, models.Document.user_id == user.id
    ))
    if not document:
        raise HTTPException(status_code=404, detail="Document not found.")
    storage_path = document.storage_path
    db.delete(document)
    db.commit()
    try:
        delete_stored_document(storage_path, user.id)
    except (OSError, StorageUnavailable) as error:
        logger.exception("Failed to remove a deleted document from storage.")
        record_security_event(db, user.id, "Document cleanup failed", "A deleted document file could not be removed.", "warning", "storage_cleanup")
        db.commit()
        raise HTTPException(
            status_code=503,
            detail="The document record was removed, but its stored file could not be deleted.",
        ) from error
    return {"message": "Document deleted"}
