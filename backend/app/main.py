from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from . import models
from .config import FRONTEND_ORIGINS, UPLOAD_DIR
from .database import Base, SessionLocal, engine
from .routes import account, agents, auth, documents, games, learning, notes, planner, quizzes, stage4, stage5, platform
from .security import verify_csrf_request

app = FastAPI(title="QURIO AI API", version="1.0.0")


@app.middleware("http")
async def csrf_middleware(request: Request, call_next):
    if request.method not in {"GET", "HEAD", "OPTIONS"} and request.url.path != "/api/health":
        db = SessionLocal()
        try:
            verify_csrf_request(request, db)
        except HTTPException as error:
            return JSONResponse(
                status_code=error.status_code,
                content={"detail": error.detail},
                headers=error.headers,
            )
        finally:
            db.close()
    return await call_next(request)


app.add_middleware(
    CORSMiddleware,
    allow_origins=FRONTEND_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-CSRF-Token"],
)


@app.on_event("startup")
def initialize_database():
    Base.metadata.create_all(bind=engine)
    _ensure_sqlite_ghci_columns()
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


def _ensure_sqlite_ghci_columns():
    if not str(engine.url).startswith("sqlite"):
        return
    migrations = {
        "users": {
            "role": "VARCHAR(20) NOT NULL DEFAULT 'student'",
        },
        "user_settings": {
            "language": "VARCHAR(2) NOT NULL DEFAULT 'en'",
            "learner_level": "VARCHAR(20) NOT NULL DEFAULT 'intermediate'",
            "text_size": "VARCHAR(5) NOT NULL DEFAULT '16px'",
            "high_contrast": "BOOLEAN NOT NULL DEFAULT 0",
            "low_bandwidth": "BOOLEAN NOT NULL DEFAULT 0",
            "primary_subject": "VARCHAR(80) NOT NULL DEFAULT 'General'",
            "learning_goal": "VARCHAR(255) NOT NULL DEFAULT 'Build a consistent study habit'",
            "onboarding_completed": "BOOLEAN NOT NULL DEFAULT 0",
        },
        "quizzes": {
            "topic": "VARCHAR(120) NOT NULL DEFAULT 'General'",
            "language": "VARCHAR(2) NOT NULL DEFAULT 'en'",
        },
        "document_chunks": {
            "page_number": "INTEGER",
            "section": "VARCHAR(255)",
        },
        "quiz_questions": {
            "question_type": "VARCHAR(20) NOT NULL DEFAULT 'multiple_choice'",
            "correct_text": "TEXT",
        },
        "topic_performance": {
            "attempts": "INTEGER NOT NULL DEFAULT 0",
            "correct_answers": "INTEGER NOT NULL DEFAULT 0",
            "total_answers": "INTEGER NOT NULL DEFAULT 0",
        },
        "comprehension_assessments": {
            "document_id": "VARCHAR(36) REFERENCES documents(id) ON DELETE SET NULL",
        },
    }
    with engine.begin() as connection:
        for table_name, columns in migrations.items():
            existing = {row[1] for row in connection.exec_driver_sql(f"PRAGMA table_info({table_name})")}
            for column_name, definition in columns.items():
                if column_name not in existing:
                    connection.exec_driver_sql(
                        f"ALTER TABLE {table_name} ADD COLUMN {column_name} {definition}"
                    )


@app.get("/api/health")
def health():
    return {"status": "ok"}


app.include_router(auth.router)
app.include_router(documents.router)
app.include_router(agents.router)
app.include_router(notes.router)
app.include_router(planner.router)
app.include_router(quizzes.router)
app.include_router(games.router)
app.include_router(account.router)
app.include_router(learning.router)
app.include_router(stage4.router)
app.include_router(stage5.router)
app.include_router(platform.router)
