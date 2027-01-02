from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LearningPathCreate(StrictModel):
    title: str = Field(min_length=1, max_length=255)
    subject: str = Field(default="General", min_length=1, max_length=80)
    goal: str = Field(default="", max_length=255)
    document_id: str | None = None


class LearningMilestoneUpdate(StrictModel):
    completed: bool


class FlashcardDeckCreate(StrictModel):
    title: str = Field(min_length=1, max_length=255)
    subject: str = Field(default="General", min_length=1, max_length=80)
    document_id: str | None = None


class FlashcardCreate(StrictModel):
    front: str = Field(min_length=1, max_length=2000)
    back: str = Field(min_length=1, max_length=4000)


class FlashcardReview(StrictModel):
    rating: Literal["again", "hard", "good", "easy"]


class MindMapCreate(StrictModel):
    title: str = Field(min_length=1, max_length=255)
    document_id: str | None = None


class ExamPlanCreate(StrictModel):
    title: str = Field(min_length=1, max_length=255)
    subject: str = Field(default="General", min_length=1, max_length=120)
    exam_date: date | None = None
    document_id: str | None = None


class ExamChapterUpdate(StrictModel):
    completed: bool
    practice_score: int = Field(default=0, ge=0, le=100)


class CodingAttemptCreate(StrictModel):
    language: Literal["python", "java", "c", "cpp", "javascript"] = "python"
    title: str = Field(min_length=1, max_length=255)
    prompt: str = Field(min_length=1, max_length=5000)
    code: str = Field(min_length=1, max_length=30000)


class CareerProfileCreate(StrictModel):
    target_role: str = Field(min_length=2, max_length=255)
    interests: list[str] = Field(default_factory=list, max_length=20)
    skills: list[str] = Field(default_factory=list, max_length=50)


class StudyRoomCreate(StrictModel):
    name: str = Field(min_length=1, max_length=255)
    topic: str = Field(default="", max_length=255)
    goal: str = Field(default="", max_length=255)
    timer_seconds: int = Field(default=25 * 60, ge=60, le=2 * 60 * 60)


class StudyRoomJoin(StrictModel):
    invite_code: str = Field(min_length=4, max_length=16)


class StudyRoomMessageCreate(StrictModel):
    content: str = Field(min_length=1, max_length=2000)


class CommunityQuestionCreate(StrictModel):
    subject: str = Field(min_length=1, max_length=120)
    title: str = Field(min_length=1, max_length=255)
    content: str = Field(min_length=1, max_length=5000)


class LearningTwinFeedbackCreate(StrictModel):
    recommendation_type: Literal["strength", "weakness", "revision", "learning_style"] = "revision"
    recommendation_value: str = Field(min_length=1, max_length=255)
    corrected: bool
    note: str = Field(default="", max_length=2000)


class ClassroomCreate(StrictModel):
    name: str = Field(min_length=1, max_length=255)
    subject: str = Field(default="General", min_length=1, max_length=120)
    description: str = Field(default="", max_length=5000)


class ClassroomEnrollmentCreate(StrictModel):
    email: str = Field(min_length=3, max_length=320)


class ClassroomAssignmentCreate(StrictModel):
    title: str = Field(min_length=1, max_length=255)
    description: str = Field(default="", max_length=5000)
    due_date: date | None = None


class RoleUpdate(StrictModel):
    role: Literal["student", "teacher", "admin"]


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


class ProfileUpdate(StrictModel):
    name: str = Field(min_length=2, max_length=120)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        clean = value.strip()
        if len(clean) < 2:
            raise ValueError("Full name must contain at least two characters.")
        return clean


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
    history: list[ChatMessage] = Field(default_factory=list, max_length=20)
    language: Literal["en", "ta", "hi"] = "en"
    learner_level: Literal["beginner", "intermediate", "advanced"] = "intermediate"
    tutor_mode: Literal[
        "personal_tutor", "teacher", "socratic", "examples",
        "simplifier", "compare", "exam"
    ] = "personal_tutor"

    @field_validator("message")
    @classmethod
    def strip_message(cls, value: str) -> str:
        return value.strip()


