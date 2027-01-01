import json
import re
import urllib.error
import urllib.request
from collections import Counter
from datetime import date, datetime, time, timedelta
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
    if config.LLM_PROVIDER == "bedrock":
        if not config.LLM_MODEL:
            raise HTTPException(status_code=503, detail="AI generation is unavailable until a Bedrock model is configured.")
        return _call_bedrock(messages, json_mode=json_mode)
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


def _call_bedrock(messages: list[dict[str, str]], *, json_mode: bool) -> str:
    try:
        import boto3
        from botocore.exceptions import BotoCoreError, ClientError
    except ImportError as error:
        raise HTTPException(status_code=503, detail="Bedrock support requires the boto3 package.") from error

    system_messages = [message["content"] for message in messages if message["role"] == "system"]
    if json_mode:
        system_messages.append("Return only a valid JSON object, without markdown fences.")
    conversation = [
        {"role": message["role"], "content": [{"text": message["content"]}]}
        for message in messages if message["role"] in {"user", "assistant"}
    ]
    try:
        response = boto3.client("bedrock-runtime", region_name=config.AWS_REGION).converse(
            modelId=config.LLM_MODEL,
            messages=conversation,
            system=[{"text": content} for content in system_messages],
            inferenceConfig={"temperature": 0.3},
        )
    except (BotoCoreError, ClientError) as error:
        raise HTTPException(status_code=502, detail="The configured Amazon Bedrock model could not complete the request.") from error
    try:
        content = response["output"]["message"]["content"]
        text = "".join(block["text"] for block in content if isinstance(block.get("text"), str))
    except (KeyError, IndexError, TypeError, AttributeError) as error:
        raise HTTPException(status_code=502, detail="Amazon Bedrock returned an invalid response.") from error
    if not text.strip():
        raise HTTPException(status_code=502, detail="Amazon Bedrock returned an empty response.")
    return text.strip()


def retrieve_chunks(db: Session, user_id: str, document_id: str | None, question: str, limit: int = 5):
    """
    Keyword-overlap lexical retrieval.

    Ownership is enforced: only chunks belonging to the requesting user's
    documents are returned.  If document_id is set, retrieval is restricted to
    that single document.

    Deduplication: overlapping chunks (chunks whose normalised content is a
    subset of a higher-ranked neighbour) are skipped so the context window is
    not filled with near-duplicate text.
    """
    query = select(models.DocumentChunk, models.Document).join(
        models.Document, models.Document.id == models.DocumentChunk.document_id
    ).where(models.Document.user_id == user_id)
    if document_id:
        query = query.where(models.Document.id == document_id)
    rows = db.execute(query).all()
    if not rows:
        return []

    terms = {
        term
        for term in re.findall(r"[^\W\d_]{2,}|[a-zA-Z0-9]{3,}", question.lower(), re.UNICODE)
    }

    ranked = []
    for chunk, document in rows:
        content_terms = set(
            re.findall(r"[^\W\d_]{2,}|[a-zA-Z0-9]{3,}", chunk.content.lower(), re.UNICODE)
        )
        overlap = len(terms & content_terms)
        ranked.append((
            overlap,
            chunk.ordinal,
            chunk.content,
            document.filename,
            chunk.page_number,
            chunk.section,
        ))

    ranked.sort(key=lambda item: (-item[0], item[1]))

    # Deduplicate: skip a chunk if its normalised content is substantially
    # covered by an already-selected higher-ranked chunk.
    selected: list[dict] = []
    seen_content: list[str] = []
    for overlap_score, _, content, filename, page_number, section in ranked:
        if len(selected) >= limit:
            break
        normalised = re.sub(r"\s+", " ", content.lower()).strip()
        # Skip if 80% of this chunk's terms appear in an already-selected chunk
        duplicate = False
        for seen in seen_content:
            common = len(set(normalised.split()) & set(seen.split()))
            if common / max(len(set(normalised.split())), 1) >= 0.80:
                duplicate = True
                break
        if not duplicate:
            selected.append({
                "content": content,
                "filename": filename,
                "page_number": page_number,
                "section": section,
                "retrieval_type": "lexical",
            })
            seen_content.append(normalised)

    return selected


