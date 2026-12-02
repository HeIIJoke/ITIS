"""Schedule API for the existing PostgreSQL schema."""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from api.app.core.auth import current_user, require_admin
from api.app.core.database import get_db
from api.app.models.auth import User


def require_schedule(user: User = Depends(current_user)):
    if not user.role or user.role.name not in {"student", "teacher", "admin"}:
        raise HTTPException(403, "Нет доступа к расписанию")
    return user


router = APIRouter(prefix="/api", tags=["Расписание"], dependencies=[Depends(require_schedule)])


def rows(db, sql, **params):
    return [dict(row) for row in db.execute(text(sql), params).mappings()]


@router.get("/groups")
def groups(db: Session = Depends(get_db)):
    return rows(db, "SELECT id, name FROM public.student_groups ORDER BY name")


@router.get("/class-times")
def class_times(db: Session = Depends(get_db)):
    return rows(db, "SELECT id, lesson_number, start_time, end_time FROM public.class_times ORDER BY lesson_number")


@router.get("/subjects", dependencies=[Depends(require_admin)])
def subjects(db: Session = Depends(get_db)):
    return rows(db, "SELECT id, name, semester FROM public.subjects ORDER BY name, semester")


@router.get("/schedules")
def schedules(group_id: int, db: Session = Depends(get_db)):
    return rows(db, """
        SELECT s.*, sub.name AS subject_name,
               concat_ws(' ', t.last_name, t.first_name, t.middle_name) AS teacher_name
        FROM public.schedules s
        LEFT JOIN public.subjects sub ON sub.id = s.subject_id
        LEFT JOIN public.teachers t ON t.id = s.teacher_id
        WHERE s.group_id = :group_id ORDER BY s.class_time_id, s.id
    """, group_id=group_id)


class Lesson(BaseModel):
    id: int | None = None
    subject_id: int = Field(gt=0)
    teacher_id: int = Field(gt=0)
    class_time_id: int = Field(gt=0)
    day_of_week: Literal["Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота"]
    week_type: Literal["all", "odd", "even"]
    room: str | None = Field(default=None, max_length=20)
    lesson_type: str | None = Field(default=None, max_length=50)
    notes: str | None = Field(default=None, max_length=255)


class ScheduleSave(BaseModel):
    lessons: list[Lesson] = Field(max_length=1000)
    original_ids: list[int] = Field(max_length=1000)


@router.post("/schedules/save/{group_id}", dependencies=[Depends(require_admin)])
def save_schedule(group_id: int, body: ScheduleSave, db: Session = Depends(get_db)):
    # Lock the group so two saves cannot interleave. Preserve IDs of existing rows.
    if db.execute(text("SELECT id FROM public.student_groups WHERE id=:g FOR UPDATE"), {"g": group_id}).scalar() is None:
        raise HTTPException(404, "Группа не найдена")
    existing = set(db.execute(text("SELECT id FROM public.schedules WHERE group_id=:g"), {"g": group_id}).scalars())
    if existing != set(body.original_ids):
        raise HTTPException(409, "Состав расписания изменился. Обновите страницу.")
    supplied = [x.id for x in body.lessons if x.id is not None]
    if len(set(supplied)) != len(supplied) or not set(supplied) <= existing:
        raise HTTPException(409, "Расписание изменилось. Обновите страницу.")
    try:
        for lesson in body.lessons:
            data = lesson.model_dump()
            data["g"] = group_id
            if lesson.id is None:
                db.execute(text("""INSERT INTO public.schedules
                    (group_id,subject_id,teacher_id,class_time_id,day_of_week,week_type,room,lesson_type,notes)
                    VALUES (:g,:subject_id,:teacher_id,:class_time_id,:day_of_week,:week_type,:room,:lesson_type,:notes)"""), data)
            else:
                db.execute(text("""UPDATE public.schedules SET subject_id=:subject_id,teacher_id=:teacher_id,
                    class_time_id=:class_time_id,day_of_week=:day_of_week,week_type=:week_type,room=:room,
                    lesson_type=:lesson_type,notes=:notes WHERE id=:id AND group_id=:g"""), data)
        for removed in existing - set(supplied):
            db.execute(text("DELETE FROM public.schedules WHERE id=:id AND group_id=:g"), {"id": removed, "g": group_id})
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(422, "Некорректные ссылки на предмет, преподавателя или время пары")
    return {"status": "ok"}
