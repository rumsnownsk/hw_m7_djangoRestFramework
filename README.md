# LMS (учебный проект)

Django REST API с Celery и PostgreSQL, разворачивается через Docker Compose.

## Требования
Docker и Docker Compose (Docker Desktop на Windows/macOS).

## Запуск
1. Склонируйте репозиторий.
2. Создайте файл `.env` на основе `.env.example` и заполните переменные.
3. Выполните:
   ```docker compose up -d --build```
4. Примените миграции (в другом терминале):
   docker compose exec api python manage.py migrate
5. Создайте суперпользователя:
   docker compose exec api python manage.py createsuperuser

Приложение доступно на http://localhost:8000,
документация API — на http://localhost:8000/swagger/ .

## Остановка
docker compose down          # остановить контейнеры (данные сохранятся)
docker compose down -v       # остановить и удалить тома (база будет очищена!)