_STOPWORDS = {
    "about", "after", "also", "and", "are", "because", "been", "before", "being",
    "but", "can", "could", "does", "from", "have", "how", "into", "its", "may",
    "more", "most", "not", "only", "than", "that", "the", "their", "then", "there",
    "these", "they", "this", "those", "through", "under", "using", "was", "were",
    "what", "when", "where", "which", "while", "with", "would",
}


def _sentences(text: str) -> list[str]:
    clean = re.sub(r"\s+", " ", text).strip()
    pieces = re.split(r"(?<=[.!?])\s+|\n+", clean)
    return [piece.strip(" \t-•") for piece in pieces if len(piece.strip(" \t-•")) >= 20]


def _key_terms(text: str, limit: int = 12) -> list[str]:
    words = re.findall(r"[A-Za-z][A-Za-z0-9'-]{3,}", text)
    counts = Counter(word.lower() for word in words if word.lower() not in _STOPWORDS)
    by_frequency = sorted(counts, key=lambda word: (-counts[word], word))
    return by_frequency[:limit]


def local_document_summary(text: str, *, language: str = "en", learner_level: str = "intermediate") -> str:
    sentences = _sentences(text)
    if not sentences:
        sentences = [text.strip()]
    terms = _key_terms(text, 10)
    selected = sentences[:5]
    if learner_level == "beginner":
        intro = "This document is explained below in simple terms."
    elif learner_level == "advanced":
        intro = "The following analysis identifies the document's central claims and supporting ideas."
    else:
        intro = "Here is a clear summary of the document."
    headings = {
        "en": ("Document summary", "Key terms", "Main source statements"),
        "ta": ("ஆவணச் சுருக்கம்", "முக்கிய சொற்கள்", "முக்கிய ஆதார விவரங்கள்"),
        "hi": ("दस्तावेज़ सारांश", "मुख्य शब्द", "मुख्य स्रोत विवरण"),
    }[language]
    term_line = ", ".join(terms) if terms else "Not enough repeated terms were found."
    lines = [
        f"## {headings[0]}",
        intro,
        f"**{headings[1]}:** {term_line}",
        f"### {headings[2]}",
    ]
    lines.extend(f"- {sentence}" for sentence in selected)
    return "\n".join(lines)


def local_chat_answer(
    text: str,
    question: str,
    *,
    language: str = "en",
    learner_level: str = "intermediate",
    weak_topics: list[str] | None = None,
) -> str:
    clean_question = question.lower().strip()
    sentences = _sentences(text)
    if not sentences:
        if not text.strip():
            return "No document is selected. Ask a study question or upload a document so I can ground the answer in source text."
        sentences = [text.strip()]

    if any(word in clean_question for word in ("summar", "key idea", "main point", "overview")):
        return local_document_summary(text, language=language, learner_level=learner_level)

    question_terms = set(re.findall(r"[A-Za-z][A-Za-z0-9'-]{3,}", clean_question))
    question_terms -= _STOPWORDS

    def relevance(sentence: str) -> int:
        sentence_terms = set(re.findall(r"[A-Za-z][A-Za-z0-9'-]{3,}", sentence.lower()))
        return len(question_terms & sentence_terms)

    ranked = sorted(sentences, key=relevance, reverse=True)
    matches = [sentence for sentence in ranked if relevance(sentence) > 0][:4]
    if not matches:
        matches = ranked[:3]

    prefixes = {
        "en": "Based only on the selected document:",
        "ta": "தேர்ந்தெடுக்கப்பட்ட ஆவணத்தின் அடிப்படையில்:",
        "hi": "केवल चयनित दस्तावेज़ के आधार पर:",
    }
    label = prefixes[language]
    if learner_level == "beginner":
        guidance = "In simple terms, "
    elif learner_level == "advanced":
        guidance = "The evidence indicates "
    else:
        guidance = "The document indicates "
    weak_line = ""
    if weak_topics:
        weak_line = "\n\nRevision focus: " + ", ".join(weak_topics)
    return f"{label}\n\n{guidance}" + " ".join(matches) + weak_line


