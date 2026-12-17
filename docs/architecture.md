# Устройство ITIS

[README](../README.md) · [Запуск](setup.md) · [API](api.md) · [Эксплуатация](admin-guide.md)

## Файлы проекта

```text
ITIS/
├── README.md
├── docs/                         документация
├── .github/workflows/ci.yml      проверки и уведомление
├── .env.example                  настройки для Compose
├── .python-version               3.14
├── .pre-commit-config.yaml       хуки Ruff
├── .dockerignore, .gitignore     исключения
├── Dockerfile                    builder и runtime
├── docker-compose.yml            app, db, сеть и тома
├── run.bat                       Uvicorn для Windows
├── api/
│   ├── requirements.txt
│   └── app/
│       ├── main.py               приложение и выдача файлов
│       ├── manage_auth.py        консольное управление аккаунтами
│       ├── paths.py              каталог uploads
│       ├── core/                 database.py и auth.py
│       ├── models/               модели SQLAlchemy
│       ├── schemas/              схемы новостей и преподавателей
│       ├── routers/              auth, news, teachers_router, schedule, materials
│       └── pyproject.toml        Ruff
├── bd/
│   ├── sql_v2.sql
│   └── migrations/001_auth.sql
├── frontend/
│   ├── index.html                оболочка сайта
│   ├── pages/                    шаблоны разделов
│   ├── js/                       router.js, auth.js, permissions.js и pages/
│   ├── css/pages/                стили
│   ├── images/                   campus.png
│   ├── data/faq.json             вопросы и ответы
│   └── .prettierrc               настройки форматирования
└── tests/                        test_news.py, test_teachers.py, test.txt
```

## Путь запроса

```mermaid
flowchart LR
  B[Браузер] -->|HTTP 8080| A[Uvicorn и FastAPI]
  A -->|HTML, JS, CSS, FAQ| F[frontend]
  A -->|/api| R[Маршрутизаторы]
  R -->|SQLAlchemy и SQL| D[(PostgreSQL 17)]
  D --> P[(pgdata)]
  R -->|запись файлов| U[(uploads)]
  A -->|/uploads| U
```

1. Для `/news/5` FastAPI возвращает index.html. Клиентский router.js выбирает шаблон и вызывает JavaScript страницы. Для прямого пути к существующему файлу сервер возвращает сам файл.
2. Браузер запрашивает `/api/news/5`. Обработчик соединяет news с news_categories и возвращает JSON. В защищённых запросах зависимости FastAPI дополнительно проверяют сессию и роль в БД.
3. `get_db` открывает сессию SQLAlchemy и закрывает её после обработки. В расписании используются SQL-запросы через text, в новостях — ORM. Схема создаётся SQL-файлами. По одному каталогу models восстановить её нельзя.
4. Изображения и работы хранятся отдельно от PostgreSQL. В БД записываются URL. Монтирование StaticFiles делает файлы доступными по прямой ссылке.

Compose создаёт сеть `itis`. Контейнер `itis-app` ждёт успешного pg_isready контейнера `itis-db` и обращается к `db:5432`. Образ приложения собирается в два этапа. В runtime переносятся виртуальное окружение, api и frontend. Процесс работает от пользователя app с UID 1001. Проверка образа обращается к `/api/check`. Ни одна из двух проверок не гарантирует наличия таблиц.

## PostgreSQL и связи

В `bd/sql_v2.sql` объявлено 19 таблиц схемы public.

| Таблицы | Связи и назначение |
|---|---|
| departments, education_levels, majors | Направление ссылается на кафедру и уровень образования |
| student_groups, students | Студент относится к группе. Удаление группы каскадно удаляет её студентов |
| teacher_positions, teachers | Должность, ФИО, степень, звание, контакты, биография и фото. При удалении должности ссылка обнуляется |
| roles, users, auth_sessions | Уникальный логин, хеш пароля, активность и роль. Аккаунт может ссылаться на студента, преподавателя или ни на кого. Сессии содержат UUID, уникальный хеш refresh-токена и срок действия |
| subjects, teacher_subjects | Дисциплина связана с направлением. Связующая таблица задаёт пары преподавателей и дисциплин |
| class_times, schedules, schedule_changes | Номер и время пары, расписание группы, замены и отмены. Занятие ссылается на преподавателя, предмет и время. GET расписания читает базовые занятия без наложения замен |
| news_categories, news | Категория, текст, дата, изображение и признак события. В SQL предусмотрен author_id, обработчик создания его не заполняет |
| study_materials | Работа, автор, дисциплина, проверяющий, статус и путь к файлу. Индекс по status |
| support_tickets | Обращения пользователей. В подключённых маршрутах нет API для них |

`001_auth.sql` повторяет добавление четырёх ролей с ON CONFLICT, создание auth_sessions и индекса по expires_at в транзакции. Очерёдность запуска и поведение существующих томов описаны в [инструкции](setup.md).

## CI/CD

В `.github/workflows/ci.yml` задача backend-checks запускается на ubuntu-latest с правом contents: read. События — push в main или Info, pull request в main и workflow_dispatch. Используются секреты DATABASE_URL и JWT_SECRET.

После checkout workflow устанавливает Python 3.12 с кешем pip, зависимости, выполняет compileall для api, устанавливает pytest и запускает tests. Резервный путь — api/tests. В архиве 11 тестов новостей и 7 тестов преподавателей с SQLite, TestClient и подменой зависимостей. Отдельных этапов Ruff, сборки Docker и тестирования браузера нет.

После успешного push в main задача deploy-notification отправляет POST на адрес из секрета DEPLOY_WEBHOOK_URL. Поведение принимающего сервера, развёртывание и откат — [TODO: уточнить у команды].
