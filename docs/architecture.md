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

## Hybrid data preparation approach

API receives only notification metadata, user_id, template_id, subject and context.
Worker fetches volatile user data from Auth Stub before rendering the message.
This keeps messages small and avoids storing duplicated user personal data in RabbitMQ.

## Event notification scenario

1. A cinema service sends an event to Notification API.
2. API stores the notification in PostgreSQL.
3. API publishes a message to RabbitMQ.
4. Worker consumes the message.
5. Worker fetches user data from Auth Stub.
6. Worker renders and sends the email.
7. Worker updates notification status.

## Broadcast scenario

1. A manager or service sends a list of user_ids to Notification API.
2. API creates one notification row per user.
3. API publishes one queue message per notification.
4. Workers process messages independently.

## Personalized scenario

1. API receives a list of personalized items.
2. Each item has user_id and personal context.
3. Worker merges user data and context.
4. Worker renders a personalized template.

## Failure handling

- If RabbitMQ is not ready, API and worker retry connections.
- If processing fails, worker marks notification as failed.
- Failed messages are rejected without requeue and go to DLQ.
- Already sent or skipped notifications are ignored by worker on duplicate delivery.