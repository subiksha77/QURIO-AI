import hashlib
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import models
from ..database import get_db
from ..dependencies import current_user
from ..schemas import MotivationCheckInRequest, SettingsUpdate
from ..services import award_xp, touch_activity, user_streak, xp_total
from ..security import record_security_event

router = APIRouter(tags=["account"])

_QUOTES = [
    ("Small progress every day creates extraordinary results.", "Use a short, repeatable study session instead of waiting for perfect conditions."),
    ("You do not have to be perfect. You just have to keep going.", "Return to the material after a pause; consistency matters more than a flawless run."),
    ("Your future self will thank you for what you study today.", "Choose one concept, understand it deeply, and make it easier to retrieve later."),
    ("One focused hour can change your entire day.", "Remove distractions and give one important question your full attention."),
]
_CHALLENGES = [
    ("review-one-concept", "Review one concept for 15 minutes."),
    ("write-three-key-points", "Write down three key points from today's study."),
    ("practice-five-questions", "Practice five questions from a topic you are learning."),
]


def get_or_create_settings(db: Session, user_id: str) -> models.UserSettings:
    settings = db.get(models.UserSettings, user_id)
    if not settings:
        settings = models.UserSettings(user_id=user_id)
        db.add(settings)
        db.flush()
    return settings


def settings_response(user: models.User, settings: models.UserSettings) -> dict:
    return {
        "display_name": user.name,
        "theme": settings.theme,
        "daily_study_target": settings.daily_study_target,
        "preferred_duration": settings.preferred_duration,
        "difficulty": settings.difficulty,
        "notifications_enabled": settings.notifications_enabled,
        "sound_enabled": settings.sound_enabled,
    }


