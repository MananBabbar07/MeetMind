from app.config import Settings
from app.email.console import ConsoleEmailSender
from app.email.fake import FakeEmailSender
from app.email.interface import EmailSender
from app.email.smtp import SMTPEmailSender


def build_email_sender(settings: Settings) -> EmailSender:
    if settings.email_backend == "smtp":
        return SMTPEmailSender(
            host=settings.smtp_host,
            port=settings.smtp_port,
            from_email=settings.smtp_from_email,
            username=settings.smtp_username,
            password=settings.smtp_password,
            use_tls=settings.smtp_use_tls,
        )
    if settings.email_backend == "fake":
        return FakeEmailSender()
    return ConsoleEmailSender()
