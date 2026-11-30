import json
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import models
from ..database import get_db
from ..dependencies import current_user
from ..schemas import GameSessionCreate, GameSubmitRequest
from ..security import check_rate_limit
from ..services import award_xp, touch_activity

router = APIRouter(prefix="/api/games", tags=["games"])


@router.post("/sessions", status_code=201)
def create_game_session(payload: GameSessionCreate, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    game_session = models.GameSession(user_id=user.id, game_type=payload.game_type)
    db.add(game_session)
    db.commit()
    return {
        "id": game_session.id,
        "game_type": game_session.game_type,
        "started_at": game_session.started_at.isoformat(),
        "score_validation": "client_reported_best_effort",
    }


@router.post("/sessions/{session_id}/submit")
def submit_game_session(
    session_id: str,
    payload: GameSubmitRequest,
    request: Request,
    user: models.User = Depends(current_user),
    db: Session = Depends(get_db),
):
    check_rate_limit(request, "game-submit", 60)
    game_session = db.scalar(select(models.GameSession).where(
        models.GameSession.id == session_id,
        models.GameSession.user_id == user.id,
    ))
    if not game_session:
        raise HTTPException(status_code=404, detail="Game session not found.")
    if game_session.submitted_at:
        if game_session.idempotency_key == payload.idempotency_key and game_session.result_json:
            return json.loads(game_session.result_json)
        raise HTTPException(status_code=409, detail="This game session has already been submitted.")
    if game_session.started_at + timedelta(days=1) < models.utcnow():
        raise HTTPException(status_code=410, detail="This game session has expired.")

    max_scores = {"memory": 1, "quick": 4, "scramble": 1000, "focus": 25, "number": 10000}
    if payload.score > max_scores[game_session.game_type]:
        raise HTTPException(status_code=422, detail="The submitted score is outside the game's supported range.")
    reward = {
        "memory": 20 if payload.score == 1 else 0,
        "quick": min(20, payload.score * 5),
        "scramble": min(20, (payload.score // 3) * 5),
        "focus": 25 if payload.score >= 25 else 0,
        "number": 20 if payload.score >= 10 else 0,
    }[game_session.game_type]
    key_record = db.scalar(select(models.GameSession).where(models.GameSession.idempotency_key == payload.idempotency_key))
    if key_record and key_record.id != game_session.id:
        raise HTTPException(status_code=409, detail="This submission key has already been used.")

    result = {
        "session_id": game_session.id,
        "game_type": game_session.game_type,
        "score": payload.score,
        "awarded_xp": reward,
        "score_validation": "client_reported_best_effort",
    }
    try:
        claimed = db.execute(update(models.GameSession).where(
            models.GameSession.id == game_session.id,
            models.GameSession.user_id == user.id,
            models.GameSession.submitted_at.is_(None),
        ).values(
            score=payload.score,
            idempotency_key=payload.idempotency_key,
            submitted_at=models.utcnow(),
        ))
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(status_code=409, detail="This submission key has already been used.") from error
    if claimed.rowcount != 1:
        db.rollback()
        raise HTTPException(status_code=409, detail="This game session has already been submitted.")
    game_session.score = payload.score
    game_session.result_json = json.dumps(result)
    if game_session.game_type == "focus" and payload.score >= 25:
        touch_activity(db, user.id, minutes_studied=25)
    awarded = award_xp(db, user.id, f"game-completed:{game_session.id}", f"game_{game_session.game_type}", reward)
    result["awarded_xp"] = awarded
    game_session.result_json = json.dumps(result)
    db.commit()
    return result


@router.get("/sessions")
def list_game_sessions(user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    sessions = db.scalars(select(models.GameSession).where(
        models.GameSession.user_id == user.id,
        models.GameSession.submitted_at.is_not(None),
    ).order_by(models.GameSession.submitted_at.desc()).limit(100)).all()
    best = {}
    for session in sessions:
        best[session.game_type] = max(best.get(session.game_type, 0), session.score or 0)
    return {
        "sessions": [{
            "id": session.id,
            "game_type": session.game_type,
            "score": session.score,
            "submitted_at": session.submitted_at.isoformat(),
            "score_validation": "client_reported_best_effort",
        } for session in sessions],
        "best_scores": best,
    }
