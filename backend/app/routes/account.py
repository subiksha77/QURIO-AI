import hashlib
import json
from datetime import date, datetime, timedelta
import hmac

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import models
from ..database import get_db
from ..dependencies import current_user
from ..schemas import (
    ComprehensionAssessmentRequest,
    LearningTwinFeedbackCreate,
    MotivationCheckInRequest,
    OfflineLessonSyncRequest,
    SettingsUpdate,
)
from ..services import (
    award_daily_challenge_xp,
    award_xp,
    completed_study_task_today,
    touch_activity,
    user_streak,
    xp_total,
)
from ..security import sha256

router = APIRouter(tags=["account"])


def offline_lesson_response(lesson: models.OfflineLesson) -> dict:
    return {
        "client_id": lesson.client_id,
        "title": lesson.title,
        "content": lesson.content,
        "language": lesson.language,
        "updated_at": lesson.updated_at.isoformat(),
    }


@router.get("/api/offline/lessons")
def list_offline_lessons(user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    lessons = db.scalars(
        select(models.OfflineLesson)
        .where(models.OfflineLesson.user_id == user.id)
        .order_by(models.OfflineLesson.updated_at.desc())
        .limit(100)
    ).all()
    return {"lessons": [offline_lesson_response(lesson) for lesson in lessons]}


@router.post("/api/offline/lessons/sync")
def sync_offline_lessons(
    payload: OfflineLessonSyncRequest,
    user: models.User = Depends(current_user),
    db: Session = Depends(get_db),
):
    synced = []
    for item in payload.lessons:
        lesson = db.scalar(select(models.OfflineLesson).where(
            models.OfflineLesson.user_id == user.id,
            models.OfflineLesson.client_id == item.client_id,
        ))
        if lesson is None:
            lesson = models.OfflineLesson(user_id=user.id, client_id=item.client_id)
            db.add(lesson)
        lesson.title = item.title
        lesson.content = item.content
        lesson.language = item.language
        synced.append(lesson)
    db.commit()
    for lesson in synced:
        db.refresh(lesson)
    return {"lessons": [offline_lesson_response(lesson) for lesson in synced]}


@router.delete("/api/offline/lessons/{client_id}")
def delete_offline_lesson(
    client_id: str,
    user: models.User = Depends(current_user),
    db: Session = Depends(get_db),
):
    lesson = db.scalar(select(models.OfflineLesson).where(
        models.OfflineLesson.user_id == user.id,
        models.OfflineLesson.client_id == client_id,
    ))
    if lesson is None:
        raise HTTPException(status_code=404, detail="Offline lesson not found.")
    db.delete(lesson)
    db.commit()
    return {"deleted": True}


_QUOTES = [
    ("Small progress every day creates extraordinary results.", "Use a short, repeatable study session instead of waiting for perfect conditions."),
    ("You do not have to be perfect. You just have to keep going.", "Return to the material after a pause; consistency matters more than a flawless run."),
    ("Your future self will thank you for what you study today.", "Choose one concept, understand it deeply, and make it easier to retrieve later."),
    ("One focused hour can change your entire day.", "Remove distractions and give one important question your full attention."),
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
        "language": settings.language,
        "learner_level": settings.learner_level,
        "text_size": settings.text_size,
        "high_contrast": settings.high_contrast,
        "low_bandwidth": settings.low_bandwidth,
        "notifications_enabled": settings.notifications_enabled,
        "sound_enabled": settings.sound_enabled,
        "primary_subject": settings.primary_subject,
        "learning_goal": settings.learning_goal,
        "onboarding_completed": settings.onboarding_completed,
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


@router.get("/api/progress")
def progress_summary(user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    overview = progress_overview(user, db)
    activity = progress_activity(user, db)["activity"]
    achievements = progress_achievements(user, db)["achievements"]
    return {
        **overview,
        "streak": overview["current_streak"],
        "weekly_minutes": [item["minutes"] for item in activity],
        "weekly_activity": activity,
        "achievements": achievements,
    }


@router.get("/api/dashboard")
def dashboard(user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    settings = get_or_create_settings(db, user.id)
    today = date.today()
    xp = xp_total(db, user.id)
    activity = db.scalar(select(models.DailyActivity).where(
        models.DailyActivity.user_id == user.id,
        models.DailyActivity.activity_date == today,
    ))
    counts = {
        "documents": db.scalar(select(func.count()).select_from(models.Document).where(
            models.Document.user_id == user.id,
        )) or 0,
        "notes": db.scalar(select(func.count()).select_from(models.Note).where(
            models.Note.user_id == user.id,
        )) or 0,
        "pending_tasks": db.scalar(select(func.count()).select_from(models.Task).where(
            models.Task.user_id == user.id,
            models.Task.completed.is_(False),
        )) or 0,
        "quizzes": db.scalar(select(func.count()).select_from(models.Quiz).where(
            models.Quiz.user_id == user.id,
        )) or 0,
    }
    return {
        "user": {"id": user.id, "name": user.name, "email": user.email},
        "xp": xp,
        "level": xp // 100 + 1,
        "daily_goal": settings.daily_study_target,
        "studied_today": activity.minutes_studied if activity else 0,
        "challenge_completed": db.scalar(select(models.XPEvent.id).where(
            models.XPEvent.user_id == user.id,
            models.XPEvent.event_key == f"challenge-complete:{today.isoformat()}-complete-study-task",
        )) is not None,
        "counts": counts,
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


@router.get("/api/progress/topics")
def topic_progress(user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    performances = db.scalars(
        select(models.TopicPerformance)
        .where(models.TopicPerformance.user_id == user.id)
        .order_by(models.TopicPerformance.updated_at.desc())
    ).all()
    topics = []
    for performance in performances:
        accuracy = (
            round(performance.correct_answers / performance.total_answers * 100)
            if performance.total_answers
            else 0
        )
        # Three-tier mastery classification:
        # - mastered:       ≥ 80 % accuracy AND at least 2 attempts
        # - developing:     ≥ 70 % OR fewer than 2 attempts (insufficient data)
        # - needs_revision: < 70 % accuracy AND at least 2 attempts
        if performance.total_answers == 0 or performance.attempts < 1:
            status = "developing"
            recommendation = f"Take a quiz on {performance.topic} to begin tracking your progress."
        elif accuracy >= 80 and performance.attempts >= 2:
            status = "mastered"
            recommendation = f"Great work on {performance.topic}! Take advanced practice to maintain mastery."
        elif accuracy >= 70:
            status = "developing"
            recommendation = f"Keep practicing {performance.topic} to build confidence."
        else:
            status = "needs_revision"
            recommendation = (
                f"Revise {performance.topic}: your accuracy is {accuracy}%. "
                "Re-read the relevant document section and retry a focused quiz."
            )
        topics.append({
            "topic": performance.topic,
            "attempts": performance.attempts,
            "correct_answers": performance.correct_answers,
            "total_answers": performance.total_answers,
            "accuracy": accuracy,
            "status": status,
            "recommendation": recommendation,
        })
    weak_topics = [item for item in topics if item["status"] == "needs_revision"]
    mastered_topics = [item for item in topics if item["status"] == "mastered"]
    return {
        "topics": topics,
        "weak_topics": weak_topics,
        "mastered_topics": mastered_topics,
    }


@router.get("/api/progress/gaps")
def learning_gaps(user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    """
    Learning-gap identification endpoint.

    Returns weak topics (accuracy < 70 %, at least 1 attempt), ordered by
    ascending accuracy so the most urgent gaps appear first.  Each gap includes
    an actionable next-step recommendation.
    """
    performances = db.scalars(
        select(models.TopicPerformance)
        .where(
            models.TopicPerformance.user_id == user.id,
            models.TopicPerformance.total_answers > 0,
        )
    ).all()

    gaps = []
    for performance in performances:
        accuracy = round(performance.correct_answers / performance.total_answers * 100)
        if accuracy < 70:
            gaps.append({
                "topic": performance.topic,
                "accuracy": accuracy,
                "attempts": performance.attempts,
                "correct_answers": performance.correct_answers,
                "total_answers": performance.total_answers,
                "recommendation": (
                    f"Your accuracy on '{performance.topic}' is {accuracy}%. "
                    "Re-read the relevant document section, then take another quiz on this topic."
                ),
                "next_steps": [
                    f"Search your documents for content about '{performance.topic}'.",
                    "Generate a new quiz at easy difficulty to rebuild confidence.",
                    "Review the AI assistant's explanation for missed questions.",
                ],
            })

    gaps.sort(key=lambda item: item["accuracy"])
    return {
        "gaps": gaps,
        "gap_count": len(gaps),
        "has_gaps": bool(gaps),
        "message": (
            f"You have {len(gaps)} topic{'s' if len(gaps) != 1 else ''} that need revision."
            if gaps
            else "No learning gaps detected. Keep practising to maintain your progress."
        ),
    }


@router.get("/api/twin")
def learning_twin(user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    settings = get_or_create_settings(db, user.id)
    topic_rows = db.scalars(
        select(models.TopicPerformance)
        .where(models.TopicPerformance.user_id == user.id)
        .order_by(models.TopicPerformance.updated_at.desc())
    ).all()
    topic_profile = []
    strengths = []
    weaknesses = []
    revision = []
    now = models.utcnow()
    for performance in topic_rows:
        accuracy = (
            round(performance.correct_answers / performance.total_answers * 100)
            if performance.total_answers else 0
        )
        if performance.attempts >= 2 and accuracy >= 80:
            status = "strength"
            strengths.append(performance.topic)
        elif performance.total_answers and accuracy < 70:
            status = "weakness"
            weaknesses.append(performance.topic)
        else:
            status = "developing"
        age_days = max(0, (now - performance.updated_at).days)
        forgetting_risk = min(
            100,
            round(
                (100 - accuracy) * 0.55
                + min(age_days, 30) * 1.2
                + max(0, 2 - performance.attempts) * 15
            ),
        )
        if forgetting_risk >= 45:
            revision.append({
                "topic": performance.topic,
                "risk": forgetting_risk,
                "reason": (
                    f"{age_days} days since the latest recorded attempt"
                    if age_days
                    else "The topic has limited measured practice"
                ),
            })
        topic_profile.append({
            "topic": performance.topic,
            "accuracy": accuracy,
            "attempts": performance.attempts,
            "status": status,
            "forgetting_risk": forgetting_risk,
        })

    current_streak, longest_streak = user_streak(db, user.id)
    activity = db.scalars(select(models.DailyActivity).where(
        models.DailyActivity.user_id == user.id
    ).order_by(models.DailyActivity.activity_date.desc()).limit(7)).all()
    average_minutes = round(
        sum(row.minutes_studied for row in activity) / len(activity)
        if activity else 0
    )
    consistency = min(100, round(
        (sum(row.minutes_studied > 0 for row in activity) / 7) * 70
        + min(current_streak, 7) / 7 * 30
    ))
    mistakes = db.scalars(select(models.LearningMistake).where(
        models.LearningMistake.user_id == user.id
    ).order_by(models.LearningMistake.created_at.desc()).limit(10)).all()
    misconceptions = [{
        "prompt": mistake.prompt,
        "score": mistake.score,
        "missing_terms": json.loads(mistake.missing_terms_json),
    } for mistake in mistakes]

    revision.sort(key=lambda item: item["risk"], reverse=True)
    recommendations = []
    if weaknesses:
        recommendations.append({
            "type": "revision",
            "title": f"Prioritize {weaknesses[0]}",
            "reason": f"{weaknesses[0]} has the clearest measured weakness.",
        })
    if revision:
        recommendations.append({
            "type": "revision",
            "title": f"Review {revision[0]['topic']} soon",
            "reason": revision[0]["reason"],
        })
    if average_minutes < settings.daily_study_target:
        recommendations.append({
            "type": "learning_style",
            "title": "Use shorter focused sessions",
            "reason": f"Recent average study time is {average_minutes} minutes versus a {settings.daily_study_target}-minute goal.",
        })
    if not recommendations:
        recommendations.append({
            "type": "revision",
            "title": "Maintain your learning momentum",
            "reason": "No critical weak topic or high forgetting risk is measured yet.",
        })

    dna = {
        "learner_level": settings.learner_level,
        "preferred_language": settings.language,
        "primary_subject": settings.primary_subject,
        "learning_goal": settings.learning_goal,
        "consistency_score": consistency,
        "average_daily_minutes": average_minutes,
        "current_streak": current_streak,
        "longest_streak": longest_streak,
    }
    bridges = [
        {
            "from": topic["topic"],
            "to": weaknesses[0] if weaknesses else "Core revision",
            "reason": (
                f"Connect {topic['topic']} with the learner's measured revision need."
                if weaknesses else "Use this topic as a bridge to broader concept recall."
            ),
        }
        for topic in topic_profile[:3]
    ]
    return {
        "dna": dna,
        "strengths": strengths,
        "weaknesses": weaknesses,
        "topics": topic_profile,
        "revision_radar": revision,
        "misconceptions": misconceptions,
        "recommendations": recommendations,
        "concept_bridges": bridges,
    }


@router.post("/api/twin/feedback", status_code=201)
def record_learning_twin_feedback(
    payload: LearningTwinFeedbackCreate,
    user: models.User = Depends(current_user),
    db: Session = Depends(get_db),
):
    feedback = models.LearningTwinFeedback(
        user_id=user.id,
        recommendation_type=payload.recommendation_type,
        recommendation_value=payload.recommendation_value,
        corrected=payload.corrected,
        note=payload.note.strip(),
    )
    db.add(feedback)
    db.commit()
    db.refresh(feedback)
    return {
        "feedback": {
            "id": feedback.id,
            "recommendation_type": feedback.recommendation_type,
            "recommendation_value": feedback.recommendation_value,
            "corrected": feedback.corrected,
            "note": feedback.note,
        }
    }


@router.post("/api/learning/assessments", status_code=201)
def record_comprehension_assessment(
    payload: ComprehensionAssessmentRequest,
    user: models.User = Depends(current_user),
    db: Session = Depends(get_db),
):
    quiz = db.scalar(select(models.Quiz).where(
        models.Quiz.id == payload.quiz_id,
        models.Quiz.user_id == user.id,
        models.Quiz.submitted_at.is_not(None),
    ))
    if not quiz:
        raise HTTPException(status_code=404, detail="Submitted quiz not found.")
    if payload.document_id:
        document = db.scalar(select(models.Document).where(
            models.Document.id == payload.document_id,
            models.Document.user_id == user.id,
        ))
        if not document:
            raise HTTPException(status_code=404, detail="Document not found.")
    existing = db.scalar(select(models.ComprehensionAssessment).where(
        models.ComprehensionAssessment.user_id == user.id,
        models.ComprehensionAssessment.quiz_id == payload.quiz_id,
        models.ComprehensionAssessment.stage == payload.stage,
    ))
    if existing:
        raise HTTPException(status_code=409, detail=f"This quiz is already recorded as a {payload.stage} assessment.")
    percentage = round((quiz.score or 0) / quiz.total_questions * 100) if quiz.total_questions else 0
    assessment = models.ComprehensionAssessment(
        user_id=user.id,
        document_id=payload.document_id,
        topic=payload.topic.strip(),
        stage=payload.stage,
        quiz_id=quiz.id,
        score=quiz.score or 0,
        total_questions=quiz.total_questions,
        percentage=percentage,
    )
    db.add(assessment)
    db.commit()
    db.refresh(assessment)
    return comprehension_assessment_response(assessment)


def comprehension_assessment_response(assessment: models.ComprehensionAssessment) -> dict:
    return {
        "id": assessment.id,
        "document_id": assessment.document_id,
        "topic": assessment.topic,
        "stage": assessment.stage,
        "quiz_id": assessment.quiz_id,
        "score": assessment.score,
        "total_questions": assessment.total_questions,
        "percentage": assessment.percentage,
        "created_at": assessment.created_at.isoformat(),
    }


@router.get("/api/learning/assessments")
def list_comprehension_assessments(user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    assessments = db.scalars(
        select(models.ComprehensionAssessment)
        .where(models.ComprehensionAssessment.user_id == user.id)
        .order_by(models.ComprehensionAssessment.created_at.desc())
    ).all()
    rows = [comprehension_assessment_response(item) for item in assessments]
    paired = []
    by_topic = {}
    for row in rows:
        by_topic.setdefault(row["topic"], {})[row["stage"]] = row
    for topic, stages in by_topic.items():
        if "pre" in stages and "post" in stages:
            improvement = round(stages["post"]["percentage"] - stages["pre"]["percentage"], 2)
            paired.append({
                "topic": topic,
                "pre_percentage": stages["pre"]["percentage"],
                "post_percentage": stages["post"]["percentage"],
                "improvement_percentage_points": improvement,
                "document_id": stages["pre"]["document_id"] or stages["post"]["document_id"],
                "pre_quiz_id": stages["pre"]["quiz_id"],
                "post_quiz_id": stages["post"]["quiz_id"],
                "improved": improvement > 0,
            })
    return {"assessments": rows, "paired_improvements": paired}


def daily_challenge(today: date) -> dict:
    return {
        "id": f"{today.isoformat()}-complete-study-task",
        "description": "Complete one study task today.",
    }


@router.get("/api/motivation/daily")
def motivation_daily(user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    today = date.today()
    digest = hashlib.sha256(f"quote:{user.id}:{today.isoformat()}".encode()).digest()
    quote, explanation = _QUOTES[digest[0] % len(_QUOTES)]
    challenge = daily_challenge(today)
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
    challenge = daily_challenge(date.today())
    if payload.challenge_id != challenge["id"]:
        raise HTTPException(status_code=404, detail="Today's challenge was not found.")
    if not completed_study_task_today(db, user.id):
        raise HTTPException(status_code=409, detail="Complete a study task before claiming today's challenge.")
    awarded = award_daily_challenge_xp(db, user.id)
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


@router.get("/api/security/sessions")
def security_sessions(
    request: Request,
    user: models.User = Depends(current_user),
    db: Session = Depends(get_db),
):
    now = models.utcnow()
    sessions = db.scalars(select(models.UserSession).where(
        models.UserSession.user_id == user.id,
        models.UserSession.expires_at > now,
    ).order_by(models.UserSession.created_at.desc())).all()
    current_token = request.cookies.get("qurio_session")
    current_hash = sha256(current_token) if current_token else ""
    return {"sessions": [{
        "id": session.id,
        "created_at": session.created_at.isoformat(),
        "last_seen_at": session.last_seen_at.isoformat(),
        "expires_at": session.expires_at.isoformat(),
        "current": hmac.compare_digest(session.id, current_hash),
    } for session in sessions]}


@router.delete("/api/security/sessions/{session_id}")
def revoke_security_session(
    session_id: str,
    user: models.User = Depends(current_user),
    db: Session = Depends(get_db),
):
    session = db.scalar(select(models.UserSession).where(
        models.UserSession.id == session_id,
        models.UserSession.user_id == user.id,
    ))
    if not session:
        raise HTTPException(status_code=404, detail="Session not found.")
    db.delete(session)
    db.commit()
    return {"message": "Session revoked"}
