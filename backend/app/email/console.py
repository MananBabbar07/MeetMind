import structlog

logger = structlog.get_logger(__name__)


class ConsoleEmailSender:
    async def send_invitation(
        self,
        *,
        to_email: str,
        org_name: str,
        role: str,
        invite_token: str,
    ) -> None:
        logger.info(
            "invitation_email_console",
            to_email=to_email,
            org_name=org_name,
            role=role,
            token_length=len(invite_token),
        )
