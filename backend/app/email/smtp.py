import asyncio
import smtplib
from email.message import EmailMessage


class SMTPEmailSender:
    def __init__(
        self,
        *,
        host: str,
        port: int,
        from_email: str,
        username: str = "",
        password: str = "",
        use_tls: bool = True,
    ) -> None:
        self._host = host
        self._port = port
        self._from_email = from_email
        self._username = username
        self._password = password
        self._use_tls = use_tls

    def _send_sync(self, msg: EmailMessage) -> None:
        with smtplib.SMTP(self._host, self._port, timeout=10) as smtp:
            if self._use_tls:
                smtp.starttls()
            if self._username:
                smtp.login(self._username, self._password)
            smtp.send_message(msg)

    async def send_invitation(
        self,
        *,
        to_email: str,
        org_name: str,
        role: str,
        invite_token: str,
    ) -> None:
        msg = EmailMessage()
        msg["Subject"] = f"You are invited to {org_name} on MeetMind"
        msg["From"] = self._from_email
        msg["To"] = to_email
        msg.set_content(
            f"You have been invited to join {org_name} as {role}.\n"
            f"Use this invitation token in MeetMind: {invite_token}\n"
        )
        await asyncio.to_thread(self._send_sync, msg)
