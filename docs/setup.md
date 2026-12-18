# Запуск ITIS

[Главная документации](../README.md) · [API](api.md) · [Архитектура](architecture.md) · [Администрирование](admin-guide.md)

## 1. Подготовка

Для просмотра достаточно Docker с командой `docker compose` (в Windows подойдёт Docker Desktop с Linux-контейнерами), браузера и доступа к образам и пакетам при первой сборке. Python и PostgreSQL на хосте для этого варианта не нужны. Выполняйте команды из корня распакованного проекта.

Создайте `.env` рядом с `.env.example`, только если его ещё нет. В Windows cmd выполните `copy .env.example .env`, в PowerShell — `Copy-Item .env.example .env`, в Bash — `cp .env.example .env`. Проверьте, что имя файла не заканчивается на `.txt`.

Для генерации секрета без локального Python используйте образ из Dockerfile.

```sh
docker run --rm python:3.14-slim python -c "import secrets; print(secrets.token_hex(32))"
```

Скопируйте выведенную строку после `JWT_SECRET=`. Повторите команду для отдельного пароля PostgreSQL. Не публикуйте файл и вывод генератора.

| Переменная | В шаблоне | Назначение |
|---|---|---|
| POSTGRES_DB | isit | Имя БД |
| POSTGRES_USER | isit | Пользователь PostgreSQL |
| POSTGRES_PASSWORD | isit | Замените до первой инициализации. Удобен случайный hex без спецсимволов URL |
| DB_PORT | 5432 | Порт БД на компьютере |
| APP_PORT | 8080 | Порт сайта на компьютере |
| JWT_SECRET | пусто | Обязателен для Compose, код проверяет минимум 32 байта при работе с JWT |
| AUTH_ORIGIN | пусто | По умолчанию схема и хост с портом из запроса. При явном значении укажите точный origin без завершающего слеша |
| AUTH_COOKIE_SECURE | false | Для локального HTTP. Для HTTPS используйте true |

В Compose резервные значения трёх параметров PostgreSQL — `itis`, в шаблоне — `isit`. Без настройки Secure по умолчанию включён. Compose сам задаёт `POSTGRES_HOST=db`, `POSTGRES_PORT=5432` и собирает `DATABASE_URL`. Порты опубликованы на сетевых интерфейсах хоста. Ограничьте входящие подключения в недоверенной сети.

## 2. Запуск в Docker

```sh
docker compose config -q
docker compose up --build -d
docker compose ps
docker compose logs --tail=80 db app
```

