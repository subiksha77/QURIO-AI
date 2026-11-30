import json
import urllib.error
import urllib.request
from urllib.parse import quote

from fastapi import HTTPException

from . import config


def send_password_reset(email: str, token: str) -> bool:
    if config.EMAIL_PROVIDER != "sendgrid" or not config.EMAIL_API_KEY or not config.EMAIL_FROM:
        raise HTTPException(status_code=503, detail="Password reset email is not configured.")
    link = f"{config.RESET_PASSWORD_URL}?token={quote(token)}"
    payload = {
        "personalizations": [{"to": [{"email": email}]}],
        "from": {"email": config.EMAIL_FROM},
        "subject": "Reset your QURIO AI password",
        "content": [{"type": "text/plain", "value": f"Use this one-time link within 30 minutes: {link}"}],
    }
    request = urllib.request.Request(
        "https://api.sendgrid.com/v3/mail/send",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": f"Bearer {config.EMAIL_API_KEY}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=15):
            return True
    except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError) as error:
        return False
