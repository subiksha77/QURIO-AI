import json
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models
from ..database import get_db
from ..dependencies import current_user
from ..schemas import (
    CareerProfileCreate,
    CodingAttemptCreate,
    ExamChapterUpdate,
    ExamPlanCreate,
)
from ..services import _key_terms, award_xp

router = APIRouter(tags=["stage4"])


def public_exam_plan(plan: models.ExamPlan) -> dict:
    return {
        "id": plan.id,
        "title": plan.title,
        "subject": plan.subject,
        "exam_date": plan.exam_date.isoformat() if plan.exam_date else None,
        "readiness": plan.readiness,
        "status": plan.status,
        "chapters": [{
            "id": chapter.id,
            "title": chapter.title,
            "completed": chapter.completed,
            "practice_score": chapter.practice_score,
            "order_index": chapter.order_index,
        } for chapter in sorted(plan.chapters, key=lambda item: item.order_index)],
    }


@router.get("/api/exams")
def list_exam_plans(user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    plans = db.scalars(select(models.ExamPlan).where(
        models.ExamPlan.user_id == user.id
    ).order_by(models.ExamPlan.created_at.desc())).all()
    return {"exams": [public_exam_plan(plan) for plan in plans]}


@router.post("/api/exams", status_code=201)
def create_exam_plan(
    payload: ExamPlanCreate,
    user: models.User = Depends(current_user),
    db: Session = Depends(get_db),
):
    document = None
    if payload.document_id:
        document = db.scalar(select(models.Document).where(
            models.Document.id == payload.document_id,
            models.Document.user_id == user.id,
        ))
        if not document:
            raise HTTPException(status_code=404, detail="Document not found.")
    plan = models.ExamPlan(
        user_id=user.id,
        document_id=document.id if document else None,
        title=payload.title.strip(),
        subject=payload.subject.strip(),
        exam_date=payload.exam_date,
    )
    db.add(plan)
    db.flush()
    terms = _key_terms(document.extracted_text, 5) if document else []
    chapter_names = [
        "Understand the syllabus",
        "Learn core concepts",
        "Practice chapter questions",
        "Attempt a timed mock",
        "Final revision",
    ]
    if terms:
        chapter_names[1] = f"Study: {', '.join(term.title() for term in terms[:3])}"
    for index, name in enumerate(chapter_names):
        db.add(models.ExamChapter(
            exam_id=plan.id,
            title=name,
            order_index=index,
        ))
    db.commit()
    db.refresh(plan)
    return {"exam": public_exam_plan(plan)}


@router.put("/api/exams/{exam_id}/chapters/{chapter_id}")
def update_exam_chapter(
    exam_id: str,
    chapter_id: str,
    payload: ExamChapterUpdate,
    user: models.User = Depends(current_user),
    db: Session = Depends(get_db),
):
    plan = db.scalar(select(models.ExamPlan).where(
        models.ExamPlan.id == exam_id,
        models.ExamPlan.user_id == user.id,
    ))
    if not plan:
        raise HTTPException(status_code=404, detail="Exam plan not found.")
    chapter = db.scalar(select(models.ExamChapter).where(
        models.ExamChapter.id == chapter_id,
        models.ExamChapter.exam_id == plan.id,
    ))
    if not chapter:
        raise HTTPException(status_code=404, detail="Exam chapter not found.")
    chapter.completed = payload.completed
    chapter.practice_score = payload.practice_score
    chapters = list(plan.chapters)
    completed = sum(1 for item in chapters if item.completed)
    average = sum(item.practice_score for item in chapters) / len(chapters) if chapters else 0
    plan.readiness = min(100, round(completed * 70 / len(chapters) + average * 30 / 100)) if chapters else 0
    if plan.readiness >= 100:
        plan.status = "ready"
    elif payload.completed:
        plan.status = "active"
    db.commit()
    return {"exam": public_exam_plan(plan)}


@router.get("/api/coding/challenges")
def coding_challenges():
    return {"challenges": [
        {"id": "python-sum", "language": "python", "title": "Sum an array", "difficulty": "easy",
         "prompt": "Write a function sum_numbers(numbers) that returns the sum of a list of integers."},
        {"id": "python-fizzbuzz", "language": "python", "title": "FizzBuzz", "difficulty": "medium",
         "prompt": "Write fizzbuzz(n) that returns Fizz for multiples of 3, Buzz for multiples of 5, and FizzBuzz for both."},
        {"id": "javascript-unique", "language": "javascript", "title": "Remove duplicates", "difficulty": "medium",
         "prompt": "Write uniqueValues(values) that returns an array containing each value once."},
    ]}


@router.post("/api/coding/attempts", status_code=201)
def submit_coding_attempt(
    payload: CodingAttemptCreate,
    user: models.User = Depends(current_user),
    db: Session = Depends(get_db),
):
    code = payload.code.strip()
    lines = [line.strip() for line in code.splitlines() if line.strip()]
    checks = {
        "balanced_braces": code.count("{") == code.count("}"),
        "balanced_brackets": code.count("[") == code.count("]"),
        "balanced_parentheses": code.count("(") == code.count(")"),
        "has_meaningful_code": len(lines) >= 2,
    }
    score = round(sum(checks.values()) * 100 / len(checks))
    feedback_items = []
    if not checks["balanced_braces"]:
        feedback_items.append("Check curly braces.")
    if not checks["balanced_brackets"]:
        feedback_items.append("Check square brackets.")
    if not checks["balanced_parentheses"]:
        feedback_items.append("Check parentheses.")
    if not checks["has_meaningful_code"]:
        feedback_items.append("Add a complete implementation and meaningful comments.")
    if score == 100:
        feedback_items.append("Basic syntax structure looks complete. Test edge cases and expected outputs separately.")
    attempt = models.CodingAttempt(
        user_id=user.id,
        language=payload.language,
        title=payload.title.strip(),
        prompt=payload.prompt.strip(),
        code=code,
        feedback=" ".join(feedback_items) or "Good submission.",
        score=score,
    )
    db.add(attempt)
    award_xp(db, user.id, f"coding-attempt:{attempt.id}", "coding_attempt", 5)
    db.commit()
    db.refresh(attempt)
    return {
        "attempt": {
            "id": attempt.id,
            "language": attempt.language,
            "title": attempt.title,
            "score": attempt.score,
            "feedback": attempt.feedback,
        }
    }


@router.get("/api/coding/attempts")
def list_coding_attempts(user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    attempts = db.scalars(select(models.CodingAttempt).where(
        models.CodingAttempt.user_id == user.id
    ).order_by(models.CodingAttempt.created_at.desc())).all()
    return {"attempts": [{
        "id": attempt.id,
        "language": attempt.language,
        "title": attempt.title,
        "score": attempt.score,
        "feedback": attempt.feedback,
        "created_at": attempt.created_at.isoformat(),
    } for attempt in attempts]}


@router.get("/api/career/profile")
def get_career_profile(user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    profile = db.scalar(select(models.CareerProfile).where(models.CareerProfile.user_id == user.id))
    if not profile:
        return {"profile": None}
    return {"profile": {
        "target_role": profile.target_role,
        "interests": json.loads(profile.interests_json),
        "skills": json.loads(profile.skills_json),
        "roadmap": json.loads(profile.roadmap_json),
    }}


@router.put("/api/career/profile")
def save_career_profile(
    payload: CareerProfileCreate,
    user: models.User = Depends(current_user),
    db: Session = Depends(get_db),
):
    profile = db.scalar(select(models.CareerProfile).where(models.CareerProfile.user_id == user.id))
    if not profile:
        profile = models.CareerProfile(user_id=user.id, target_role=payload.target_role.strip())
        db.add(profile)
    profile.target_role = payload.target_role.strip()
    interests = [item.strip() for item in payload.interests if item.strip()]
    skills = [item.strip() for item in payload.skills if item.strip()]
    roadmap = [
        {"title": "Assess and strengthen fundamentals", "status": "active"},
        {"title": f"Build a portfolio project for {profile.target_role}", "status": "upcoming"},
        {"title": "Practice technical and behavioral interviews", "status": "upcoming"},
        {"title": "Apply and track placement opportunities", "status": "upcoming"},
    ]
    profile.interests_json = json.dumps(interests)
    profile.skills_json = json.dumps(skills)
    profile.roadmap_json = json.dumps(roadmap)
    db.commit()
    return {"profile": {
        "target_role": profile.target_role,
        "interests": interests,
        "skills": skills,
        "roadmap": roadmap,
    }}
