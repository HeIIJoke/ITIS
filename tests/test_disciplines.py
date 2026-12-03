from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError

from api.app.routers.disciplines import (
    DisciplineCreate, create_discipline, require_disciplines, list_disciplines,
)
from api.app.core.auth import require_admin


def user(role):
    return SimpleNamespace(role=SimpleNamespace(name=role) if role else None)


@pytest.mark.parametrize('role', ['student', 'teacher', 'admin'])
def test_catalog_allowed(role):
    account = user(role)
    assert require_disciplines(account) is account


@pytest.mark.parametrize('role', ['guest', None, 'unknown'])
def test_catalog_denied(role):
    with pytest.raises(HTTPException) as exc:
        require_disciplines(user(role))
    assert exc.value.status_code == 403


@pytest.mark.parametrize('role', ['guest', 'student', 'teacher'])
def test_add_requires_admin(role):
    with pytest.raises(HTTPException) as exc:
        require_admin(user(role))
    assert exc.value.status_code == 403


def test_admin_allowed():
    account = user('admin')
    assert require_admin(account) is account


def sample(**changes):
    return dict(name=' Базы данных ', major_id=1, semester=3, teacher_ids=[2, 2]) | changes


def test_valid_input():
    body = DisciplineCreate(**sample())
    assert body.name == 'Базы данных'
    assert body.teacher_ids == [2]


@pytest.mark.parametrize('changes', [dict(name='  '), dict(semester=0),
                                     dict(major_id=0), dict(teacher_ids=[-1])])
def test_invalid_input(changes):
    with pytest.raises(ValidationError):
        DisciplineCreate(**(sample() | changes))


def test_create_commits():
    db = MagicMock()
    db.execute.return_value.scalar_one.return_value = 10
    assert create_discipline(DisciplineCreate(**sample()), db) == {'id': 10}
    assert db.execute.call_count == 2
    db.commit.assert_called_once()


def test_create_rolls_back():
    db = MagicMock()
    db.execute.side_effect = IntegrityError('insert', {}, Exception('FK'))
    with pytest.raises(HTTPException) as exc:
        create_discipline(DisciplineCreate(**sample()), db)
    assert exc.value.status_code == 422
    db.rollback.assert_called_once()
    db.commit.assert_not_called()


def test_empty_catalog():
    db = MagicMock()
    db.execute.return_value.mappings.return_value = []
    assert list_disciplines(db) == []


def test_optional_major_and_teachers():
    body = DisciplineCreate(name='Математика', semester=1)
    assert body.major_id is None
    assert body.teacher_ids == []
    db = MagicMock()
    db.execute.return_value.scalar_one.return_value = 10
    create_discipline(body, db)
    assert db.execute.call_count == 1
    assert db.execute.call_args.args[1]['major_id'] is None


def test_multiple_teachers():
    db = MagicMock()
    db.execute.return_value.scalar_one.return_value = 10
    create_discipline(DisciplineCreate(name='Базы данных', semester=3, teacher_ids=[2, 5, 2]), db)
    assert db.execute.call_count == 3
    assert [c.args[1]['teacher_id'] for c in db.execute.call_args_list[1:]] == [2, 5]
    db.commit.assert_called_once()


def test_original_fields_only():
    assert set(DisciplineCreate.model_fields) == {'name', 'major_id', 'semester', 'control_type', 'total_hours', 'description', 'teacher_ids'}