def local_structured_notes(text: str, *, language: str = "en", learner_level: str = "intermediate") -> str:
    summary = local_document_summary(text, language=language, learner_level=learner_level)
    terms = _key_terms(text, 10)
    sentences = _sentences(text)
    if learner_level == "beginner":
        detail = "Read each key concept slowly and explain it in your own words."
    elif learner_level == "advanced":
        detail = "Study the relationships, mechanisms, exceptions, and limitations described below."
    else:
        detail = "Connect each key concept to one supporting statement from the source."
    sections = {
        "en": ["Summary", "Key Concepts", "Definitions", "Main Points", "Formulas and Equations",
               "Examples", "Revision Notes"],
        "ta": ["சுருக்கம்", "முக்கிய கருத்துகள்", "வரையறைகள்", "முக்கிய குறிப்புகள்", "சூத்திரங்கள் மற்றும் சமன்பாடுகள்",
               "எடுத்துக்காட்டுகள்", "திருத்தக்கூடிய குறிப்புகள்"],
        "hi": ["सारांश", "मुख्य अवधारणाएँ", "परिभाषाएँ", "मुख्य बिंदु",
               "सूत्र और समीकरण", "उदाहरण", "पुनरावृत्ति नोट्स"],
    }[language]
    return "\n\n".join([
        f"# {sections[0]}",
        summary,
        f"# {sections[1]}",
        "\n".join(f"- {term}" for term in terms[:8]) or "- No clear key concepts found.",
        f"# {sections[2]}",
        "\n".join(f"- **{term}:** Defined and discussed in the source." for term in terms[:5]) or "- None",
        f"# {sections[3]}",
        "\n".join(f"- {sentence}" for sentence in sentences[:8]) or "- None",
        f"# {sections[4]}",
        "- None",
        f"# {sections[5]}",
        "\n".join(f"- {sentence}" for sentence in sentences[:3]) or "- None",
        f"# {sections[6]}",
        detail,
    ])


def local_quiz_items(text: str, question_count: int, *, topic: str = "General") -> list[dict]:
    sentences = _sentences(text)
    terms = _key_terms(text, max(question_count * 2, 12))
    items: list[dict] = []
    for index in range(question_count):
        sentence = sentences[index % len(sentences)] if sentences else f"The document discusses {topic}."
        key = terms[index % len(terms)] if terms else topic
        options = [
            sentence,
            f"The document does not support a claim about {key}.",
            f"The source states that {key} is unrelated to the main topic.",
            f"{key.capitalize()} is described as false by the source.",
        ]
        correct_index = 0
        items.append({
            "question": f"According to the source, which statement is supported?",
            "question_type": "multiple_choice",
            "options": options,
            "correct_index": correct_index,
            "explanation": f"Source evidence: {sentence}",
        })
    return items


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


def completed_study_task_today(db: Session, user_id: str, today: date | None = None) -> bool:
    study_date = today or date.today()
    start = datetime.combine(study_date, time.min)
    end = start + timedelta(days=1)
    return db.scalar(select(models.Task.id).where(
        models.Task.user_id == user_id,
        models.Task.completed.is_(True),
        models.Task.completed_at >= start,
        models.Task.completed_at < end,
    )) is not None


def award_daily_challenge_xp(db: Session, user_id: str, today: date | None = None) -> int:
    study_date = today or date.today()
    if not completed_study_task_today(db, user_id, study_date):
        return 0
    challenge_id = f"{study_date.isoformat()}-complete-study-task"
    return award_xp(db, user_id, f"challenge-complete:{challenge_id}", "daily_challenge", 10)


def award_xp(db: Session, user_id: str, event_key: str, reason: str, amount: int) -> int:
    if amount <= 0 or db.scalar(select(models.XPEvent.id).where(
        models.XPEvent.user_id == user_id,
        models.XPEvent.event_key == event_key,
    )):
        return 0
    try:
        with db.begin_nested():
            db.add(models.XPEvent(user_id=user_id, event_key=event_key, reason=reason, amount=amount))
            db.flush()
    except IntegrityError:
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
