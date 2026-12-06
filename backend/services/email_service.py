"""Outgoing email. Uses SMTP when configured; otherwise logs the message (dev only)."""
import logging
import smtplib
from email.message import EmailMessage

from backend.core.config import get_settings

logger = logging.getLogger("mindpulse.email")


def send_email(to: str, subject: str, body: str) -> None:
    s = get_settings()
    if not s.smtp_host:
        if s.is_production:
            logger.error("SMTP_HOST is not configured; email to a user was NOT sent")
        else:
            logger.warning("SMTP not configured. Email to %s\nSubject: %s\n%s", to, subject, body)
        return

    message = EmailMessage()
    message["From"] = s.mail_from
    message["To"] = to
    message["Subject"] = subject
    message.set_content(body)
    try:
        with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=10) as smtp:
            if s.smtp_use_tls:
                smtp.starttls()
            if s.smtp_username:
                smtp.login(s.smtp_username, s.smtp_password)
            smtp.send_message(message)
    except (smtplib.SMTPException, OSError):
        # Never fail the API call (or leak whether an account exists) because mail is down.
        logger.exception("Failed to send email")


def send_password_reset(to: str, name: str, token: str) -> None:
    s = get_settings()
    link = f"{s.frontend_url}/reset-password?token={token}"
    send_email(
        to,
        "Reset your MindPulse AI password",
        f"Hi {name},\n\nUse this link to choose a new password "
        f"(valid for {s.reset_token_minutes} minutes):\n{link}\n\n"
        "If you didn't request this, you can ignore this email.",
    )


def send_verification(to: str, name: str, token: str) -> None:
    s = get_settings()
    link = f"{s.frontend_url}/verify-email?token={token}"
    send_email(
        to,
        "Verify your MindPulse AI email",
        f"Hi {name},\n\nConfirm your email address:\n{link}\n\n"
        f"The link is valid for {s.verify_token_hours} hours.",
    )
