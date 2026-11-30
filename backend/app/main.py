from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from . import models
from .config import FRONTEND_ORIGIN, UPLOAD_DIR
from .database import Base, SessionLocal, engine
from .routes import account, agents, auth, documents, games, notes, planner, quizzes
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
    allow_origins=[FRONTEND_ORIGIN],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-CSRF-Token"],
)


@app.on_event("startup")
def initialize_database():
    Base.metadata.create_all(bind=engine)
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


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
