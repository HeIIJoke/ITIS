import sys
from pathlib import Path
from datetime import datetime, timedelta

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from api.app.core.auth import require_admin
from api.app.core.database import get_db
from api.app.main import app
from api.app.models.news import News, NewsCategory
from api.app.routers import news as news_router

SQLALCHEMY_DATABASE_URL = "sqlite:///:memory:"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False}, poolclass=StaticPool)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

@pytest.fixture()
def db_session():
    connection = engine.connect()
    connection.exec_driver_sql("ATTACH DATABASE ':memory:' AS public")

    NewsCategory.__table__.create(connection)
    News.__table__.create(connection)

    db = TestingSessionLocal()

    category1 = NewsCategory(name="Учеба")
    category2 = NewsCategory(name="Мероприятия")

    db.add_all([category1, category2])
    db.commit()

    try:
        yield db
    finally:
        db.close()
        News.__table__.drop(connection)
        NewsCategory.__table__.drop(connection)
        connection.exec_driver_sql("DETACH DATABASE public")
        connection.close()

@pytest.fixture()
def client(db_session, tmp_path):
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    news_router.NEWS_UPLOAD_DIR = tmp_path

    with TestClient(app) as c:
        yield c

    app.dependency_overrides.clear()

@pytest.fixture()
def admin_client(db_session, tmp_path):
    def override_get_db():
        yield db_session

    def override_require_admin():
        return {"sub": "admin", "role": "admin"}

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[require_admin] = override_require_admin
    news_router.NEWS_UPLOAD_DIR = tmp_path

    with TestClient(app) as c:
        yield c

    app.dependency_overrides.clear()

# Проверка получения списка категорий новостей
def test_get_news_categories(client):
    response = client.get("/api/news/categories")

    assert response.status_code == 200
    assert len(response.json()) == 2

# Проверка получения пустого списка новостей
def test_get_news_empty(client):
    response = client.get("/api/news")

    assert response.status_code == 200
    assert response.json()["items"] == []

# Проверка получения списка новостей, если они есть в базе
def test_get_news_list(client, db_session):
    category = db_session.query(NewsCategory).first()

    for i in range(5):
        news = News(
            title=f"Новость {i}",
            content=f"Текст новости {i}",
            category_id=category.id,
            publish_date=datetime.now() - timedelta(days=i),
            is_event=False
        )
        db_session.add(news)

    db_session.commit()

    response = client.get("/api/news")

    assert response.status_code == 200
    assert len(response.json()["items"]) == 5

# Проверка получения конкретной новости по её ID
def test_get_news_by_id(client, db_session):
    category = db_session.query(NewsCategory).first()

    news = News(
        title="Тестовая новость",
        content="Текст новости",
        category_id=category.id,
        publish_date=datetime.now(),
        is_event=False
    )

    db_session.add(news)
    db_session.commit()
    db_session.refresh(news)

    response = client.get(f"/api/news/{news.id}")

    assert response.status_code == 200
    assert response.json()["title"] == "Тестовая новость"

# Проверка ответа, если новость с указанным ID не найдена
def test_get_news_not_found(client):
    response = client.get("/api/news/9999")

    assert response.status_code == 404

# Проверка создания новости администратором
def test_create_news(admin_client, db_session):
    category = db_session.query(NewsCategory).first()

    response = admin_client.post(
        "/api/news",
        data={
            "title": "Новая новость",
            "content": "Текст новости",
            "category_id": category.id,
            "is_event": "false"}
    )

    assert response.status_code == 201
    assert response.json()["title"] == "Новая новость"

# Проверка создания новости с несуществующей категорией
def test_create_news_invalid_category(admin_client):
    response = admin_client.post(
        "/api/news",
        data={
            "title": "Новая новость",
            "content": "Текст новости",
            "category_id": 9999,
            "is_event": "false"
        }
    )

    assert response.status_code == 400

# Проверка запрета создания новости без прав администратора
def test_create_news_without_auth(client, db_session):
    category = db_session.query(NewsCategory).first()

    response = client.post(
        "/api/news",
        data={
            "title": "Новая новость",
            "content": "Текст новости",
            "category_id": category.id,
            "is_event": "false"
        }
    )

    assert response.status_code in (401, 403)

# Проверка обновления существующей новости
def test_update_news(admin_client, db_session):
    category = db_session.query(NewsCategory).first()

    news = News(
        title="Старая новость",
        content="Старый текст новости",
        category_id=category.id,
        publish_date=datetime.now(),
        is_event=False
    )

    db_session.add(news)
    db_session.commit()
    db_session.refresh(news)

    response = admin_client.put(
        f"/api/news/{news.id}",
        data={
            "title": "Обновленная новость",
            "content": "Обновленный текст новости",
            "category_id": category.id,
            "is_event": "false"
        }
    )

    assert response.status_code == 200
    assert response.json()["message"] == "Новость обновлена"

# Проверка удаления изображения при обновлении новости
def test_update_news_remove_image(admin_client, db_session):
    category = db_session.query(NewsCategory).first()

    news = News(
        title="Новость с изображением",
        content="Текст новости с изображением",
        category_id=category.id,
        image_url="/uploads/news/test.jpg",
        publish_date=datetime.now(),
        is_event=False
    )

    db_session.add(news)
    db_session.commit()
    db_session.refresh(news)

    response = admin_client.put(
        f"/api/news/{news.id}",
        data={
            "title": news.title,
            "content": news.content,
            "category_id": category.id,
            "is_event": "false",
            "remove_image": "true"
        }
    )

    assert response.status_code == 200

    db_session.refresh(news)
    assert news.image_url is None

# Проверка обновления несуществующей новости
def test_update_news_not_found(admin_client, db_session):
    category = db_session.query(NewsCategory).first()

    response = admin_client.put(
        "/api/news/9999",
        data={
            "title": "Обновленная новость",
            "content": "Обновленный текст новости",
            "category_id": category.id,
            "is_event": "false"
        }
    )

    assert response.status_code == 404