from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RegisterRequest(StrictModel):
    name: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=8, max_length=128)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        clean = value.strip()
        if len(clean) < 2:
            raise ValueError("Full name must contain at least two characters.")
        return clean

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        clean = value.strip().lower()
        if "@" not in clean or clean.startswith("@") or clean.endswith("@") or "." not in clean.rsplit("@", 1)[-1]:
            raise ValueError("Enter a valid email address.")
        return clean

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        if not any(char.isupper() for char in value) or not any(char.islower() for char in value) or not any(char.isdigit() for char in value):
            raise ValueError("Password must include uppercase, lowercase, and numeric characters.")
        return value


class LoginRequest(StrictModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()


class ForgotPasswordRequest(StrictModel):
    email: str = Field(min_length=3, max_length=320)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()


class ResetPasswordRequest(StrictModel):
    token: str = Field(min_length=32, max_length=256)
    password: str = Field(min_length=8, max_length=128)

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        if not any(char.isupper() for char in value) or not any(char.islower() for char in value) or not any(char.isdigit() for char in value):
            raise ValueError("Password must include uppercase, lowercase, and numeric characters.")
        return value


class ChatMessage(StrictModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=12000)


class ChatRequest(StrictModel):
    message: str = Field(min_length=1, max_length=12000)
    document_id: str | None = None
    conversation_id: str | None = None

    @field_validator("message")
    @classmethod
    def strip_message(cls, value: str) -> str:
        return value.strip()


class TaskCreate(StrictModel):
    title: str = Field(min_length=1, max_length=255)
    description: str = Field(default="", max_length=5000)
    due_date: date | None = None
    priority: Literal["low", "medium", "high"] = "medium"

    @field_validator("title")
    @classmethod
    def strip_title(cls, value: str) -> str:
        return value.strip()


class TaskUpdate(StrictModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=5000)
    due_date: date | None = None
    priority: Literal["low", "medium", "high"] | None = None
    completed: bool | None = None
    status: Literal["pending", "completed"] | None = None

    @model_validator(mode="after")
    def ensure_fields(self):
        if not self.model_fields_set:
            raise ValueError("At least one mutable task field is required.")
        return self


class QuizGenerateRequest(StrictModel):
    document_id: str
    question_count: int = Field(default=5, ge=1, le=20)
    difficulty: Literal["easy", "medium", "hard"] = "medium"


class NoteGenerateRequest(StrictModel):
    document_id: str = Field(min_length=1)


class QuizAnswer(StrictModel):
    question_id: str
    selected_index: int | None = Field(default=None, ge=0, le=30)


class QuizSubmitRequest(StrictModel):
    answers: list[QuizAnswer] = Field(min_length=1, max_length=20)


class GameSessionCreate(StrictModel):
    game_type: Literal["memory", "quick", "scramble", "focus", "number"]


class GameSubmitRequest(StrictModel):
    score: int = Field(ge=0, le=10000)
    idempotency_key: str = Field(min_length=8, max_length=160)
    details: dict[str, Any] = Field(default_factory=dict)


class SettingsUpdate(StrictModel):
    display_name: str | None = Field(default=None, min_length=2, max_length=120)
    theme: Literal["dark", "light"] | None = None
    daily_study_target: int | None = Field(default=None, ge=15, le=480)
    preferred_duration: int | None = Field(default=None, ge=5, le=240)
    difficulty: Literal["easy", "medium", "hard"] | None = None
    notifications_enabled: bool | None = None
    sound_enabled: bool | None = None

    @model_validator(mode="after")
    def ensure_fields(self):
        if not self.model_fields_set:
            raise ValueError("At least one setting is required.")
        return self


class NoteUpdate(StrictModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    content: str | None = Field(default=None, min_length=1, max_length=50000)

    @model_validator(mode="after")
    def ensure_fields(self):
        if not self.model_fields_set:
            raise ValueError("At least one note field is required.")
        return self


class PlanCreate(StrictModel):
    title: str = Field(min_length=1, max_length=255)
    description: str = Field(default="", max_length=5000)


class MotivationCheckInRequest(StrictModel):
    challenge_id: str | None = Field(default=None, max_length=80)
