from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models
from ..database import get_db
from ..dependencies import current_user
from ..documents import extract_uploaded_file
from ..services import detect_suspicious_instructions, touch_activity
from ..security import record_security_event

router = APIRouter(prefix="/api/documents", tags=["documents"])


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
        for ordinal, content in enumerate(chunks):
            db.add(models.DocumentChunk(document_id=document.id, ordinal=ordinal, content=content))
        touch_activity(db, user.id, documents_processed=1)
        if detect_suspicious_instructions(text):
            record_security_event(
                db, user.id, "Suspicious document instructions",
                "Uploaded document contains text resembling instruction override attempts. Content remains untrusted.",
                "warning", "document_prompt_injection",
            )
        db.commit()
    except Exception:
        db.rollback()
        storage_path.unlink(missing_ok=True)
        raise
    db.refresh(document)
    return {"document": public_document(document)}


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
    storage_path = Path(document.storage_path)
    db.delete(document)
    db.commit()
    try:
        storage_path.unlink(missing_ok=True)
    except OSError:
        record_security_event(db, user.id, "Document cleanup failed", "A deleted document file could not be removed.", "warning", "storage_cleanup")
        db.commit()
    return {"message": "Document deleted"}