Дождитесь готовности БД и запуска приложения. Откройте [сайт](http://localhost:8080/), [Swagger UI](http://localhost:8080/docs) и [список новостей](http://localhost:8080/api/news). Последний запрос проверяет чтение БД. Успешный `/api/check` подтверждает только ответ приложения. При другом APP_PORT замените 8080 в ссылках.

Остановить сервисы можно через `docker compose stop`, продолжить — `docker compose start`. После изменения настроек выполните `docker compose up -d`. Не удаляйте тома с данными.

## 3. База данных

При первом старте на пустом `pgdata` PostgreSQL выполняет `bd/sql_v2.sql` и затем `bd/migrations/001_auth.sql`. В существующем томе скрипты автоматически не повторяются. Проверка ролей из терминала Bash или PowerShell с исходными именами из шаблона:

```sh
docker compose exec db psql -U isit -d isit -c "SELECT name FROM public.roles ORDER BY name;"
```

Ожидаются admin, guest, student, teacher. При изменении настроек подставьте свои имена. Для отдельного PostgreSQL 17 подготовьте пустую БД и владельца с правами создания таблиц. Пример для `psql` с параметрами шаблона:

```sh
psql -h localhost -p 5432 -U isit -d isit -v ON_ERROR_STOP=1 -f bd/sql_v2.sql
psql -h localhost -p 5432 -U isit -d isit -v ON_ERROR_STOP=1 -f bd/migrations/001_auth.sql
```

Не повторяйте основной SQL на готовой схеме. В нём есть безусловные `ALTER TABLE ... ADD COLUMN`. Скрипт 001 рассчитан на существующие roles и users. Перед обновлением сделайте [копию](admin-guide.md). Источник наполнения справочников — [TODO: уточнить у команды].

## 4. Локальный Python и run.bat

Используйте Python 3.14 по `.python-version` и Dockerfile. CI использует 3.12. Можно оставить в Docker только БД. Если оба сервиса уже запущены, сначала освободите порт командой `docker compose stop app`.

```sh
docker compose up -d db
python -m venv .venv
```

Активируйте окружение через `.venv\Scripts\activate.bat` в cmd или `source .venv/bin/activate` в Bash. Затем выполните `python -m pip install -r api/requirements.txt`.

Модуль `api/app/core/database.py` ищет `.env` внутри `api/app/core`. Корневой файл Compose сам по себе не задаёт переменные процесса Python. В текущем терминале замените значения в угловых скобках вместе со скобками. Для другого DB_PORT поменяйте порт в URL.

**Windows cmd**

```bat
set "DATABASE_URL=postgresql+psycopg2://isit:<пароль>@localhost:5432/isit"
set "JWT_SECRET=<секрет из .env>"
set "AUTH_COOKIE_SECURE=false"
run.bat
```

**Bash**

```sh
export DATABASE_URL='postgresql+psycopg2://isit:<пароль>@localhost:5432/isit'
export JWT_SECRET='<секрет из .env>'
export AUTH_COOKIE_SECURE=false
uvicorn api.app.main:app --reload --port 8080
```

Откройте http://localhost:8080/. Скрипт Windows запускает ту же команду с фиксированным портом и затем выполняет pause. Он не устанавливает пакеты и не запускает БД. Для остановки нажмите Ctrl+C. Локальные файлы сохраняются в `uploads/` на хосте, отдельно от тома Docker.

## 5. Проверки

В активном окружении с заданными выше переменными выполните из корня:

```sh
python -m pip install pytest
python -m compileall -q api
python -m pytest -v tests
ruff check api tests --config api/app/pyproject.toml
ruff format --check api tests --config api/app/pyproject.toml
```

Тесты подменяют БД на SQLite и используют TestClient. Для импорта нужен корректный DATABASE_URL. В `api/requirements.txt` указан именно `httpx2`. Ruff проверяет E, F, I, N с длиной строки 88 и целью py313.

В Git-клоне доступны `pre-commit install` и `pre-commit run --all-files`. ZIP не содержит истории Git. Хуки `ruff --fix` и `ruff-format` могут менять файлы. Конфигурация ссылается на `https://github.com/HeIIJoke/ITIS.git` с ревизией `v0.3.0`. Если ревизия или манифест хуков недоступны, используйте прямые проверки Ruff выше. Корректность источника хуков — [TODO: уточнить у команды].

## Если что-то пошло не так

| Симптом | Что проверить |
|---|---|
| Compose не видит конфигурацию или Docker daemon | Откройте папку с docker-compose.yml и дождитесь запуска Docker |
| Ошибка Set JWT_SECRET или сбой при входе | Проверьте имя файла, длину ключа и пересоздайте приложение через `docker compose up -d app` |
| Порт занят | Измените APP_PORT или DB_PORT в .env и повторите запуск. Внутренние порты остаются прежними |
| PostgreSQL отклоняет пароль | Сверьте данные с первой инициализацией тома. Изменение .env не меняет пароль в существующей БД |
| Пустые группы или категории | Проверьте JSON в Swagger. Пустой массив при 200 означает отсутствие записей |
| После обновления страницы пропадает вход | Проверьте Secure для HTTP, AUTH_ORIGIN и единообразие localhost или 127.0.0.1 |
| Вместо страницы виден пустой шаблон | Откройте корневой URL через сервер. При открытии index.html с диска маршруты и API недоступны |

### Если БД готова, но таблицы отсутствуют

При распаковке этого ZIP в Linux SQL-файлы могут получить права 600. **До первого запуска** в Bash разрешите чтение этих двух файлов схемы пользователю контейнера:

```sh
chmod 644 bd/sql_v2.sql bd/migrations/001_auth.sql
```

Если в логах уже есть `10-schema.sql: Permission denied`, повторный старт с тем же томом может пропустить инициализацию. Проверьте таблицы командой `docker compose exec db psql -U isit -d isit -c "\dt public.*"`. Только на подтверждённо пустой новой БД можно передать оба файла через стандартный ввод в Bash или Windows cmd:

```sh
docker compose exec -T db psql -U isit -d isit -v ON_ERROR_STOP=1 < bd/sql_v2.sql
docker compose exec -T db psql -U isit -d isit -v ON_ERROR_STOP=1 < bd/migrations/001_auth.sql
```

При частичной инициализации сначала сопоставьте таблицы и столбцы со схемой. Если сборка приложения выдаёт `CERTIFICATE_VERIFY_FAILED`, проверьте доверенные сертификаты сети в среде сборки. Можно запустить только db и использовать локальный Python с настроенным доверием к сертификатам.
