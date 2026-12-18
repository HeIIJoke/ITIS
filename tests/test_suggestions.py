import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from api.app.core.auth import current_user, optional_current_user, require_admin
from api.app.core.database import get_db
from api.app.main import app
from api.app.models.auth import Role, User
from api.app.models.suggestions import Suggestion

SQLALCHEMY_DATABASE_URL = "sqlite:///:memory:"
engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture()
def db_session():
    connection = engine.connect()
    connection.exec_driver_sql("ATTACH DATABASE ':memory:' AS public")

    Role.__table__.create(connection)
    User.__table__.create(connection)
    Suggestion.__table__.create(connection)

    db = TestingSessionLocal()

    role_student = Role(name="student")
    role_admin = Role(name="admin")
    db.add_all([role_student, role_admin])
    db.flush()

    student = User(
        login="student01",
        password_hash="x",
        role_id=role_student.id,
        is_active=True,
    )
    admin = User(
        login="admin01",
        password_hash="x",
        role_id=role_admin.id,
        is_active=True,
    )
    db.add_all([student, admin])
    db.commit()

    try:
        yield db
    finally:
        db.close()
        Suggestion.__table__.drop(connection)
        User.__table__.drop(connection)
        Role.__table__.drop(connection)
        connection.exec_driver_sql("DETACH DATABASE public")
        connection.close()


@pytest.fixture()
def client(db_session):
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as c:
        yield c

    app.dependency_overrides.clear()


@pytest.fixture()
def student_client(db_session):
    student = db_session.query(User).filter(User.login == "student01").one()

    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[current_user] = lambda: student
    app.dependency_overrides[optional_current_user] = lambda: student

    with TestClient(app) as c:
        yield c

    app.dependency_overrides.clear()


@pytest.fixture()
def admin_client(db_session):
    admin = db_session.query(User).filter(User.login == "admin01").one()

    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[current_user] = lambda: admin
    app.dependency_overrides[optional_current_user] = lambda: admin
    app.dependency_overrides[require_admin] = lambda: admin

    with TestClient(app) as c:
        yield c

    app.dependency_overrides.clear()


# Проверка получения пустого списка предложений
def test_get_suggestions_empty(client):
    response = client.get("/api/suggestions")
    assert response.status_code == 200
    assert response.json() == []


# Проверка создания предложения с указанием имени и привязкой user_id
def test_create_suggestion_with_name(student_client, db_session):
    student = db_session.query(User).filter(User.login == "student01").one()

    response = student_client.post(
        "/api/suggestions",
        json={
            "author_name": "Иван Петров",
            "category": "Учебный процесс",
            "title": "Больше практики по Python",
            "content": "Предлагаю добавить дополнительные лабораторные работы.",
        },
    )

    assert response.status_code == 201
    data = response.json()
    assert data["author_name"] == "Иван Петров"
    assert data["user_id"] == student.id
    assert data["category"] == "Учебный процесс"
    assert data["title"] == "Больше практики по Python"
    assert data["status"] == "На рассмотрении"


# Проверка создания предложения анонимно (без имени или с пробелами)
def test_create_suggestion_anonymous(client):
    res_no_name = client.post(
        "/api/suggestions",
        json={
            "category": "Техническое оснащение",
            "title": "Починить проектор в 305 аудитории",
            "content": "Изображение мигает во время лекций.",
        },
    )
    assert res_no_name.status_code == 201
    assert res_no_name.json()["author_name"] == "Анонимно"
    assert res_no_name.json()["user_id"] is None

    res_blank_name = client.post(
        "/api/suggestions",
        json={
            "author_name": "   ",
            "category": "Другое",
            "title": "Добавить кулер на этаж",
            "content": "Было бы удобно иметь питьевую воду рядом с аудиториями.",
        },
    )
    assert res_blank_name.status_code == 201
    assert res_blank_name.json()["author_name"] == "Анонимно"


# Проверка валидации некорректных данных при создании
def test_create_suggestion_validation_error(client):
    response = client.post(
        "/api/suggestions",
        json={
            "category": "Неверная категория",
            "title": "Ок",
            "content": "Коротко",
        },
    )
    assert response.status_code == 422


