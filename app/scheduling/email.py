"""Email sender interface and local console implementation."""
from abc import ABC, abstractmethod


class EmailSender(ABC):
    @abstractmethod
    def send_booking(self, recipient: str, start_at: str, end_at: str) -> None:
        raise NotImplementedError


class ConsoleEmailSender(EmailSender):
    def send_booking(self, recipient: str, start_at: str, end_at: str) -> None:
        print(f"INTERVIEW_EMAIL to={recipient} start={start_at} end={end_at}")
