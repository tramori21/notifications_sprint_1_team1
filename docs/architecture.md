# Architecture

## Functional requirements

- Receive notification creation requests from other cinema services.
- Send notifications for fixed events.
- Send the same message to multiple users.
- Send personalized messages.
- Store notification delivery history.
- Use templates for generated emails.
- Respect user notification settings.

## Non-functional requirements

- Instant notifications should be processed within a few minutes.
- Failed messages should not be lost.
- The system should be horizontally scalable.
- Notification API should not send emails directly.
- Worker should fetch user data by user_id.
- API should accept calls only from trusted internal services.

## Data flow

1. API receives user_id, template_id, subject and context.
2. API creates notification rows in PostgreSQL.
3. API publishes persistent messages to RabbitMQ.
4. Worker consumes messages from RabbitMQ.
5. Worker fetches user data from Auth.
6. Worker renders email template.
7. Worker sends email through SMTP.
8. Worker updates notification status.

## Schema management

The runtime services do not create database tables.
Alembic migrations are executed by the migrator service before API and worker start.

## Failure handling

- Failed publish changes notification status to pending_publish.
- Deleted user changes notification status to skipped.
- Temporary Auth error returns message to queue.
- Processing error moves message to DLQ.
- Already sent, skipped or sending notifications are ignored on duplicate delivery.