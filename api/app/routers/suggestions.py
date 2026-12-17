from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from api.app.core.auth import optional_current_user, require_admin
from api.app.core.database import get_db
from api.app.models.auth import User
from api.app.models.suggestions import Suggestion
from api.app.schemas.suggestions import (
    SUGGESTION_CATEGORIES,
    SUGGESTION_STATUSES,
    SuggestionCreate,
    SuggestionResponse,
    SuggestionStatusUpdate,
)

router = APIRouter(prefix="/api/suggestions", tags=["Доска предложений"])

ENSURE_SUGGESTIONS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS public.suggestions (
    id serial PRIMARY KEY,
    author_name varchar(100) NOT NULL DEFAULT 'Анонимно',
    user_id integer REFERENCES public.users(id) ON DELETE SET NULL,
    category varchar(50) NOT NULL,
    title varchar(150) NOT NULL,
    content text NOT NULL,
    status varchar(30) NOT NULL DEFAULT 'На рассмотрении',
    created_at timestamp DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_suggestions_category ON public.suggestions (category);
CREATE INDEX IF NOT EXISTS idx_suggestions_status ON public.suggestions (status);
CREATE INDEX IF NOT EXISTS idx_suggestions_created_at
    ON public.suggestions (created_at DESC);
"""


def ensure_suggestions_table(engine: Engine) -> None:
    with engine.begin() as connection:
        for statement in ENSURE_SUGGESTIONS_TABLE_SQL.strip().split(";"):
            sql = statement.strip()
            if sql:
                connection.execute(text(sql))


@router.get("", response_model=list[SuggestionResponse])
def get_suggestions(
    category: str | None = Query(None),
    status: str | None = Query(None),
    db: Session = Depends(get_db),
) -> list[Suggestion]:
    query = db.query(Suggestion)

    if category is not None and category != "":
        if category not in SUGGESTION_CATEGORIES:
            raise HTTPException(status_code=400, detail="Некорректная категория")
        query = query.filter(Suggestion.category == category)

    if status is not None and status != "":
        if status not in SUGGESTION_STATUSES:
            raise HTTPException(status_code=400, detail="Некорректный статус")
        query = query.filter(Suggestion.status == status)

    return query.order_by(Suggestion.created_at.desc(), Suggestion.id.desc()).all()


@router.post("", status_code=201, response_model=SuggestionResponse)
def create_suggestion(
    body: SuggestionCreate,
    user: User | None = Depends(optional_current_user),
    db: Session = Depends(get_db),
) -> Suggestion:
    suggestion = Suggestion(
        author_name=body.author_name or "Анонимно",
        user_id=user.id if user is not None else None,
        category=body.category,
        title=body.title,
        content=body.content,
        status="На рассмотрении",
    )
    db.add(suggestion)
    db.commit()
    db.refresh(suggestion)
    return suggestion


@router.patch(
    "/{suggestion_id}/status",
    response_model=SuggestionResponse,
    dependencies=[Depends(require_admin)],
)
def update_suggestion_status(
    suggestion_id: int,
    body: SuggestionStatusUpdate,
    db: Session = Depends(get_db),
) -> Suggestion:
    suggestion = db.query(Suggestion).filter(Suggestion.id == suggestion_id).first()
    if suggestion is None:
        raise HTTPException(status_code=404, detail="Предложение не найдено")

    suggestion.status = body.status
    db.commit()
    db.refresh(suggestion)
    return suggestion


@router.delete("/{suggestion_id}", dependencies=[Depends(require_admin)])
def delete_suggestion(
    suggestion_id: int,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    suggestion = db.query(Suggestion).filter(Suggestion.id == suggestion_id).first()
    if suggestion is None:
        raise HTTPException(status_code=404, detail="Предложение не найдено")

    db.delete(suggestion)
    db.commit()
    return {"detail": "Предложение удалено"}
