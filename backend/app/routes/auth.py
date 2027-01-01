import secrets
from datetime import timedelta

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, VerificationError
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import config, models
from ..database import get_db
from ..mail import send_password_reset
from ..models import utcnow
from ..schemas import ForgotPasswordRequest, LoginRequest, ProfileUpdate, RegisterRequest, ResetPasswordRequest
from ..security import (
    check_rate_limit,
    clear_session,
    csrf_for_session,
    create_session,
    get_live_session,
    require_user,
    rotate_session,
    sha256,
)
from ..storage import StorageUnavailable, delete_document as delete_stored_document

router = APIRouter(prefix="/api/auth", tags=["authentication"])
password_hasher = PasswordHasher()


def public_user(user: models.User) -> dict:
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "role": user.role,
        "created_at": user.created_at.isoformat(),
    }


@router.get("/csrf")
def csrf_bootstrap(request: Request, response: Response, db: Session = Depends(get_db)):
    session = get_live_session(db, request.cookies.get(config.SESSION_COOKIE_NAME))
    if session:
        csrf = csrf_for_session(request.cookies[config.SESSION_COOKIE_NAME])
        session.csrf_hash = sha256(csrf)
        session.last_seen_at = utcnow()
        db.commit()
        return {"csrf_token": csrf}
    if request.cookies.get(config.SESSION_COOKIE_NAME):
        response.delete_cookie(
            config.SESSION_COOKIE_NAME,
            path="/",
            secure=config.SESSION_COOKIE_SECURE,
            httponly=True,
            samesite="lax",
        )
    _, csrf = create_session(db, response)
    return {"csrf_token": csrf}


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, request: Request, db: Session = Depends(get_db)):
    check_rate_limit(request, "register", 5)
    if db.scalar(select(models.User.id).where(models.User.email == payload.email)):
        raise HTTPException(status_code=409, detail="An account with this email already exists.")
    user = models.User(name=payload.name, email=payload.email, password_hash=password_hasher.hash(payload.password))
    db.add(user)
    db.flush()
    db.add(models.UserSettings(user_id=user.id))
    db.commit()
    return {"message": "Account created"}


