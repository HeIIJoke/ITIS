# HTTP API ITIS

[README](../README.md) · [Запуск](setup.md) · [Компоненты](architecture.md) · [Роли и обслуживание](admin-guide.md)

Базовый URL — `http://localhost:8080/api`. В таблицах указаны пути от корня сайта с уже включённым `/api`. Адрес рабочего сервера — [TODO: уточнить у команды].

FastAPI публикует [Swagger UI](http://localhost:8080/docs), [ReDoc](http://localhost:8080/redoc) и [OpenAPI JSON](http://localhost:8080/openapi.json). В Swagger раскройте операцию, нажмите **Try it out**, задайте параметры и нажмите **Execute**. Для защищённых запросов после входа вставьте значение access_token в **Authorize**.

## Как читать примеры

В таблицах приведены примеры запросов и успешных ответов для всех 33 операций. Имена, даты, идентификаторы и пароли иллюстративные. Каждая строка — самостоятельный сценарий. Замените числа в URL существующими ID. Запросы изменения данных выполняйте на тестовой БД.

- Объект в столбце тела передаётся как `application/json`. В строках с пометкой «форма» используйте `multipart/form-data`, по одному полю на значение. Запись `@work.pdf` обозначает файл. Прочерк означает отсутствие тела.
- Ответы API — JSON, кроме 204. Именованные образцы ниже показывают полный объект ответа. Время и даты сериализуются строками.
- Публичные запросы не требуют заголовка. Для остальных передавайте `Authorization: Bearer <access_token>`, если отдельно не указана cookie.

| Код | Значение в проекте |
|---|---|
| 200, 201, 204 | Успех, создание, успех без тела соответственно |
| 400 | Неподходящий файл, неизвестная категория или ошибка сохранения преподавателя |
| 401 | Неверные данные входа, отсутствующая или истёкшая сессия |
| 403 | Недостаточно прав либо отклонён Origin |
| 404 | Нет записи или неизвестен путь GET в /api |
| 405 | Метод не поддерживается |
| 409 | Занятый логин или конфликт при сохранении расписания |
| 422 | Ошибка проверки параметров, тела или ссылок занятия |
| 500 | Внутренняя ошибка, например при чтении БД |

Обработчики HTTPException возвращают, например, `{"detail":"Новость не найдена"}`. При стандартной валидации FastAPI detail содержит массив с loc, msg и type. Необработанная ошибка сервера может вернуть текст.

## Проверка и авторизация

| Запрос | Тело или условие | Ответ |
|---|---|---|
| `GET /api/check` | — | 200 `{"status":"ok"}` |
| `POST /api/auth/login` | `{"login":"student01","password":"ExampleOnly123!"}` | 200 `{"access_token":"<JWT>","token_type":"bearer"}` и Set-Cookie |
| `POST /api/auth/refresh` | Cookie itis_refresh | 200 `{"access_token":"<новый JWT>","token_type":"bearer"}` |
| `GET /api/auth/me` | Bearer любого активного пользователя | 200 `{"login":"student01","role":"student"}` |
| `POST /api/auth/logout` | Bearer или cookie для отзыва сессии | 204 без тела |

JWT подписывается HS256 и действует до 15 минут в пределах семидневной сессии. Cookie `itis_refresh` имеет HttpOnly, SameSite=Strict, путь /api/auth и настраиваемый Secure. Для /api/auth при наличии Origin требуется точное совпадение с AUTH_ORIGIN или origin запроса. При выходе Bearer имеет приоритет над cookie. Сессия проверяется в БД вместе с активностью аккаунта. Регистрации через публичное API нет.

Пример для Bash с существующим аккаунтом. Замените данные входа и скопируйте токен из первого ответа. Файл cookie содержит секрет и должен храниться приватно.

```bash
curl -c cookies.txt -H 'Content-Type: application/json' -d '{"login":"student01","password":"ExampleOnly123!"}' http://localhost:8080/api/auth/login
curl -H 'Authorization: Bearer <JWT>' http://localhost:8080/api/auth/me
curl -b cookies.txt -X POST http://localhost:8080/api/auth/refresh
curl -b cookies.txt -X POST -i http://localhost:8080/api/auth/logout
```

## Аккаунты

Все операции требуют admin. Параметр login в URL передаётся в query. При создании логин содержит 3–50 символов, пароль — 12–128. Допустимые роли через API — guest, student, teacher. Права администратора меняются через manage_auth.

| Запрос | JSON | Ответ |
|---|---|---|
| `GET /api/admin/users?login=anna` | — | 200 `{"login":"anna","role":"student"}` |
| `GET /api/admin/users/list` | — | 200 `[{"login":"admin","role":"admin","is_active":true}]` |
| `POST /api/admin/users` | `{"login":"anna","password":"ExampleOnly123!","role":"student"}` | 201 `{"login":"anna","role":"student","is_active":true}` |
| `PATCH /api/admin/users/role?login=anna` | `{"role":"teacher"}` | 200 `{"login":"anna","role":"teacher"}` |
| `PATCH /api/admin/users/state?login=anna` | `{"is_active":false}` | 200 `{"login":"anna","role":"student","is_active":false}` |

## Новости

Чтение публичное. Для POST и PUT нужен admin. В ленте page ≥ 1, page_size от 1 до 50, по умолчанию 6. Необязательный category_id ≥ 1. Последнее событие в выборке занимает первое место на первой странице.

| Запрос | Форма | Ответ |
|---|---|---|
| `GET /api/news?page=1&page_size=6&category_id=2` | — | 200 `{"items":[],"total":0,"page":1,"page_size":6,"total_pages":0,"featured_event_id":null}` |
| `GET /api/news/categories` | — | 200 `[{"id":1,"name":"События"}]` |
| `GET /api/news/{news_id}` → `/api/news/5` | — | 200 объект новости ниже |
| `POST /api/news` | `title=Семинар`, `content=Начало в 10 часов`, `category_id=1`, `is_event=true` | 201 объект новости ниже |
| `PUT /api/news/{news_id}` → `/api/news/5` | `title=Семинар`, `content=Начало в 11 часов`, `category_id=1`, `is_event=true`, `remove_image=true` | 200 `{"id":5,"message":"Новость обновлена"}` |

Объект новости, также элемент items:

```json
{"id":5,"title":"Семинар","content":"Начало в 10 часов","category_id":1,"category":"События","publish_date":"2026-03-10T09:00:00","image_url":null,"is_event":true}
```

В обеих формах обязательны title (5–150), content (от 10) и category_id. Флаг is_event по умолчанию false. Поле image допускает JPG/JPEG, PNG или WEBP до 5 МиБ. В PUT новый файл имеет приоритет перед remove_image. DELETE для новостей отсутствует.

## Преподаватели

Первые две операции публичные, остальные требуют admin.

| Запрос | Форма | Ответ |
|---|---|---|
| `GET /api/teachers/public` | — | 200 `[]` при пустом списке, иначе массив публичных карточек |
| `GET /api/teachers/public/{teacher_id}` → `/api/teachers/public/7` | — | 200 публичная карточка ниже |
| `GET /api/teachers` | — | 200 `[]` при пустом списке, иначе массив полных карточек |
| `GET /api/teachers/positions` | — | 200 `[{"id":1,"name":"Доцент"}]` |
| `GET /api/teachers/{teacher_id}` → `/api/teachers/7` | — | 200 полная карточка ниже |
| `POST /api/teachers` | `last_name=Орлова`, `first_name=Анна` | 201 полная карточка ниже |
| `PATCH /api/teachers/{teacher_id}` → `/api/teachers/7` | `first_name=Анна` | 200 полная карточка после изменения имени на Анна |
| `DELETE /api/teachers/{teacher_id}` → `/api/teachers/7` | — | 204 без тела |

Публичная карточка:

```json
{"id":7,"last_name":"Орлова","first_name":"Анна","middle_name":null,"position_id":null,"position_name":null,"degree":0,"academic_title":0,"bio":null,"image_url":null}
```

Полная карточка:

```json
{"id":7,"last_name":"Орлова","first_name":"Анна","middle_name":null,"position_id":null,"position_name":null,"degree":0,"academic_title":0,"bio":null,"image_url":null,"email":null,"phone":null,"hire_date":null,"dismissal_date":null}
```

При создании обязательны фамилия и имя. Остальные поля полной карточки, кроме id, position_name и image_url, можно передавать в форме. Фото передавайте как file, даты — YYYY-MM-DD. Для degree значения 0/1/2 означают отсутствие степени, кандидата или доктора, для academic_title — отсутствие звания, доцента или профессора. PATCH пропускает значения None. Название должности подставляется при публичном чтении.

## Расписание

Для групп, времени и чтения расписания нужны student, teacher или admin. Список предметов здесь и сохранение доступны только admin.

| Запрос | JSON | Ответ |
|---|---|---|
| `GET /api/groups` | — | 200 `[{"id":1,"name":"ИТ-21"}]` |
| `GET /api/class-times` | — | 200 `[{"id":1,"lesson_number":1,"start_time":"09:00:00","end_time":"10:30:00"}]` |
| `GET /api/subjects` | — | 200 `[{"id":2,"name":"Базы данных","semester":3}]` |
| `GET /api/schedules?group_id=1` | — | 200 массив занятий ниже |
| `POST /api/schedules/save/{group_id}` → `/api/schedules/save/1` | объект сохранения ниже | 200 `{"status":"ok"}` |

Пример чтения для обязательного group_id:

```json
[{"id":9,"group_id":1,"subject_id":2,"teacher_id":7,"class_time_id":1,"day_of_week":"Среда","week_type":"all","room":"201","lesson_type":"Лекция","notes":null,"subject_name":"Базы данных","teacher_name":"Орлова Анна"}]
```

Перенос единственного занятия в другую аудиторию:

```json
{
  "original_ids": [9],
  "lessons": [
    {"id":9,"subject_id":2,"teacher_id":7,"class_time_id":1,"day_of_week":"Среда","week_type":"all","room":"202","lesson_type":"Лекция","notes":null}
  ]
}
```

**Передавайте весь состав группы.** original_ids должен совпасть с набором ID из БД. Пропущенные в lessons занятия удаляются вместе с заменами. Для новой пары опустите id. Повторный или чужой ID даёт 409. В каждом массиве до 1000 элементов. Обязательны три положительные ссылки, день от «Понедельник» до «Суббота» и week_type из all, odd, even. Лимиты room, lesson_type, notes — 20, 50, 255 символов.

## Учебные материалы

| Запрос | Доступ и форма | Ответ |
|---|---|---|
| `GET /api/materials/subjects` | Все | 200 `[{"id":2,"name":"Базы данных"}]` |
| `GET /api/materials?page=1&page_size=8&subject_id=2&status=approved` | Все | 200 `{"items":[],"total":0,"page":1,"page_size":8,"total_pages":0,"pending_count":1}` |
| `POST /api/materials` | student, `title=Запросы`, `subject_id=2`, `work_type=Конспект`, `file=@work.pdf` | 201 `{"id":3,"status":"pending"}` |
| `PATCH /api/materials/{material_id}/approve` → `/api/materials/3/approve` | admin, без тела | 200 `{"id":3,"status":"approved"}` |
| `DELETE /api/materials/{material_id}` → `/api/materials/3` | admin, без тела | 200 `{"detail":"Материал отклонен и удален"}` |

Для очереди используйте `GET /api/materials?status=pending` с правами admin. Остальные значения дают approved. Фильтры subject_id ≥ 1 и work_type необязательны. Номер страницы начинается с 1, размер 1–50, по умолчанию 8. pending_count учитывает всю очередь. Пример элемента items:

```json
{"id":3,"title":"Запросы","description":null,"work_type":"Конспект","file_url":"/uploads/materials/0123456789abcdef0123456789abcdef.pdf","original_filename":"work.pdf","status":"pending","created_at":"2026-03-10T09:00:00","subject_name":"Базы данных","author_name":"student01"}
```

В форме обязательны все четыре показанных поля. Заголовок от 3 до 150 символов, description необязателен. Допускаются PDF, DOC, DOCX, ZIP, RAR, 7Z до 20 МиБ. Пример Bash:

```bash
curl -H 'Authorization: Bearer <JWT>' -F 'title=Запросы' -F subject_id=2 -F 'work_type=Конспект' -F 'file=@work.pdf' http://localhost:8080/api/materials
```

## Выдача файлов вне схемы API

- `GET /assets/{path:path}`, например `/assets/data/faq.json`, возвращает файл из frontend (200, массив FAQ). `GET /uploads/{path}` отдаёт загруженный файл, например изображение по image_url, либо 404.
- `GET /{path:path}` отдаёт существующий файл или HTML оболочки, например `GET /about` → 200 HTML. Для неизвестного GET `/api/example` ответ 404 `{"detail":"API endpoint not found"}`.
- `GET /schedule.html` и `GET /schedule-edit.html` перенаправляют с кодом 307 на /schedule и /schedule/edit соответственно, сохраняя query.