@router.get("/api/settings")
def get_settings(user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    settings = get_or_create_settings(db, user.id)
    db.commit()
    return settings_response(user, settings)


@router.put("/api/settings")
def update_settings(payload: SettingsUpdate, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    settings = get_or_create_settings(db, user.id)
    values = payload.model_dump(exclude_unset=True)
    display_name = values.pop("display_name", None)
    if display_name is not None:
        user.name = display_name.strip()
    for key, value in values.items():
        if value is not None:
            setattr(settings, key, value)
    db.commit()
    return settings_response(user, settings)


@router.get("/api/progress/overview")
def progress_overview(user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    xp = xp_total(db, user.id)
    current, longest = user_streak(db, user.id)
    settings = get_or_create_settings(db, user.id)
    today = db.scalar(select(models.DailyActivity).where(
        models.DailyActivity.user_id == user.id,
        models.DailyActivity.activity_date == date.today(),
    ))
    counts = {
        "documents": db.scalar(select(func.count()).select_from(models.Document).where(models.Document.user_id == user.id)) or 0,
        "notes": db.scalar(select(func.count()).select_from(models.Note).where(models.Note.user_id == user.id)) or 0,
        "quizzes_completed": db.scalar(select(func.count()).select_from(models.Quiz).where(
            models.Quiz.user_id == user.id, models.Quiz.submitted_at.is_not(None)
        )) or 0,
        "tasks_completed": db.scalar(select(func.count()).select_from(models.Task).where(
            models.Task.user_id == user.id, models.Task.completed.is_(True)
        )) or 0,
    }
    return {
        "xp": xp,
        "level": xp // 100 + 1,
        "xp_in_level": xp % 100,
        "xp_to_next_level": 100 - xp % 100,
        "current_streak": current,
        "longest_streak": longest,
        "today_minutes": today.minutes_studied if today else 0,
        "daily_study_target": settings.daily_study_target,
        **counts,
    }


@router.get("/api/progress/streak")
def progress_streak(user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    current, longest = user_streak(db, user.id)
    return {"current_streak": current, "longest_streak": longest}


@router.get("/api/progress/achievements")
def progress_achievements(user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    from ..services import unlock_achievements

    unlock_achievements(db, user.id)
    db.commit()
    unlocked = db.scalars(select(models.Achievement).where(
        models.Achievement.user_id == user.id
    ).order_by(models.Achievement.unlocked_at.desc())).all()
    definitions = [
        ("first_step", "First Step"),
        ("document_explorer", "Document Explorer"),
        ("quiz_champion", "Quiz Champion"),
        ("perfect_score", "Perfect Score"),
        ("three_day_streak", "Three-Day Streak"),
        ("seven_day_streak", "Seven-Day Streak"),
        ("note_master", "Note Master"),
        ("brain_game_explorer", "Brain Game Explorer"),
    ]
    unlocked_codes = {item.code: item for item in unlocked}
    return {"achievements": [{
        "code": code,
        "name": name,
        "unlocked": code in unlocked_codes,
        "unlocked_at": unlocked_codes[code].unlocked_at.isoformat() if code in unlocked_codes else None,
    } for code, name in definitions]}


@router.get("/api/progress/activity")
def progress_activity(user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    start = date.today() - timedelta(days=6)
    rows = db.scalars(select(models.DailyActivity).where(
        models.DailyActivity.user_id == user.id,
        models.DailyActivity.activity_date >= start,
    ).order_by(models.DailyActivity.activity_date)).all()
    by_day = {row.activity_date: row for row in rows}
    return {"activity": [{
        "date": (start + timedelta(days=index)).isoformat(),
        "minutes": by_day[start + timedelta(days=index)].minutes_studied if start + timedelta(days=index) in by_day else 0,
    } for index in range(7)]}


def daily_challenge(user_id: str, today: date) -> dict:
    digest = hashlib.sha256(f"{user_id}:{today.isoformat()}".encode()).digest()
    index = digest[0] % len(_CHALLENGES)
    code, description = _CHALLENGES[index]
    return {"id": f"{today.isoformat()}-{code}", "description": description}


@router.get("/api/motivation/daily")
def motivation_daily(user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    today = date.today()
    digest = hashlib.sha256(f"quote:{user.id}:{today.isoformat()}".encode()).digest()
    quote, explanation = _QUOTES[digest[0] % len(_QUOTES)]
    challenge = daily_challenge(user.id, today)
    challenge["completed"] = db.scalar(select(models.XPEvent.id).where(
        models.XPEvent.user_id == user.id,
        models.XPEvent.event_key == f"challenge-complete:{challenge['id']}",
    )) is not None
    return {"date": today.isoformat(), "quote": quote, "explanation": explanation, "challenge": challenge}


@router.post("/api/motivation/check-in")
def motivation_checkin(user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    today = date.today()
    existing = db.scalar(select(models.MotivationCheckIn).where(
        models.MotivationCheckIn.user_id == user.id,
        models.MotivationCheckIn.checkin_date == today,
    ))
    if existing:
        return {"checked_in": True, "awarded_xp": 0}
    db.add(models.MotivationCheckIn(user_id=user.id, checkin_date=today))
    touch_activity(db, user.id)
    awarded = award_xp(db, user.id, f"motivation-checkin:{today.isoformat()}", "daily_checkin", 10)
    db.commit()
    return {"checked_in": True, "awarded_xp": awarded}


@router.post("/api/motivation/challenge/complete")
def complete_challenge(
    payload: MotivationCheckInRequest,
    user: models.User = Depends(current_user),
    db: Session = Depends(get_db),
):
    challenge = daily_challenge(user.id, date.today())
    if payload.challenge_id != challenge["id"]:
        raise HTTPException(status_code=404, detail="Today's challenge was not found.")
    touch_activity(db, user.id)
    awarded = award_xp(db, user.id, f"challenge-complete:{challenge['id']}", "daily_challenge", 10)
    db.commit()
    return {"completed": True, "challenge_id": challenge["id"], "awarded_xp": awarded}


@router.get("/api/security/events")
def security_events(user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    events = db.scalars(select(models.SecurityEvent).where(
        models.SecurityEvent.user_id == user.id
    ).order_by(models.SecurityEvent.created_at.desc()).limit(100)).all()
    return {"events": [{
        "title": item.title,
        "description": item.description,
        "severity": item.severity,
        "type": item.type,
        "created_at": item.created_at.isoformat(),
    } for item in events]}


@router.get("/api/security/summary")
def security_summary(user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    events = db.scalars(select(models.SecurityEvent).where(models.SecurityEvent.user_id == user.id)).all()
    by_severity = {}
    for event in events:
        by_severity[event.severity] = by_severity.get(event.severity, 0) + 1
    return {"total_events": len(events), "by_severity": by_severity}
