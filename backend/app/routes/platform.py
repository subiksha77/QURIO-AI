import secrets

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import models
from ..database import get_db
from ..dependencies import current_user
from ..schemas import (
    ClassroomAssignmentCreate,
    ClassroomCreate,
    ClassroomEnrollmentCreate,
    RoleUpdate,
)

router = APIRouter(tags=["platform"])


def require_role(user: models.User, allowed: set[str]):
    if user.role not in allowed:
        raise HTTPException(status_code=403, detail="You do not have permission for this operation.")


def public_classroom(classroom: models.Classroom) -> dict:
    return {
        "id": classroom.id,
        "name": classroom.name,
        "subject": classroom.subject,
        "description": classroom.description,
        "invite_code": classroom.invite_code,
        "members": [{
            "id": member.id,
            "user_id": member.user_id,
            "role": member.role,
        } for member in sorted(classroom.members, key=lambda item: item.joined_at)],
        "assignments": [{
            "id": assignment.id,
            "title": assignment.title,
            "description": assignment.description,
            "due_date": assignment.due_date.isoformat() if assignment.due_date else None,
        } for assignment in sorted(classroom.assignments, key=lambda item: item.created_at)],
    }


@router.get("/api/platform/status")
def platform_status(user: models.User = Depends(current_user)):
    return {
        "role": user.role,
        "permissions": {
            "teacher": user.role in {"teacher", "admin"},
            "admin": user.role == "admin",
        },
    }


@router.get("/api/classrooms")
def list_classrooms(user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    require_role(user, {"teacher", "admin"})
    classrooms = db.scalars(select(models.Classroom).where(
        models.Classroom.teacher_id == user.id
    ).order_by(models.Classroom.created_at.desc())).all()
    return {"classrooms": [public_classroom(classroom) for classroom in classrooms]}


@router.post("/api/classrooms", status_code=201)
def create_classroom(
    payload: ClassroomCreate,
    user: models.User = Depends(current_user),
    db: Session = Depends(get_db),
):
    require_role(user, {"teacher", "admin"})
    classroom = models.Classroom(
        teacher_id=user.id,
        name=payload.name.strip(),
        subject=payload.subject.strip(),
        description=payload.description.strip(),
        invite_code=secrets.token_hex(5).upper(),
    )
    db.add(classroom)
    db.flush()
    db.add(models.ClassroomMember(
        classroom_id=classroom.id,
        user_id=user.id,
        role="teacher",
    ))
    db.commit()
    db.refresh(classroom)
    return {"classroom": public_classroom(classroom)}


@router.post("/api/classrooms/{classroom_id}/members", status_code=201)
def add_classroom_member(
    classroom_id: str,
    payload: ClassroomEnrollmentCreate,
    user: models.User = Depends(current_user),
    db: Session = Depends(get_db),
):
    classroom = db.scalar(select(models.Classroom).where(
        models.Classroom.id == classroom_id,
        models.Classroom.teacher_id == user.id,
    ))
    if not classroom:
        raise HTTPException(status_code=404, detail="Classroom not found.")
    student = db.scalar(select(models.User).where(
        models.User.email == payload.email.strip().lower()
    ))
    if not student:
        raise HTTPException(status_code=404, detail="Student account not found.")
    existing = db.scalar(select(models.ClassroomMember).where(
        models.ClassroomMember.classroom_id == classroom.id,
        models.ClassroomMember.user_id == student.id,
    ))
    if existing:
        raise HTTPException(status_code=409, detail="Student is already enrolled.")
    db.add(models.ClassroomMember(
        classroom_id=classroom.id,
        user_id=student.id,
        role="student",
    ))
    db.commit()
    db.refresh(classroom)
    return {"classroom": public_classroom(classroom)}


@router.post("/api/classrooms/{classroom_id}/assignments", status_code=201)
def create_classroom_assignment(
    classroom_id: str,
    payload: ClassroomAssignmentCreate,
    user: models.User = Depends(current_user),
    db: Session = Depends(get_db),
):
    classroom = db.scalar(select(models.Classroom).where(
        models.Classroom.id == classroom_id,
        models.Classroom.teacher_id == user.id,
    ))
    if not classroom:
        raise HTTPException(status_code=404, detail="Classroom not found.")
    assignment = models.ClassroomAssignment(
        classroom_id=classroom.id,
        title=payload.title.strip(),
        description=payload.description.strip(),
        due_date=payload.due_date,
    )
    db.add(assignment)
    db.commit()
    db.refresh(classroom)
    return {"classroom": public_classroom(classroom)}


@router.patch("/api/admin/users/{user_id}/role")
def update_user_role(
    user_id: str,
    payload: RoleUpdate,
    user: models.User = Depends(current_user),
    db: Session = Depends(get_db),
):
    require_role(user, {"admin"})
    target = db.get(models.User, user_id)
    if not target:
        raise HTTPException(status_code=404, detail="User not found.")
    if target.id == user.id:
        raise HTTPException(status_code=409, detail="Use a separate administrator account to change the current role.")
    target.role = payload.role
    db.commit()
    db.refresh(target)
    return {"user": {
        "id": target.id,
        "name": target.name,
        "email": target.email,
        "role": target.role,
    }}


@router.get("/api/admin/summary")
def admin_summary(user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    require_role(user, {"admin"})
    return {
        "users": db.scalar(select(func.count()).select_from(models.User)) or 0,
        "active_sessions": db.scalar(select(func.count()).select_from(models.UserSession)) or 0,
        "documents": db.scalar(select(func.count()).select_from(models.Document)) or 0,
        "quizzes": db.scalar(select(func.count()).select_from(models.Quiz)) or 0,
        "classrooms": db.scalar(select(func.count()).select_from(models.Classroom)) or 0,
        "security_events": db.scalar(select(func.count()).select_from(models.SecurityEvent)) or 0,
        "community_questions": db.scalar(select(func.count()).select_from(models.CommunityQuestion)) or 0,
    }
