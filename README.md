Сссылка на репозиторий - https://github.com/tramori21/notifications_sprint_1_team1

# Notification Service

Локальная индивидуальная версия сервиса нотификаций для онлайн-кинотеатра.

## Что сделано

- API принимает заявки на уведомления и публикует их в RabbitMQ.
- Worker забирает сообщения из очереди, получает данные пользователя из Auth-сервиса и отправляет email.
- История уведомлений хранится в PostgreSQL.
- Миграции схемы выполняются через Alembic.
- Для неуспешно обработанных сообщений настроена Dead Letter Queue.
- Есть единая шаблонизация писем через Jinja2.
- Поддержаны три сценария: фиксированное событие, массовая рассылка, персонализированная рассылка.
- API защищён service-token через заголовок X-Service-Token.

## Индивидуальная версия

В индивидуальной версии реализованы обязательные пункты:

1. Сам сервис нотификаций.
2. Worker для обработки сообщений из очереди.

Админ-панель, WebSocket-сервер и сервис сокращения ссылок не реализуются в этой версии.

## Подготовка окружения

Перед запуском создайте .env из .env.example:

copy .env.example .env

Файл .env не добавляется в репозиторий.

## Архитектура

Клиентский или внутренний сервис отправляет заявку в Notification API.
API сохраняет уведомление в PostgreSQL со статусом queued.
API публикует сообщение в RabbitMQ.
Worker читает сообщение из очереди notifications.email.
Worker получает пользовательские данные из Auth-сервиса по user_id.
Worker переводит уведомление в sending перед отправкой.
Worker рендерит HTML-письмо по template_id.
Worker отправляет email через SMTP.
Worker обновляет статус уведомления на sent, skipped или failed.

## API

Для защищённых ручек нужен заголовок X-Service-Token.

POST /api/v1/notifications/events

Принимает фиксированное событие, например регистрацию пользователя.

POST /api/v1/notifications/broadcast

Создаёт одинаковые уведомления для списка пользователей.

POST /api/v1/notifications/personal

Создаёт персонализированные уведомления для списка пользователей.

GET /api/v1/notifications/{notification_id}

Возвращает состояние уведомления.

GET /health

Проверяет состояние API.

## Локальные адреса

- API docs: http://localhost:8000/docs
- Auth Stub docs: http://localhost:8001/docs
- RabbitMQ UI: http://localhost:15672
- MailHog UI: http://localhost:8025

## Запуск

docker compose up -d --build

## Проверка

powershell -ExecutionPolicy Bypass -File .\scripts\final_check.ps1

## Гарантии и отказоустойчивость

- RabbitMQ exchange и queue создаются как durable.
- Сообщения публикуются с delivery_mode persistent.
- Worker использует retry при подключении к RabbitMQ.
- Для ошибочных сообщений используется DLQ notifications.email.dlq.
- Worker не отправляет повторно уведомления со статусом sent, skipped или sending.
- При ошибке публикации API переводит уведомление в pending_publish.
- При 404 от Auth уведомление переводится в skipped.
- При временной ошибке Auth сообщение возвращается в очередь.
- У сервисов в docker-compose указан restart: unless-stopped.

## Масштабирование

Worker можно масштабировать горизонтально, запуская несколько экземпляров.
RabbitMQ распределит сообщения между consumers с учётом prefetch_count.
API и worker разделены, поэтому нагрузку на приём заявок и отправку писем можно масштабировать независимо.
