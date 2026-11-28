"""Email sender interface and local/SMTP implementations."""
from abc import ABC, abstractmethod
import smtplib
from email.message import EmailMessage

from app.config import settings


class EmailSender(ABC):
    @abstractmethod
    def send_booking(self, recipient: str, start_at: str, end_at: str) -> None:
        raise NotImplementedError


class ConsoleEmailSender(EmailSender):
    def send_booking(self, recipient: str, start_at: str, end_at: str) -> None:
        print(f"INTERVIEW_EMAIL to={recipient} start={start_at} end={end_at}")


class GmailEmailSender(EmailSender):
    def send_booking(self, recipient: str, start_at: str, end_at: str) -> None:
        if not settings.gmail_user or not settings.gmail_app_password:
            raise RuntimeError("Gmail credentials are not configured")
        message = EmailMessage()
        message["Subject"] = "TawzeefAI interview booking"
        message["From"] = settings.gmail_user
        message["To"] = recipient
        message.set_content(f"Your interview is scheduled from {start_at} to {end_at}.")
        with smtplib.SMTP(settings.gmail_smtp_host, settings.gmail_smtp_port, timeout=30) as smtp:
            smtp.starttls()
            smtp.login(settings.gmail_user, settings.gmail_app_password)
            smtp.send_message(message)
