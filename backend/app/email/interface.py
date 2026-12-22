from typing import Protocol


class EmailSender(Protocol):
    async def send_invitation(
        self,
        *,
        to_email: str,
        org_name: str,
        role: str,
        invite_token: str,
    ) -> None: ...
