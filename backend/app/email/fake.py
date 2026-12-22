from dataclasses import dataclass


@dataclass(frozen=True)
class SentInvitation:
    to_email: str
    org_name: str
    role: str
    invite_token: str


class FakeEmailSender:
    def __init__(self) -> None:
        self.sent: list[SentInvitation] = []

    async def send_invitation(
        self,
        *,
        to_email: str,
        org_name: str,
        role: str,
        invite_token: str,
    ) -> None:
        self.sent.append(
            SentInvitation(
                to_email=to_email,
                org_name=org_name,
                role=role,
                invite_token=invite_token,
            )
        )
