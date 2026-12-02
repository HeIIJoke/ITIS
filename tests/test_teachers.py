
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from api.app.core.auth import require_admin
from api.app.core.database import get_db
from api.app.main import app
from api.app.models.teachers_model import Base, Teacher

SQLALCHEMY_DATABASE_URL = "sqlite:///:memory:"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture()
def db_session():
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()

    db.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS teacher_positions (
                id INTEGER PRIMARY KEY,
                name VARCHAR(255) NOT NULL
            )
            """
        )
    )
    db.execute(text("DELETE FROM teacher_positions"))
    db.execute(
        text(
            "INSERT INTO teacher_positions (id, name) VALUES "
            "(1, 'Заведующий кафедрой'), (2, 'Старший преподаватель')"
        )
    )
    db.commit()

    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def client(db_session):
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture()
def admin_client(db_session):
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    def override_require_admin():
        return {"sub": "admin", "role": "admin"}

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[require_admin] = override_require_admin
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()



def test_get_public_teachers_empty(client):
    response = client.get("/api/teachers/public")
    assert response.status_code == 200
    assert response.json() == []


def test_get_public_teachers_list_with_positions(client, db_session):
    t1 = Teacher(
        last_name="Иванов",
        first_name="Иван",
        middle_name="Иванович",
        position_id=1,
        degree=2,
        academic_title=2,
        email="ivanov@example.com",
        phone="+79991112233",
        bio="Доктор технических наук",
    )
    t2 = Teacher(
        last_name="Петрова",
        first_name="Анна",
        position_id=None,
        degree=1,
        academic_title=1,
    )
    db_session.add_all([t1, t2])
    db_session.commit()

    response = client.get("/api/teachers/public")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 2


    assert data[0]["last_name"] == "Иванов"
    assert data[0]["position_id"] == 1
    assert data[0]["position_name"] == "Заведующий кафедрой"

    assert "email" not in data[0]
    assert "phone" not in data[0]

    assert data[1]["last_name"] == "Петрова"
    assert data[1]["position_id"] is None
    assert data[1]["position_name"] is None


def test_get_public_teacher_profile_success(client, db_session):
    teacher = Teacher(
        last_name="Сидоров",
        first_name="Алексей",
        middle_name="Петрович",
        position_id=2,
        degree=1,
        academic_title=1,
        bio="Преподаватель баз данных и Python",
    )
    db_session.add(teacher)
    db_session.commit()
    db_session.refresh(teacher)

    response = client.get(f"/api/teachers/public/{teacher.id}")
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == teacher.id
    assert data["last_name"] == "Сидоров"
    assert data["first_name"] == "Алексей"
    assert data["middle_name"] == "Петрович"
    assert data["position_id"] == 2
    assert data["position_name"] == "Старший преподаватель"
    assert data["degree"] == 1
    assert data["academic_title"] == 1
    assert data["bio"] == "Преподаватель баз данных и Python"


def test_get_public_teacher_profile_not_found(client):
    response = client.get("/api/teachers/public/9999")
    assert response.status_code == 404
    assert response.json()["detail"] == "Преподаватель не найден"



def test_admin_endpoints_require_auth(client):
    assert client.get("/api/teachers").status_code in (401, 403)
    assert client.get("/api/teachers/positions").status_code in (401, 403)


def test_get_teacher_positions_admin(admin_client):
    response = admin_client.get("/api/teachers/positions")
    assert response.status_code == 200
    assert response.json() == [
        {"id": 1, "name": "Заведующий кафедрой"},
        {"id": 2, "name": "Старший преподаватель"},
    ]


def test_create_update_delete_teacher(admin_client):
    # Создание
    create_res = admin_client.post(
        "/api/teachers",
        data={
            "last_name": "Смирнов",
            "first_name": "Дмитрий",
            "middle_name": "Олегович",
            "email": "smirnov@example.com",
            "position_id": 1,
            "degree": 2,
            "academic_title": 2,
        },
    )
    assert create_res.status_code == 201
    created = create_res.json()
    teacher_id = created["id"]
    assert created["last_name"] == "Смирнов"
    assert created["position_id"] == 1


    pub_res = admin_client.get(f"/api/teachers/public/{teacher_id}")
    assert pub_res.status_code == 200
    assert pub_res.json()["position_name"] == "Заведующий кафедрой"


    patch_res = admin_client.patch(
        f"/api/teachers/{teacher_id}",
        data={"position_id": 2},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["position_id"] == 2

    pub_res_after = admin_client.get(f"/api/teachers/public/{teacher_id}")
    assert pub_res_after.json()["position_name"] == "Старший преподаватель"


    del_res = admin_client.delete(f"/api/teachers/{teacher_id}")
    assert del_res.status_code == 204
    assert admin_client.get(f"/api/teachers/public/{teacher_id}").status_code == 404