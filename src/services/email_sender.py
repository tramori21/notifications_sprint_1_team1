from email.message import EmailMessage

import aiosmtplib

from src.core.config import settings


async def send_email(*, to: str, subject: str, html: str) -> None:
    message = EmailMessage()
    message["From"] = settings.email_from
    message["To"] = to
    message["Subject"] = subject
    message.set_content("Ваш почтовый клиент не поддерживает HTML.")
    message.add_alternative(html, subtype="html")

    await aiosmtplib.send(
        message,
        hostname=settings.smtp_host,
        port=settings.smtp_port,
    )
