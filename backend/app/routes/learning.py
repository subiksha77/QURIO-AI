import json
import re
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models
from ..database import get_db
from ..dependencies import current_user
from ..schemas import (
    FlashcardCreate,
    FlashcardDeckCreate,
    FlashcardReview,
    LearningMilestoneUpdate,
    LearningPathCreate,
    MindMapCreate,
)
from ..services import _key_terms, _sentences, award_xp

router = APIRouter(tags=["learning"])


def owned_document(db: Session, user_id: str, document_id: str | None):
    if not document_id:
        return None
    document = db.scalar(select(models.Document).where(
        models.Document.id == document_id,
        models.Document.user_id == user_id,
    ))
    if not document:
        raise HTTPException(status_code=404, detail="Document not found.")
    return document


@router.get("/api/learning/paths")
def list_learning_paths(user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    paths = db.scalars(select(models.LearningPath).where(
        models.LearningPath.user_id == user.id
    ).order_by(models.LearningPath.created_at.desc())).all()
    return {"paths": [{
        "id": path.id,
        "title": path.title,
        "subject": path.subject,
        "goal": path.goal,
        "status": path.status,
        "progress": path.progress,
        "document_id": path.document_id,
        "milestones": [{
            "id": milestone.id,
            "title": milestone.title,
            "description": milestone.description,
            "estimated_minutes": milestone.estimated_minutes,
            "order_index": milestone.order_index,
            "completed": milestone.completed,
        } for milestone in sorted(path.milestones, key=lambda item: item.order_index)],
    } for path in paths]}


@router.post("/api/learning/paths", status_code=201)
def create_learning_path(
    payload: LearningPathCreate,
    user: models.User = Depends(current_user),
    db: Session = Depends(get_db),
):
    document = owned_document(db, user.id, payload.document_id)
    path = models.LearningPath(
        user_id=user.id,
        document_id=document.id if document else None,
        title=payload.title.strip(),
        subject=payload.subject.strip(),
        goal=payload.goal.strip(),
    )
    db.add(path)
    db.flush()
    source = document.extracted_text if document else ""
    terms = _key_terms(source, 6) if source else []
    milestone_titles = [
        ("Understand the foundations", "Learn the core definitions and the purpose of the subject."),
        ("Study the key concepts", "Work through the central ideas and supporting examples."),
        ("Apply with practice", "Complete practice questions and explain solutions in your own words."),
        ("Connect and compare", "Relate concepts, compare approaches, and identify exceptions."),
        ("Review and retrieve", "Use flashcards and a final recall session to strengthen retention."),
    ]
    if terms:
        milestone_titles[1] = (
            f"Master: {', '.join(term.title() for term in terms[:3])}",
            "Study the most important terms and connect each one to evidence from the source.",
        )
    for index, (title, description) in enumerate(milestone_titles):
        db.add(models.LearningMilestone(
            path_id=path.id,
            title=title,
            description=description,
            estimated_minutes=20 + index * 10,
            order_index=index,
        ))
    db.commit()
    db.refresh(path)
    return {"path": {
        "id": path.id,
        "title": path.title,
        "subject": path.subject,
        "goal": path.goal,
        "status": path.status,
        "progress": 0,
        "document_id": path.document_id,
        "milestones": [{
            "id": milestone.id,
            "title": milestone.title,
            "description": milestone.description,
            "estimated_minutes": milestone.estimated_minutes,
            "order_index": milestone.order_index,
            "completed": milestone.completed,
        } for milestone in sorted(path.milestones, key=lambda item: item.order_index)],
    }}


@router.put("/api/learning/paths/{path_id}/milestones/{milestone_id}")
def update_milestone(
    path_id: str,
    milestone_id: str,
    payload: LearningMilestoneUpdate,
    user: models.User = Depends(current_user),
    db: Session = Depends(get_db),
):
    path = db.scalar(select(models.LearningPath).where(
        models.LearningPath.id == path_id,
        models.LearningPath.user_id == user.id,
    ))
    if not path:
        raise HTTPException(status_code=404, detail="Learning path not found.")
    milestone = db.scalar(select(models.LearningMilestone).where(
        models.LearningMilestone.id == milestone_id,
        models.LearningMilestone.path_id == path.id,
    ))
    if not milestone:
        raise HTTPException(status_code=404, detail="Milestone not found.")
    milestone.completed = payload.completed
    milestone.completed_at = models.utcnow() if payload.completed else None
    milestones = list(path.milestones)
    completed = sum(1 for item in milestones if item.completed)
    path.progress = round(completed * 100 / len(milestones)) if milestones else 0
    if path.progress == 100:
        path.status = "completed"
        award_xp(db, user.id, f"learning-path-completed:{path.id}", "learning_path", 30)
    db.commit()
    return {"milestone_id": milestone.id, "completed": milestone.completed, "progress": path.progress, "status": path.status}


@router.get("/api/learning/flashcards/decks")
def list_flashcard_decks(user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    decks = db.scalars(select(models.FlashcardDeck).where(
        models.FlashcardDeck.user_id == user.id
    ).order_by(models.FlashcardDeck.created_at.desc())).all()
    now = models.utcnow()
    return {"decks": [{
        "id": deck.id,
        "title": deck.title,
        "subject": deck.subject,
        "document_id": deck.document_id,
        "card_count": len(deck.cards),
        "due_count": sum(1 for card in deck.cards if card.due_at <= now),
    } for deck in decks]}


@router.post("/api/learning/flashcards/decks", status_code=201)
def create_flashcard_deck(
    payload: FlashcardDeckCreate,
    user: models.User = Depends(current_user),
    db: Session = Depends(get_db),
):
    document = owned_document(db, user.id, payload.document_id)
    deck = models.FlashcardDeck(
        user_id=user.id,
        document_id=document.id if document else None,
        title=payload.title.strip(),
        subject=payload.subject.strip(),
    )
    db.add(deck)
    db.flush()
    source = document.extracted_text if document else ""
    sentences = _sentences(source) if source else []
    terms = _key_terms(source, 12) if source else []
    if sentences:
        for index, sentence in enumerate(sentences[:12]):
            term = terms[index] if index < len(terms) else f"Concept {index + 1}"
            db.add(models.Flashcard(deck_id=deck.id, front=f"What does the source say about {term.title()}?", back=sentence))
    else:
        db.add(models.Flashcard(deck_id=deck.id, front="What is the main learning goal?", back=payload.title))
    db.commit()
    db.refresh(deck)
    return {"deck": {"id": deck.id, "title": deck.title, "subject": deck.subject, "document_id": deck.document_id, "card_count": len(deck.cards), "due_count": len(deck.cards)}}


@router.get("/api/learning/flashcards/decks/{deck_id}/cards")
def get_flashcard_deck(
    deck_id: str,
    user: models.User = Depends(current_user),
    db: Session = Depends(get_db),
):
    deck = db.scalar(select(models.FlashcardDeck).where(
        models.FlashcardDeck.id == deck_id,
        models.FlashcardDeck.user_id == user.id,
    ))
    if not deck:
        raise HTTPException(status_code=404, detail="Flashcard deck not found.")
    now = models.utcnow()
    cards = sorted(
        (card for card in deck.cards if card.due_at <= now),
        key=lambda card: card.due_at,
    )
    if not cards:
        cards = sorted(deck.cards, key=lambda card: card.due_at)
    return {"deck": {"id": deck.id, "title": deck.title, "subject": deck.subject},
            "cards": [{"id": card.id, "front": card.front, "back": card.back,
                       "interval_days": card.interval_days, "repetitions": card.repetitions} for card in cards]}


@router.post("/api/learning/flashcards/decks/{deck_id}/cards", status_code=201)
def add_flashcard(
    deck_id: str,
    payload: FlashcardCreate,
    user: models.User = Depends(current_user),
    db: Session = Depends(get_db),
):
    deck = db.scalar(select(models.FlashcardDeck).where(
        models.FlashcardDeck.id == deck_id,
        models.FlashcardDeck.user_id == user.id,
    ))
    if not deck:
        raise HTTPException(status_code=404, detail="Flashcard deck not found.")
    card = models.Flashcard(deck_id=deck.id, front=payload.front.strip(), back=payload.back.strip())
    db.add(card)
    db.commit()
    db.refresh(card)
    return {"card": {"id": card.id, "front": card.front, "back": card.back}}


@router.post("/api/learning/flashcards/cards/{card_id}/review")
def review_flashcard(
    card_id: str,
    payload: FlashcardReview,
    user: models.User = Depends(current_user),
    db: Session = Depends(get_db),
):
    card = db.scalar(select(models.Flashcard).join(models.FlashcardDeck).where(
        models.Flashcard.id == card_id,
        models.FlashcardDeck.user_id == user.id,
    ))
    if not card:
        raise HTTPException(status_code=404, detail="Flashcard not found.")
    rating = payload.rating
    if rating == "again":
        card.repetitions = 0
        card.interval_days = 1
        card.ease = max(1.3, card.ease - 0.2)
    elif rating == "hard":
        card.repetitions += 1
        card.interval_days = max(1, round(card.interval_days * 1.2))
        card.ease = max(1.3, card.ease - 0.15)
    elif rating == "good":
        card.repetitions += 1
        card.interval_days = max(1, round(card.interval_days * card.ease))
    else:
        card.repetitions += 1
        card.interval_days = max(4, round(card.interval_days * card.ease * 1.3))
        card.ease = min(3.5, card.ease + 0.15)
    card.last_reviewed_at = models.utcnow()
    card.due_at = card.last_reviewed_at + timedelta(days=card.interval_days)
    db.commit()
    return {"card_id": card.id, "interval_days": card.interval_days, "due_at": card.due_at.isoformat()}


@router.get("/api/learning/mindmaps")
def list_mind_maps(user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    maps = db.scalars(select(models.MindMap).where(
        models.MindMap.user_id == user.id
    ).order_by(models.MindMap.created_at.desc())).all()
    return {"mindmaps": [{
        "id": mindmap.id,
        "title": mindmap.title,
        "document_id": mindmap.document_id,
        "content": json.loads(mindmap.content_json),
    } for mindmap in maps]}


@router.post("/api/learning/mindmaps", status_code=201)
def create_mind_map(
    payload: MindMapCreate,
    user: models.User = Depends(current_user),
    db: Session = Depends(get_db),
):
    document = owned_document(db, user.id, payload.document_id)
    terms = _key_terms(document.extracted_text, 8) if document else ["Foundations", "Core concepts", "Practice", "Review"]
    root = {"id": "root", "label": payload.title.strip(), "children": []}
    for index, term in enumerate(terms[:8]):
        root["children"].append({
            "id": f"node-{index}",
            "label": term.title(),
            "children": [{
                "id": f"leaf-{index}-0",
                "label": "Understand",
                "children": [],
            }, {
                "id": f"leaf-{index}-1",
                "label": "Practice",
                "children": [],
            }],
        })
    mindmap = models.MindMap(
        user_id=user.id,
        document_id=document.id if document else None,
        title=payload.title.strip(),
        content_json=json.dumps(root),
    )
    db.add(mindmap)
    db.commit()
    db.refresh(mindmap)
    return {"mindmap": {"id": mindmap.id, "title": mindmap.title, "document_id": mindmap.document_id, "content": root}}
