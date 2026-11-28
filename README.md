# Сайт кафедры ВТИСиТ

```sh
docker compose up --build -d
```

## Роли и доступ

Публичная регистрация отключена. Неавторизованный посетитель имеет доступ к главной, новостям и списку преподавателей с публичными карточками. Студент и преподаватель также видят личный кабинет. Администратор дополнительно управляет новостями, преподавателями и ролями. Существующий аккаунт с ролью guest сохраняет публичные права и может выйти из аккаунта.

Создание аккаунтов через локальную команду (пароль вводится интерактивно):

```sh
docker compose exec app python -m api.app.manage_auth admin --create --role admin
docker compose exec app python -m api.app.manage_auth student01 --create --role student
docker compose exec app python -m api.app.manage_auth teacher01 --create --role teacher
```