# Проверка получения списка предложений, сортировки и фильтрации по категории и статусу
def test_get_suggestions_and_filters(client, db_session):
    now = datetime.now()
    s1 = Suggestion(
        author_name="Анна",
        category="Мероприятия",
        title="Осенний хакатон",
        content="Провести кафедральный хакатон для студентов.",
        status="Принято",
        created_at=now - timedelta(days=2),
    )
    s2 = Suggestion(
        author_name="Анонимно",
        category="Техническое оснащение",
        title="Обновить компьютеры в классе 201",
        content="Часть рабочих станций работает очень медленно.",
        status="На рассмотрении",
        created_at=now,
    )
    db_session.add_all([s1, s2])
    db_session.commit()

    # Все предложения (сначала новые)
    all_res = client.get("/api/suggestions")
    assert all_res.status_code == 200
    items = all_res.json()
    assert len(items) == 2
    assert items[0]["title"] == "Обновить компьютеры в классе 201"
    assert items[1]["title"] == "Осенний хакатон"

    # Фильтр по категории
    cat_res = client.get("/api/suggestions", params={"category": "Мероприятия"})
    assert cat_res.status_code == 200
    assert len(cat_res.json()) == 1
    assert cat_res.json()[0]["title"] == "Осенний хакатон"

    # Фильтр по статусу
    status_res = client.get("/api/suggestions", params={"status": "Принято"})
    assert status_res.status_code == 200
    assert len(status_res.json()) == 1
    assert status_res.json()[0]["status"] == "Принято"

    # Некорректные фильтры
    assert (
        client.get("/api/suggestions", params={"category": "Неизвестно"}).status_code
        == 400
    )
    assert (
        client.get("/api/suggestions", params={"status": "Неизвестно"}).status_code
        == 400
    )


# Проверка смены статуса и удаления предложения администратором
def test_admin_update_status_and_delete(admin_client, db_session):
    suggestion = Suggestion(
        author_name="Студент",
        category="Учебный процесс",
        title="Записи лекций онлайн",
        content="Выкладывать видеозаписи основных лекций на портал.",
        status="На рассмотрении",
    )
    db_session.add(suggestion)
    db_session.commit()
    db_session.refresh(suggestion)

    patch_res = admin_client.patch(
        f"/api/suggestions/{suggestion.id}/status",
        json={"status": "Реализовано"},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["status"] == "Реализовано"

    # Несуществующий ID -> 404
    assert (
        admin_client.patch(
            "/api/suggestions/99999/status",
            json={"status": "Принято"},
        ).status_code
        == 404
    )

    # Удаление администратором
    del_res = admin_client.delete(f"/api/suggestions/{suggestion.id}")
    assert del_res.status_code == 200
    assert del_res.json()["detail"] == "Предложение удалено"

    # Повторное удаление -> 404
    assert admin_client.delete(f"/api/suggestions/{suggestion.id}").status_code == 404


# Проверка запрета смены статуса и удаления без авторизации
def test_moderation_requires_auth(client, db_session):
    suggestion = Suggestion(
        author_name="Анонимно",
        category="Другое",
        title="Тестовое предложение",
        content="Описание тестового предложения.",
        status="На рассмотрении",
    )
    db_session.add(suggestion)
    db_session.commit()
    db_session.refresh(suggestion)

    patch_res = client.patch(
        f"/api/suggestions/{suggestion.id}/status",
        json={"status": "Принято"},
    )
    assert patch_res.status_code in (401, 403)

    del_res = client.delete(f"/api/suggestions/{suggestion.id}")
    assert del_res.status_code in (401, 403)


# Проверка запрета смены статуса и удаления от имени студента
def test_moderation_forbidden_for_student(student_client, db_session):
    suggestion = Suggestion(
        author_name="student01",
        category="Мероприятия",
        title="Вечер настольных игр",
        content="Провести неформальную встречу студентов кафедры.",
        status="На рассмотрении",
    )
    db_session.add(suggestion)
    db_session.commit()
    db_session.refresh(suggestion)

    patch_res = student_client.patch(
        f"/api/suggestions/{suggestion.id}/status",
        json={"status": "Принято"},
    )
    assert patch_res.status_code == 403

    del_res = student_client.delete(f"/api/suggestions/{suggestion.id}")
    assert del_res.status_code == 403
