"""Каталог дисциплин на основе существующих таблиц."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from api.app.core.auth import current_user, require_admin
from api.app.core.database import get_db
from api.app.models.auth import User


def require_disciplines(user: User = Depends(current_user)):
    if not user.role or user.role.name not in {"student", "teacher", "admin"}:
        raise HTTPException(403, "Нет доступа к дисциплинам")
    return user


router = APIRouter(
    prefix="/api/disciplines", tags=["Дисциплины"],
    dependencies=[Depends(require_disciplines)],
)


def rows(db, query):
    return [dict(row) for row in db.execute(text(query)).mappings()]


class DisciplineCreate(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    major_id: int | None = Field(default=None, gt=0)
    semester: int = Field(ge=1)
    control_type: str | None = Field(default=None, max_length=50)
    total_hours: int | None = Field(default=None, ge=0)
    description: str | None = Field(default=None, max_length=20000)
    teacher_ids: list[int] = Field(default_factory=list, max_length=100)

    @field_validator("name", mode="before")
    @classmethod
    def strip_required(cls, value):
        return value.strip() if isinstance(value, str) else value

    @field_validator("teacher_ids")
    @classmethod
    def valid_teachers(cls, values):
        if any(value <= 0 for value in values):
            raise ValueError("Некорректный ID преподавателя")
        return list(dict.fromkeys(values))


@router.get("")
def list_disciplines(db: Session = Depends(get_db)):
    return rows(db, """
        SELECT s.id, s.name, s.description,
               s.semester, s.control_type, s.total_hours,
               s.major_id, m.name AS major_name,
               COALESCE((SELECT json_agg(json_build_object(
                   'id', t.id, 'name', concat_ws(' ', t.last_name,
                   t.first_name, t.middle_name)) ORDER BY t.last_name, t.id)
                 FROM public.teacher_subjects ts
                 JOIN public.teachers t ON t.id = ts.teacher_id
                 WHERE ts.subject_id = s.id), '[]'::json) AS teachers
        FROM public.subjects s
        LEFT JOIN public.majors m ON m.id = s.major_id
        ORDER BY s.name, s.semester, s.id
    """)


@router.get("/options", dependencies=[Depends(require_admin)])
def discipline_options(db: Session = Depends(get_db)):
    return {
        "majors": rows(db, "SELECT id, name FROM public.majors ORDER BY name"),
        "teachers": rows(db, """
            SELECT id, concat_ws(' ', last_name, first_name, middle_name) AS name
            FROM public.teachers ORDER BY last_name, first_name, id
        """),
    }


@router.post("", status_code=201, dependencies=[Depends(require_admin)])
def create_discipline(body: DisciplineCreate, db: Session = Depends(get_db)):
    values = body.model_dump(exclude={"teacher_ids"})
    try:
        subject_id = db.execute(text("""
            INSERT INTO public.subjects
                (name, major_id, semester, control_type, total_hours, description)
            VALUES (:name, :major_id, :semester, :control_type, :total_hours, :description)
            RETURNING id
        """), values).scalar_one()
        for teacher_id in body.teacher_ids:
            db.execute(text("""
                INSERT INTO public.teacher_subjects (subject_id, teacher_id)
                VALUES (:subject_id, :teacher_id)
            """), {"subject_id": subject_id, "teacher_id": teacher_id})
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(422, "Проверьте направление и преподавателей") from None
    return {"id": subject_id}
