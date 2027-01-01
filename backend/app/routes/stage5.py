import secrets

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models
from ..database import get_db
from ..dependencies import current_user
from ..schemas import (
    CommunityQuestionCreate,
    StudyRoomCreate,
    StudyRoomJoin,
    StudyRoomMessageCreate,
)

router = APIRouter(tags=["stage5"])


def public_room(room: models.StudyRoom, db: Session) -> dict:
    members = db.scalars(select(models.StudyRoomMember).where(
        models.StudyRoomMember.room_id == room.id
    ).order_by(models.StudyRoomMember.joined_at)).all()
    messages = db.scalars(select(models.StudyRoomMessage).where(
        models.StudyRoomMessage.room_id == room.id
    ).order_by(models.StudyRoomMessage.created_at.desc()).limit(50)).all()
    messages.reverse()
    return {
        "id": room.id,
        "name": room.name,
        "topic": room.topic,
        "goal": room.goal,
        "invite_code": room.invite_code,
        "timer_seconds": room.timer_seconds,
        "status": room.status,
        "members": [{
            "id": member.id,
            "user_id": member.user_id,
            "role": member.role,
        } for member in members],
        "messages": [{
            "id": message.id,
            "user_id": message.user_id,
            "content": message.content,
            "created_at": message.created_at.isoformat(),
        } for message in messages],
    }


def is_room_member(db: Session, room_id: str, user_id: str) -> bool:
    return db.scalar(select(models.StudyRoomMember.id).where(
        models.StudyRoomMember.room_id == room_id,
        models.StudyRoomMember.user_id == user_id,
    )) is not None


@router.get("/api/study-rooms")
def list_study_rooms(user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    member_room_ids = db.scalars(select(models.StudyRoomMember.room_id).where(
        models.StudyRoomMember.user_id == user.id
    )).all()
    rooms = db.scalars(select(models.StudyRoom).where(
        models.StudyRoom.id.in_(member_room_ids)
    ).order_by(models.StudyRoom.created_at.desc())).all() if member_room_ids else []
    return {"rooms": [public_room(room, db) for room in rooms]}


@router.post("/api/study-rooms", status_code=201)
def create_study_room(
    payload: StudyRoomCreate,
    user: models.User = Depends(current_user),
    db: Session = Depends(get_db),
):
    room = models.StudyRoom(
        owner_id=user.id,
        name=payload.name.strip(),
        topic=payload.topic.strip(),
        goal=payload.goal.strip(),
        timer_seconds=payload.timer_seconds,
        invite_code=secrets.token_hex(4).upper(),
    )
    db.add(room)
    db.flush()
    db.add(models.StudyRoomMember(room_id=room.id, user_id=user.id, role="owner"))
    db.commit()
    db.refresh(room)
    return {"room": public_room(room, db)}


@router.post("/api/study-rooms/join")
def join_study_room(
    payload: StudyRoomJoin,
    user: models.User = Depends(current_user),
    db: Session = Depends(get_db),
):
    room = db.scalar(select(models.StudyRoom).where(
        models.StudyRoom.invite_code == payload.invite_code.strip().upper(),
        models.StudyRoom.status == "active",
    ))
    if not room:
        raise HTTPException(status_code=404, detail="Active study room not found.")
    if not is_room_member(db, room.id, user.id):
        db.add(models.StudyRoomMember(room_id=room.id, user_id=user.id, role="member"))
        db.commit()
    db.refresh(room)
    return {"room": public_room(room, db)}


@router.get("/api/study-rooms/{room_id}")
def get_study_room(
    room_id: str,
    user: models.User = Depends(current_user),
    db: Session = Depends(get_db),
):
    room = db.scalar(select(models.StudyRoom).where(models.StudyRoom.id == room_id))
    if not room or not is_room_member(db, room.id, user.id):
        raise HTTPException(status_code=404, detail="Study room not found.")
    return {"room": public_room(room, db)}


@router.post("/api/study-rooms/{room_id}/messages", status_code=201)
def create_room_message(
    room_id: str,
    payload: StudyRoomMessageCreate,
    user: models.User = Depends(current_user),
    db: Session = Depends(get_db),
):
    room = db.scalar(select(models.StudyRoom).where(models.StudyRoom.id == room_id))
    if not room or not is_room_member(db, room.id, user.id):
        raise HTTPException(status_code=404, detail="Study room not found.")
    message = models.StudyRoomMessage(
        room_id=room.id,
        user_id=user.id,
        content=payload.content.strip(),
    )
    db.add(message)
    db.commit()
    db.refresh(message)
    return {"message": {
        "id": message.id,
        "user_id": message.user_id,
        "content": message.content,
        "created_at": message.created_at.isoformat(),
    }}


@router.post("/api/study-rooms/{room_id}/end")
def end_study_room(
    room_id: str,
    user: models.User = Depends(current_user),
    db: Session = Depends(get_db),
):
    room = db.scalar(select(models.StudyRoom).where(models.StudyRoom.id == room_id))
    if not room:
        raise HTTPException(status_code=404, detail="Study room not found.")
    membership = db.scalar(select(models.StudyRoomMember).where(
        models.StudyRoomMember.room_id == room.id,
        models.StudyRoomMember.user_id == user.id,
    ))
    if not membership or membership.role != "owner":
        raise HTTPException(status_code=403, detail="Only the room owner can end this session.")
    room.status = "ended"
    db.commit()
    return {"room": public_room(room, db)}


@router.get("/api/community/questions")
def list_questions(db: Session = Depends(get_db), user: models.User = Depends(current_user)):
    questions = db.scalars(select(models.CommunityQuestion).where(
        models.CommunityQuestion.status == "open"
    ).order_by(models.CommunityQuestion.created_at.desc())).all()
    return {"questions": [{
        "id": question.id,
        "subject": question.subject,
        "title": question.title,
        "content": question.content,
        "created_at": question.created_at.isoformat(),
    } for question in questions]}


@router.post("/api/community/questions", status_code=201)
def create_question(
    payload: CommunityQuestionCreate,
    user: models.User = Depends(current_user),
    db: Session = Depends(get_db),
):
    question = models.CommunityQuestion(
        user_id=user.id,
        subject=payload.subject.strip(),
        title=payload.title.strip(),
        content=payload.content.strip(),
    )
    db.add(question)
    db.commit()
    db.refresh(question)
    return {"question": {
        "id": question.id,
        "subject": question.subject,
        "title": question.title,
        "content": question.content,
        "created_at": question.created_at.isoformat(),
    }}


@router.post("/api/community/questions/{question_id}/report")
def report_question(
    question_id: str,
    user: models.User = Depends(current_user),
    db: Session = Depends(get_db),
):
    question = db.scalar(select(models.CommunityQuestion).where(
        models.CommunityQuestion.id == question_id
    ))
    if not question:
        raise HTTPException(status_code=404, detail="Question not found.")
    question.report_count += 1
    if question.report_count >= 3:
        question.status = "review"
    db.commit()
    return {"reported": True, "status": question.status}
