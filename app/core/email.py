import smtplib
from email.message import EmailMessage

from app.core.config import settings


class SmtpDisabledError(RuntimeError):
    """Raised when something tries to use SMTP while demo mode is on."""


def send_smtp(to: str, subject: str, text: str, html: str | None = None) -> None:
    # Second line of defence: the demo must never send real e-mail.
    if settings.DEMO_MODE:
        raise SmtpDisabledError("SMTP is disabled in demo mode")

    message = EmailMessage()
    message["From"] = settings.MAIL_FROM
    message["To"] = to
    message["Subject"] = subject
    message.set_content(text)
    if html:
        message.add_alternative(html, subtype="html")

    with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as smtp:
        smtp.send_message(message)
