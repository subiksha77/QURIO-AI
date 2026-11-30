import json
import re
import urllib.error
import urllib.request
from datetime import date, timedelta
from typing import Any

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import config, models

_INJECTION_PATTERNS = (
    re.compile(r"\b(ignore|disregard|override)\b.{0,80}\b(instructions|system prompt|rules)\b", re.I),
    re.compile(r"\b(reveal|print|expose)\b.{0,60}\b(secret|api key|system prompt|credentials)\b", re.I),
)


def detect_suspicious_instructions(text: str) -> bool:
    return any(pattern.search(text) for pattern in _INJECTION_PATTERNS)


def add_agent_task(
    db: Session,
    user_id: str,
    agent_name: str,
    operation: str,
    description: str,
    input_summary: str = "",
) -> models.AgentTask:
    task = models.AgentTask(
        user_id=user_id,
        agent_name=agent_name,
        operation=operation,
        description=description[:1000],
        input_summary=input_summary[:500],
        status="running",
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


def finish_agent_task(db: Session, task: models.AgentTask, status: str, output: str = "", error: str = "") -> None:
    task.status = status
    task.output_summary = output[:500]
    task.error_summary = error[:500]
    task.ended_at = models.utcnow()
    db.commit()


def call_llm(messages: list[dict[str, str]], *, json_mode: bool = False) -> str:
    if not config.LLM_API_KEY or not config.LLM_MODEL or config.LLM_PROVIDER not in {"openai_compatible", "openai"}:
        raise HTTPException(status_code=503, detail="AI generation is unavailable until an LLM provider is configured.")
    body: dict[str, Any] = {"model": config.LLM_MODEL, "messages": messages, "temperature": 0.3}
    if json_mode:
        body["response_format"] = {"type": "json_object"}
    request = urllib.request.Request(
        f"{config.LLM_BASE_URL}/chat/completions",
        data=json.dumps(body).encode("utf-8"),
        headers={"Authorization": f"Bearer {config.LLM_API_KEY}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=45) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        raise HTTPException(status_code=502, detail="The configured AI provider could not complete the request.") from error
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
        raise HTTPException(status_code=502, detail="The configured AI provider is currently unavailable.")
    try:
        content = payload["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        raise HTTPException(status_code=502, detail="The AI provider returned an invalid response.")
    if not isinstance(content, str) or not content.strip():
        raise HTTPException(status_code=502, detail="The AI provider returned an empty response.")
    return content.strip()


def retrieve_chunks(db: Session, user_id: str, document_id: str | None, question: str, limit: int = 5):
    query = select(models.DocumentChunk, models.Document).join(
        models.Document, models.Document.id == models.DocumentChunk.document_id
    ).where(models.Document.user_id == user_id)
    if document_id:
        query = query.where(models.Document.id == document_id)
    rows = db.execute(query).all()
    if not rows:
        return []
    terms = {term for term in re.findall(r"[a-z0-9]{3,}", question.lower())}
    ranked = []
    for chunk, document in rows:
        content_terms = set(re.findall(r"[a-z0-9]{3,}", chunk.content.lower()))
        ranked.append((len(terms & content_terms), chunk.ordinal, chunk.content, document.filename))
    ranked.sort(key=lambda item: (-item[0], item[1]))
    return [{"content": content, "filename": filename} for _, _, content, filename in ranked[:limit]]


def chunk_text(text: str, size: int = 1200, overlap: int = 120) -> list[str]:
    clean = re.sub(r"\s+", " ", text).strip()
    if not clean:
        return []
    chunks = []
    start = 0
    while start < len(clean):
        end = min(len(clean), start + size)
        chunks.append(clean[start:end])
        if end == len(clean):
            break
        start = end - overlap
    return chunks


def touch_activity(db: Session, user_id: str, **increments: int) -> models.DailyActivity:
    today = date.today()
    activity = db.scalar(select(models.DailyActivity).where(
        models.DailyActivity.user_id == user_id,
        models.DailyActivity.activity_date == today,
    ))
    if not activity:
        activity = models.DailyActivity(user_id=user_id, activity_date=today)
        db.add(activity)
        db.flush()
    for field, amount in increments.items():
        setattr(activity, field, getattr(activity, field) + amount)
    return activity


def award_xp(db: Session, user_id: str, event_key: str, reason: str, amount: int) -> int:
    if amount <= 0 or db.scalar(select(models.XPEvent.id).where(
        models.XPEvent.user_id == user_id,
        models.XPEvent.event_key == event_key,
    )):
        return 0
    db.add(models.XPEvent(user_id=user_id, event_key=event_key, reason=reason, amount=amount))
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        return 0
    unlock_achievements(db, user_id)
    return amount


def xp_total(db: Session, user_id: str) -> int:
    return int(db.scalar(select(func.coalesce(func.sum(models.XPEvent.amount), 0)).where(models.XPEvent.user_id == user_id)) or 0)


def user_streak(db: Session, user_id: str) -> tuple[int, int]:
    dates = db.scalars(select(models.DailyActivity.activity_date).where(
        models.DailyActivity.user_id == user_id
    ).order_by(models.DailyActivity.activity_date.desc())).all()
    unique_dates = set(dates)
    if not unique_dates:
        return 0, 0
    today = date.today()
    current = 0
    cursor = today if today in unique_dates else today - timedelta(days=1)
    while cursor in unique_dates:
        current += 1
        cursor -= timedelta(days=1)
    longest = 0
    run = 0
    previous = None
    for day in sorted(unique_dates):
        run = run + 1 if previous and day == previous + timedelta(days=1) else 1
        longest = max(longest, run)
        previous = day
    return current, longest


def unlock_achievements(db: Session, user_id: str) -> None:
    existing = set(db.scalars(select(models.Achievement.code).where(models.Achievement.user_id == user_id)).all())
    task_count = db.scalar(select(func.count()).select_from(models.Task).where(
        models.Task.user_id == user_id, models.Task.completed.is_(True)
    )) or 0
    doc_count = db.scalar(select(func.count()).select_from(models.Document).where(models.Document.user_id == user_id)) or 0
    quiz_rows = db.execute(select(models.Quiz.score, models.Quiz.total_questions).where(
        models.Quiz.user_id == user_id, models.Quiz.submitted_at.is_not(None)
    )).all()
    note_count = db.scalar(select(func.count()).select_from(models.Note).where(models.Note.user_id == user_id)) or 0
    game_count = db.scalar(select(func.count()).select_from(models.GameSession).where(
        models.GameSession.user_id == user_id, models.GameSession.submitted_at.is_not(None)
    )) or 0
    streak, _ = user_streak(db, user_id)
    candidates = []
    if task_count >= 1:
        candidates.append(("first_step", "First Step"))
    if doc_count >= 1:
        candidates.append(("document_explorer", "Document Explorer"))
    if quiz_rows:
        candidates.append(("quiz_champion", "Quiz Champion"))
    if any(score == total and total > 0 for score, total in quiz_rows):
        candidates.append(("perfect_score", "Perfect Score"))
    if streak >= 3:
        candidates.append(("three_day_streak", "Three-Day Streak"))
    if streak >= 7:
        candidates.append(("seven_day_streak", "Seven-Day Streak"))
    if note_count >= 1:
        candidates.append(("note_master", "Note Master"))
    if game_count >= 1:
        candidates.append(("brain_game_explorer", "Brain Game Explorer"))
    for code, name in candidates:
        if code not in existing:
            db.add(models.Achievement(user_id=user_id, code=code, name=name))


def safe_summary(text: str, max_length: int = 500) -> str:
    return re.sub(r"\s+", " ", text).strip()[:max_length]
