from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

SUGGESTION_CATEGORIES: tuple[str, ...] = (
    "Учебный процесс",
    "Техническое оснащение",
    "Мероприятия",
    "Другое",
)

SUGGESTION_STATUSES: tuple[str, ...] = (
    "На рассмотрении",
    "Принято",
    "Отклонено",
    "Реализовано",
)

SuggestionCategory = Literal[
    "Учебный процесс",
    "Техническое оснащение",
    "Мероприятия",
    "Другое",
]

SuggestionStatus = Literal[
    "На рассмотрении",
    "Принято",
    "Отклонено",
    "Реализовано",
]


class SuggestionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    author_name: str | None = Field(default=None, max_length=100)
    category: SuggestionCategory
    title: str = Field(..., min_length=3, max_length=150)
    content: str = Field(..., min_length=5, max_length=3000)

    @field_validator("author_name", mode="before")
    @classmethod
    def normalize_author_name(cls, value: str | None) -> str:
        if value is None:
            return "Анонимно"
        if isinstance(value, str):
            stripped = value.strip()
            return stripped if stripped else "Анонимно"
        return value

    @field_validator("title", "content", mode="before")
    @classmethod
    def strip_text(cls, value: str) -> str:
        if isinstance(value, str):
            return value.strip()
        return value


class SuggestionStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: SuggestionStatus


class SuggestionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    author_name: str
    user_id: int | None = None
    category: str
    title: str
    content: str
    status: str
    created_at: datetime | None = None