@router.post("/login")
def login(payload: LoginRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    check_rate_limit(request, "login", 10)
    user = db.scalar(select(models.User).where(models.User.email == payload.email))
    valid = False
    if user:
        try:
            valid = password_hasher.verify(user.password_hash, payload.password)
        except (VerifyMismatchError, VerificationError):
            valid = False
    if not valid or not user:
        raise HTTPException(status_code=401, detail="Email or password is incorrect.")
    if password_hasher.check_needs_rehash(user.password_hash):
        user.password_hash = password_hasher.hash(payload.password)
        db.commit()
    rotate_session(db, request, response, user.id)
    return {"user": public_user(user)}


@router.post("/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    clear_session(db, request, response)
    return {"message": "Signed out"}


@router.get("/me")
def me(request: Request, db: Session = Depends(get_db)):
    return {"user": public_user(require_user(request, db))}


@router.patch("/profile")
def update_profile(
    payload: ProfileUpdate,
    request: Request,
    db: Session = Depends(get_db),
):
    user = require_user(request, db)
    user.name = payload.name.strip()
    db.commit()
    db.refresh(user)
    return public_user(user)


@router.get("/export")
def export_account(request: Request, db: Session = Depends(get_db)):
    user = require_user(request, db)
    documents = db.scalars(select(models.Document).where(models.Document.user_id == user.id)).all()
    notes = db.scalars(select(models.Note).where(models.Note.user_id == user.id)).all()
    tasks = db.scalars(select(models.Task).where(models.Task.user_id == user.id)).all()
    quizzes = db.scalars(select(models.Quiz).where(models.Quiz.user_id == user.id)).all()
    settings = db.get(models.UserSettings, user.id)
    payload = {
        "exported_at": utcnow().isoformat(),
        "profile": public_user(user),
        "settings": {
            "theme": settings.theme,
            "daily_study_target": settings.daily_study_target,
            "language": settings.language,
            "learner_level": settings.learner_level,
        } if settings else None,
        "documents": [{
            "id": document.id,
            "filename": document.filename,
            "file_type": document.file_type,
            "extracted_text": document.extracted_text,
            "created_at": document.created_at.isoformat(),
        } for document in documents],
        "notes": [{
            "id": note.id,
            "title": note.title,
            "content": note.content,
            "created_at": note.created_at.isoformat(),
        } for note in notes],
        "tasks": [{
            "id": task.id,
            "title": task.title,
            "description": task.description,
            "due_date": task.due_date.isoformat() if task.due_date else None,
            "completed": task.completed,
        } for task in tasks],
        "quizzes": [{
            "id": quiz.id,
            "title": quiz.title,
            "topic": quiz.topic,
            "submitted": quiz.submitted_at is not None,
            "score": quiz.score,
            "total_questions": quiz.total_questions,
        } for quiz in quizzes],
    }
    response = JSONResponse(payload)
    response.headers["Content-Disposition"] = 'attachment; filename="qurio-account-export.json"'
    return response


@router.delete("/account")
def delete_account(request: Request, response: Response, db: Session = Depends(get_db)):
    user = require_user(request, db)
    for document in db.scalars(select(models.Document).where(models.Document.user_id == user.id)).all():
        try:
            delete_stored_document(document.storage_path, user.id)
        except (OSError, StorageUnavailable):
            pass
    clear_session(db, request, response)
    db.delete(user)
    db.commit()
    return {"message": "Account and associated learning data deleted"}


@router.post("/forgot-password")
def forgot_password(payload: ForgotPasswordRequest, request: Request, db: Session = Depends(get_db)):
    check_rate_limit(request, "forgot-password", 3, 300)
    if not config.EMAIL_API_KEY or not config.EMAIL_FROM or config.EMAIL_PROVIDER != "sendgrid":
        raise HTTPException(status_code=503, detail="Password reset email is not configured.")
    user = db.scalar(select(models.User).where(models.User.email == payload.email))
    if user:
        token = secrets.token_urlsafe(32)
        db.add(models.PasswordResetToken(
            user_id=user.id,
            token_hash=sha256(token),
            expires_at=utcnow() + timedelta(minutes=30),
        ))
        db.commit()
        delivered = send_password_reset(user.email, token)
        if not delivered:
            db.add(models.SecurityEvent(
                user_id=None,
                title="Password reset email delivery failed",
                description="The configured email provider could not deliver a reset message.",
                severity="warning",
                type="email_delivery",
            ))
            db.commit()
    return {"message": "If the account exists, a password reset email will be sent when email delivery is available."}


@router.post("/reset-password")
def reset_password(payload: ResetPasswordRequest, request: Request, db: Session = Depends(get_db)):
    check_rate_limit(request, "reset-password", 5)
    reset = db.scalar(select(models.PasswordResetToken).where(
        models.PasswordResetToken.token_hash == sha256(payload.token),
        models.PasswordResetToken.used_at.is_(None),
        models.PasswordResetToken.expires_at > utcnow(),
    ))
    if not reset:
        raise HTTPException(status_code=400, detail="This password reset link is invalid or expired.")
    user = db.get(models.User, reset.user_id)
    if not user:
        raise HTTPException(status_code=400, detail="This password reset link is invalid or expired.")
    user.password_hash = password_hasher.hash(payload.password)
    reset.used_at = utcnow()
    db.query(models.PasswordResetToken).filter(
        models.PasswordResetToken.user_id == user.id,
        models.PasswordResetToken.id != reset.id,
    ).delete(synchronize_session=False)
    db.query(models.UserSession).filter(models.UserSession.user_id == user.id).delete(synchronize_session=False)
    db.commit()
    return {"message": "Password reset successfully"}