class ExplainBackRequest(StrictModel):
    document_id: str | None = None
    prompt: str = Field(min_length=1, max_length=300)
    explanation: str = Field(min_length=1, max_length=12000)


class OfflineLessonItem(StrictModel):
    client_id: str = Field(min_length=1, max_length=64)
    title: str = Field(min_length=1, max_length=255)
    content: str = Field(min_length=1, max_length=30000)
    language: Literal["en", "ta", "hi"] = "en"

    @field_validator("client_id", "title", "content")
    @classmethod
    def strip_lesson_text(cls, value: str) -> str:
        clean = value.strip()
        if not clean:
            raise ValueError("Offline lesson fields cannot be blank.")
        return clean


class OfflineLessonSyncRequest(StrictModel):
    lessons: list[OfflineLessonItem] = Field(min_length=1, max_length=25)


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
    topic: str = Field(default="General", min_length=1, max_length=120)
    language: Literal["en", "ta", "hi"] = "en"
    learner_level: Literal["beginner", "intermediate", "advanced"] = "intermediate"


class NoteGenerateRequest(StrictModel):
    document_id: str = Field(min_length=1)
    language: Literal["en", "ta", "hi"] = "en"
    learner_level: Literal["beginner", "intermediate", "advanced"] = "intermediate"


class NoteCreate(StrictModel):
    title: str = Field(min_length=1, max_length=255)
    content: str = Field(min_length=1, max_length=50000)
    document_id: str | None = None

    @field_validator("title", "content")
    @classmethod
    def strip_note_text(cls, value: str) -> str:
        clean = value.strip()
        if not clean:
            raise ValueError("Note title and content cannot be blank.")
        return clean


class QuizAnswer(StrictModel):
    question_id: str = Field(min_length=1, max_length=36)
    selected_index: int | None = Field(default=None, ge=0, le=3, strict=True)
    selected_text: str | None = Field(default=None, max_length=2000)


class QuizSubmitRequest(StrictModel):
    answers: list[QuizAnswer] = Field(min_length=1, max_length=20)


class GameSessionCreate(StrictModel):
    game_type: Literal[
        "memory", "quick", "scramble", "focus", "number",
        "sequence", "category", "sorting", "sudoku", "word_search",
        "pattern_recall", "quick_math", "maze", "reaction", "word_scramble",
        "number_memory", "odd_one_out", "tower_of_hanoi", "color_confusion",
        "tangram", "light_connect", "crossword", "sequence_prediction",
        "water_sort", "jigsaw", "dual_n_back", "rapid_quiz",
    ]
    difficulty: Literal["easy", "medium", "hard"] = "medium"


class SettingsUpdate(StrictModel):
    display_name: str | None = Field(default=None, min_length=2, max_length=120)
    theme: Literal["dark", "light"] | None = None
    daily_study_target: int | None = Field(default=None, ge=15, le=480)
    preferred_duration: int | None = Field(default=None, ge=5, le=240)
    difficulty: Literal["easy", "medium", "hard"] | None = None
    language: Literal["en", "ta", "hi"] | None = None
    learner_level: Literal["beginner", "intermediate", "advanced"] | None = None
    text_size: Literal["16px", "18px", "20px"] | None = None
    high_contrast: bool | None = None
    low_bandwidth: bool | None = None
    notifications_enabled: bool | None = None
    sound_enabled: bool | None = None
    primary_subject: str | None = Field(default=None, min_length=1, max_length=80)
    learning_goal: str | None = Field(default=None, min_length=1, max_length=255)
    onboarding_completed: bool | None = None

    @model_validator(mode="after")
    def ensure_fields(self):
        if not self.model_fields_set:
            raise ValueError("At least one setting is required.")
        return self


class NoteUpdate(StrictModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    content: str | None = Field(default=None, min_length=1, max_length=50000)
    document_id: str | None = None

    @field_validator("title", "content")
    @classmethod
    def strip_optional_note_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        clean = value.strip()
        if not clean:
            raise ValueError("Note title and content cannot be blank.")
        return clean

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


class ComprehensionAssessmentRequest(StrictModel):
    quiz_id: str = Field(min_length=1, max_length=36)
    document_id: str | None = None
    topic: str = Field(min_length=1, max_length=120)
    stage: Literal["pre", "post"] = "pre"
