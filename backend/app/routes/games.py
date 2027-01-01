import json
import secrets
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models
from ..database import get_db
from ..dependencies import current_user
from ..schemas import GameSessionCreate
from ..security import check_rate_limit
from ..services import award_xp, touch_activity

router = APIRouter(prefix="/api/games", tags=["games"])


@router.get("", dependencies=[Depends(current_user)])
def list_games():
    return {"games": [
        "quick", "scramble", "number", "memory", "focus",
        "sequence", "category", "sorting",
    ]}


@router.post("/sessions", status_code=201)
def create_game_session(payload: GameSessionCreate, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    game_session = models.GameSession(user_id=user.id, game_type=payload.game_type)
    rng = secrets.SystemRandom()
    public = {}
    challenge = {}
    if payload.game_type == "quick":
        questions = [
            ("What is 7 + 5?", ["10", "11", "12", "13"], 2),
            ("What is 9 x 3?", ["27", "26", "30", "24"], 0),
            ("Which is a prime number?", ["21", "29", "33", "39"], 1),
            ("What is 20 / 4?", ["4", "5", "6", "8"], 1),
            ("What is 6 - 2?", ["2", "3", "4", "8"], 2),
        ]
        challenge["answers"] = [answer for _, _, answer in questions]
        public["questions"] = [{"question": question, "options": options} for question, options, _ in questions]
    elif payload.game_type == "scramble":
        selected = rng.sample([("planet", "Worlds orbit stars"), ("algebra", "A branch of mathematics"), ("memory", "The ability to recall"), ("science", "A method of inquiry"), ("energy", "Ability to do work")], 5)
        puzzles = []
        answers = []
        for word, hint in selected:
            letters = list(word)
            rng.shuffle(letters)
            while "".join(letters) == word:
                rng.shuffle(letters)
            puzzles.append({"scrambled": "".join(letters), "hint": hint})
            answers.append(word)
        challenge["answers"] = answers
        public["puzzles"] = puzzles
    elif payload.game_type == "number":
        problems = []
        answers = []
        for _ in range(5):
            left, right = rng.randint(2, 20), rng.randint(2, 20)
            operator = rng.choice(["+", "-", "x"])
            answer = left + right if operator == "+" else left - right if operator == "-" else left * right
            problems.append({"question": f"{left} {operator} {right}"})
            answers.append(answer)
        challenge["answers"] = answers
        public["problems"] = problems
    elif payload.game_type == "sequence":
        sequences = [
            ([2, 4, 6, 8], 10, "Add 2"),
            ([3, 6, 12, 24], 48, "Double the previous term"),
            ([1, 4, 9, 16], 25, "Square numbers"),
            ([5, 10, 20, 40], 80, "Double the previous term"),
        ]
        selected = rng.sample(sequences, 4)
        challenge["answers"] = [answer for _, answer, _ in selected]
        public["sequences"] = [
            {"terms": terms, "hint": hint}
            for terms, _, hint in selected
        ]
    elif payload.game_type == "category":
        sets = [
            ("Animals", ["lion", "chair", "eagle", "whale", "table"], [0, 2, 3]),
            ("Metals", ["gold", "plastic", "silver", "wood", "iron"], [0, 2, 4]),
            ("Planets", ["Mars", "Moon", "Venus", "Earth", "Cloud"], [0, 2, 3]),
        ]
        name, items, answers = rng.choice(sets)
        challenge["answers"] = [answers]
        public["category"] = {"name": name, "items": items}
    elif payload.game_type == "sorting":
        values = rng.sample(
            [
                ("Sunrise", ["dawn", "morning", "noon", "night"], ["dawn", "morning", "noon", "night"]),
                ("Small to large", ["1", "3", "7", "9"], ["1", "3", "7", "9"]),
                ("Number size", ["12", "5", "30", "18"], ["5", "12", "18", "30"]),
            ],
            1,
        )[0]
        title, shuffled, answer = values
        rng.shuffle(shuffled)
        challenge["answers"] = [answer]
        public["sorting"] = {"title": title, "items": shuffled}
    elif payload.game_type == "memory":
        deck = list("ABCDEFGH") * 2
        rng.shuffle(deck)
        challenge.update({"deck": deck, "matched": [], "flips": [], "moves": 0})
        public.update({"card_count": len(deck), "pair_count": 8})
    elif payload.game_type == "focus":
        challenge.update({"elapsed_seconds": 0, "running_since": None})
    else:
        challenge["answers"] = []
    game_session.result_json = json.dumps({"challenge": challenge})
    db.add(game_session)
    db.commit()
    db.refresh(game_session)
    return {
        "id": game_session.id,
        "session_id": game_session.id,
        "game_type": game_session.game_type,
        "started_at": game_session.started_at.isoformat(),
        "status": "started",
        "score_validation": "server_verified",
        **public,
    }


@router.post("/sessions/{session_id}/start")
def start_game_session(
    session_id: str,
    user: models.User = Depends(current_user),
    db: Session = Depends(get_db),
):
    game_session = db.scalar(select(models.GameSession).where(
        models.GameSession.id == session_id,
        models.GameSession.user_id == user.id,
    ))
    if not game_session or game_session.submitted_at:
        raise HTTPException(status_code=404, detail="Game session not found.")
    if game_session.game_type != "focus":
        raise HTTPException(status_code=422, detail="Only focus sessions can be started.")
    stored = json.loads(game_session.result_json or "{}")
    challenge = stored.get("challenge", {})
    if not challenge.get("running_since"):
        now = models.utcnow()
        challenge["running_since"] = now.isoformat()
        game_session.result_json = json.dumps({"challenge": challenge})
    else:
        now = datetime.fromisoformat(challenge["running_since"])
    db.commit()
    return {"started_at": now.isoformat()}


@router.post("/sessions/{session_id}/pause")
def pause_focus_session(
    session_id: str,
    user: models.User = Depends(current_user),
    db: Session = Depends(get_db),
):
    game_session = db.scalar(select(models.GameSession).where(
        models.GameSession.id == session_id,
        models.GameSession.user_id == user.id,
        models.GameSession.game_type == "focus",
    ))
    if not game_session or game_session.submitted_at:
        raise HTTPException(status_code=404, detail="Focus session not found.")
    stored = json.loads(game_session.result_json or "{}")
    challenge = stored.get("challenge", {})
    running_since = challenge.get("running_since")
    if not running_since:
        raise HTTPException(status_code=409, detail="The focus session is not running.")
    now = models.utcnow()
    started_at = datetime.fromisoformat(running_since)
    elapsed = max(0, int((now - started_at).total_seconds()))
    challenge["elapsed_seconds"] = int(challenge.get("elapsed_seconds", 0)) + elapsed
    challenge["running_since"] = None
    game_session.result_json = json.dumps({"challenge": challenge})
    db.commit()
    return {"elapsed_seconds": challenge["elapsed_seconds"], "paused_at": now.isoformat()}


@router.post("/sessions/{session_id}/reset")
def reset_focus_session(
    session_id: str,
    user: models.User = Depends(current_user),
    db: Session = Depends(get_db),
):
    game_session = db.scalar(select(models.GameSession).where(
        models.GameSession.id == session_id,
        models.GameSession.user_id == user.id,
        models.GameSession.game_type == "focus",
    ))
    if not game_session or game_session.submitted_at:
        raise HTTPException(status_code=404, detail="Focus session not found.")
    game_session.result_json = json.dumps({
        "challenge": {"elapsed_seconds": 0, "running_since": None},
    })
    db.commit()
    return {"elapsed_seconds": 0, "reset": True}


@router.post("/sessions/{session_id}/flip")
def flip_game_card(
    session_id: str,
    payload: dict,
    user: models.User = Depends(current_user),
    db: Session = Depends(get_db),
):
    game_session = db.scalar(select(models.GameSession).where(
        models.GameSession.id == session_id,
        models.GameSession.user_id == user.id,
        models.GameSession.game_type == "memory",
    ))
    if not game_session:
        raise HTTPException(status_code=404, detail="Memory game session not found.")
    if game_session.submitted_at:
        raise HTTPException(status_code=409, detail="This game session was already completed.")
    stored = json.loads(game_session.result_json or "{}")
    challenge = stored.get("challenge", {})
    deck = challenge.get("deck", [])
    card_index = payload.get("card_index")
    if not isinstance(card_index, int) or card_index < 0 or card_index >= len(deck):
        raise HTTPException(status_code=422, detail="Card selection is invalid.")
    if card_index in challenge["matched"] or card_index in challenge["flips"]:
        raise HTTPException(status_code=409, detail="This card is not available.")
    challenge["flips"].append(card_index)
    response = {"complete": False, "value": deck[card_index]}
    if len(challenge["flips"]) == 2:
        first, second = challenge["flips"]
        challenge["moves"] += 1
        matched = deck[first] == deck[second]
        response.update({
            "match": matched,
            "revealed": [{"index": first, "value": deck[first]}, {"index": second, "value": deck[second]}],
            "moves": challenge["moves"],
        })
        if matched:
            challenge["matched"].extend([first, second])
        challenge["flips"] = []
        if len(challenge["matched"]) == len(deck):
            game_session.score = challenge["moves"]
            game_session.submitted_at = models.utcnow()
            result = {
                "session_id": game_session.id,
                "game_type": "memory",
                "score": challenge["moves"],
                "total": len(deck) // 2,
                "xp_awarded": 20,
                "complete": True,
                "score_validation": "server_verified",
            }
            stored["result"] = result
            game_session.result_json = json.dumps(stored)
            awarded = award_xp(db, user.id, f"game-completed:{game_session.id}", "game_memory", 20)
            result["xp_awarded"] = awarded
            game_session.result_json = json.dumps({"challenge": challenge, "result": result})
            db.commit()
            response.update({"complete": True, "xp_awarded": awarded})
        else:
            stored["challenge"] = challenge
            game_session.result_json = json.dumps(stored)
            db.commit()
    else:
        stored["challenge"] = challenge
        game_session.result_json = json.dumps(stored)
        db.commit()
    return response


@router.post("/sessions/{session_id}/complete")
def complete_game_session(
    session_id: str,
    payload: dict,
    request: Request,
    user: models.User = Depends(current_user),
    db: Session = Depends(get_db),
):
    check_rate_limit(request, "game-complete", 60)
    game_session = db.scalar(select(models.GameSession).where(
        models.GameSession.id == session_id,
        models.GameSession.user_id == user.id,
    ))
    if not game_session:
        raise HTTPException(status_code=404, detail="Game session not found.")
    if game_session.submitted_at:
        raise HTTPException(status_code=409, detail="This game session was already completed.")
    stored = json.loads(game_session.result_json or "{}")
    challenge = stored.get("challenge", {})
    game_type = game_session.game_type
    if game_type == "memory":
        raise HTTPException(status_code=422, detail="Memory sessions complete after every match is confirmed.")
    if game_type == "focus":
        elapsed_actual = max(0, int(challenge.get("elapsed_seconds", 0)))
        running_since = challenge.get("running_since")
        if running_since:
            elapsed_actual += max(0, int((
                models.utcnow() - datetime.fromisoformat(running_since)
            ).total_seconds()))
        if elapsed_actual < 25 * 60:
            raise HTTPException(status_code=422, detail="Complete a full focus session before claiming its reward.")
        challenge["elapsed_seconds"] = elapsed_actual
        challenge["running_since"] = None
        score, reward = 1, 25
    else:
        answers = payload.get("answers")
        correct_answers = challenge.get("answers", [])
        if not isinstance(answers, list) or len(answers) != len(correct_answers):
            raise HTTPException(status_code=422, detail="Submit one answer for every challenge.")
        if game_type == "scramble":
            normalized = [str(answer).strip().lower() for answer in answers]
            correct = [str(answer).lower() for answer in correct_answers]
        elif game_type == "sorting":
            normalized = [
                sorted([str(item).strip().lower() for item in answer])
                if isinstance(answer, list) else []
                for answer in answers
            ]
            correct = [
                sorted([str(item).lower() for item in answer])
                for answer in correct_answers
            ]
        elif game_type == "category":
            try:
                normalized = [
                    sorted(int(index) for index in answer)
                    if isinstance(answer, list) else []
                    for answer in answers
                ]
                correct = [
                    sorted(int(index) for index in answer)
                    for answer in correct_answers
                ]
            except (TypeError, ValueError) as error:
                raise HTTPException(status_code=422, detail="Category answers must contain numeric item indexes.") from error
        else:
            try:
                normalized = [int(answer) for answer in answers]
                correct = correct_answers
            except (TypeError, ValueError) as error:
                raise HTTPException(status_code=422, detail="Answers must be numeric.") from error
        score = sum(answer == expected for answer, expected in zip(normalized, correct))
        reward = score * {
            "quick": 5,
            "scramble": 3,
            "number": 2,
            "sequence": 4,
            "category": 5,
            "sorting": 4,
        }[game_type]
    game_session.score = score
    game_session.submitted_at = models.utcnow()
    awarded = award_xp(db, user.id, f"game-completed:{game_session.id}", f"game_{game_type}", reward) if reward else 0
    if game_type == "focus" and reward:
        touch_activity(db, user.id, minutes_studied=25)
    elif reward:
        touch_activity(db, user.id)
    result = {
        "session_id": game_session.id,
        "game_type": game_type,
        "score": score,
        "total": len(challenge.get("answers", [])) or 1,
        "xp_awarded": awarded,
        "score_validation": "server_verified",
    }
    game_session.result_json = json.dumps({"challenge": challenge, "result": result})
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
            "score_validation": "server_verified",
        } for session in sessions],
        "best_scores": best,
    }
