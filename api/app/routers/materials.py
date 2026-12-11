import shutil
import uuid
from pathlib import Path

from api.app.core.auth import get_current_user, require_admin
from api.app.core.database import get_db
from api.app.models.materials import StudyMaterial
from api.app.paths import UPLOAD_DIR
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy import text
from sqlalchemy.orm import Session

router = APIRouter(tags=["Учебные материалы"])

MATERIALS_UPLOAD_DIR = UPLOAD_DIR / "materials"
MATERIALS_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


# 1. Получение списка дисциплин для выпадающих списков
@router.get("/api/subjects")
def get_subjects(db: Session = Depends(get_db)):
    try:
        rows = db.execute(text("SELECT id, name FROM public.subjects ORDER BY name")).fetchall()
        return [{"id": row.id, "name": row.name} for row in rows]
    except Exception as error:
        print(f"Ошибка получения дисциплин: {error}")
        raise HTTPException(status_code=500, detail="Не удалось загрузить дисциплины")


# 2. Получение списка материалов (одобренных или на проверке для админа)
@router.get("/api/materials")
def get_materials(
    page: int = Query(1, ge=1),
    page_size: int = Query(8, ge=1, le=50),
    status: str = Query("approved"),
    subject_id: int = Query(None, ge=1),
    work_type: str = Query(None),
    db: Session = Depends(get_db),
):
    # Публично можно смотреть только одобренные материалы
    if status not in ("approved", "pending"):
        status = "approved"

    try:
        where_clauses = ["m.status = :status"]
        params = {"status": status}

        if subject_id is not None:
            where_clauses.append("m.subject_id = :subject_id")
            params["subject_id"] = subject_id

        if work_type:
            where_clauses.append("m.work_type = :work_type")
            params["work_type"] = work_type

        where_sql = " AND ".join(where_clauses)

        # Общее количество записей
        total = db.execute(
            text(f"SELECT COUNT(*) FROM public.study_materials m WHERE {where_sql}"),
            params,
        ).scalar()

        # Количество материалов, ожидающих проверки (для бейджа админа)
        pending_count = db.execute(
            text("SELECT COUNT(*) FROM public.study_materials WHERE status = 'pending'")
        ).scalar()

        total_pages = (total + page_size - 1) // page_size
        offset = (page - 1) * page_size
        params["limit"] = page_size
        params["offset"] = offset

        query_sql = f"""
            SELECT 
                m.id,
                m.title,
                m.description,
                m.work_type,
                m.file_url,
                m.original_filename,
                m.status,
                m.created_at,
                s.name AS subject_name,
                COALESCE(
                    NULLIF(TRIM(CONCAT(st.last_name, ' ', LEFT(st.first_name, 1), '.')), ''),
                    u.login
                ) AS author_name
            FROM public.study_materials m
            LEFT JOIN public.subjects s ON m.subject_id = s.id
            LEFT JOIN public.users u ON m.author_id = u.id
            LEFT JOIN public.students st ON u.student_id = st.id
            WHERE {where_sql}
            ORDER BY m.created_at DESC, m.id DESC
            LIMIT :limit OFFSET :offset
        """

        rows = db.execute(text(query_sql), params).fetchall()

        items = [
            {
                "id": row.id,
                "title": row.title,
                "description": row.description,
                "work_type": row.work_type,
                "file_url": row.file_url,
                "original_filename": row.original_filename,
                "status": row.status,
                "created_at": row.created_at,
                "subject_name": row.subject_name,
                "author_name": row.author_name,
            }
            for row in rows
        ]

        return {
            "items": items,
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages,
            "pending_count": pending_count,
        }

    except Exception as error:
        print(f"Ошибка получения материалов: {error}")
        raise HTTPException(status_code=500, detail="Не удалось загрузить учебные материалы")


# 3. Загрузка нового материала студентом
@router.post("/api/materials", status_code=201)
def create_material(
    title: str = Form(..., min_length=3, max_length=150),
    subject_id: int = Form(...),
    work_type: str = Form(...),
    description: str = Form(""),
    file: UploadFile = File(...),
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    # Проверка роли: загружать может только студент
    if getattr(current_user, "role", None) != "student":
        raise HTTPException(
            status_code=403,
            detail="Загружать учебные материалы могут только студенты",
        )

    file_path = None

    try:
        # Проверка размера файла (макс. 20 МБ)
        file.file.seek(0, 2)
        file_size = file.file.tell()
        file.file.seek(0)

        if file_size > 20 * 1024 * 1024:
            raise HTTPException(
                status_code=400, detail="Размер файла не должен превышать 20 МБ"
            )

        allowed_extensions = [".pdf", ".doc", ".docx", ".zip", ".rar", ".7z"]
        extension = Path(file.filename).suffix.lower()

        if extension not in allowed_extensions:
            raise HTTPException(
                status_code=400,
                detail="Разрешены только файлы PDF, DOC, DOCX, ZIP, RAR, 7Z",
            )

        # Сохраняем файл в папку uploads/materials под уникальным именем
        filename = f"{uuid.uuid4().hex}{extension}"
        file_path = MATERIALS_UPLOAD_DIR / filename

        with file_path.open("wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        file_url = f"/uploads/materials/{filename}"

        new_material = StudyMaterial(
            subject_id=subject_id,
            author_id=current_user.id,
            title=title.strip(),
            description=description.strip() if description else None,
            work_type=work_type.strip(),
            file_url=file_url,
            original_filename=file.filename,
            status="pending",
        )

        db.add(new_material)
        db.commit()
        db.refresh(new_material)

        return {"id": new_material.id, "status": "pending"}

    except HTTPException:
        db.rollback()
        raise

    except Exception as error:
        db.rollback()
        if file_path and file_path.exists():
            file_path.unlink()
        print(f"Ошибка загрузки материала: {error}")
        raise HTTPException(status_code=500, detail="Не удалось загрузить файл")


# 4. Одобрение материала администратором
@router.patch("/api/materials/{material_id}/approve")
def approve_material(
    material_id: int,
    admin_user=Depends(require_admin),
    db: Session = Depends(get_db),
):
    material = db.query(StudyMaterial).filter(StudyMaterial.id == material_id).first()

    if not material:
        raise HTTPException(status_code=404, detail="Материал не найден")

    material.status = "approved"
    material.reviewed_by = getattr(admin_user, "id", None)
    db.commit()

    return {"id": material.id, "status": "approved"}


# 5. Отклонение (и удаление с диска) материала администратором
@router.delete("/api/materials/{material_id}")
def delete_material(
    material_id: int,
    admin_user=Depends(require_admin),
    db: Session = Depends(get_db),
):
    material = db.query(StudyMaterial).filter(StudyMaterial.id == material_id).first()

    if not material:
        raise HTTPException(status_code=404, detail="Материал не найден")

    # Удаляем физический файл из папки uploads/materials
    if material.file_url:
        filename = Path(material.file_url).name
        file_path = MATERIALS_UPLOAD_DIR / filename
        if file_path.exists():
            file_path.unlink()

    db.delete(material)
    db.commit()

    return {"detail": "Материал отклонен и удален"}
