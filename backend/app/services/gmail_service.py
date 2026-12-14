import base64
from dataclasses import dataclass
from email.message import EmailMessage
from urllib.parse import urlencode

import httpx
from fastapi import HTTPException, status

from app.core.config import get_settings

GOOGLE_AUTH_BASE_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://www.googleapis.com/oauth2/v3/userinfo"
GMAIL_SEND_URL = "https://gmail.googleapis.com/gmail/v1/users/me/messages/send"

GMAIL_SCOPES = [
    "openid",
    "email",
    "profile",
    "https://www.googleapis.com/auth/gmail.send",
]


@dataclass
class GmailOAuthResult:
    sub: str
    email: str
    access_token: str
    refresh_token: str | None
    scopes: list[str]


class GmailOAuthService:
    """Handles Gmail OAuth authorization and Gmail API message dispatch."""

    def build_authorization_url(self, redirect_uri: str | None = None) -> tuple[str, str, bool]:
        settings = get_settings()
        effective_redirect = redirect_uri or f"{settings.FRONTEND_URL.rstrip('/')}/outreach"
        configured = bool(settings.GOOGLE_CLIENT_ID and settings.GOOGLE_CLIENT_SECRET)
        params = urlencode(
            {
                "client_id": settings.GOOGLE_CLIENT_ID or "unconfigured-google-client-id",
                "redirect_uri": effective_redirect,
                "response_type": "code",
                "scope": " ".join(GMAIL_SCOPES),
                "access_type": "offline",
                "prompt": "consent",
            }
        )
        return f"{GOOGLE_AUTH_BASE_URL}?{params}", effective_redirect, configured

    def exchange_code(self, code: str, redirect_uri: str | None = None) -> GmailOAuthResult:
        settings = get_settings()
        if not settings.GOOGLE_CLIENT_ID or not settings.GOOGLE_CLIENT_SECRET:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Google OAuth is not configured on the server",
            )

        effective_redirect = redirect_uri or f"{settings.FRONTEND_URL.rstrip('/')}/outreach"
        try:
            with httpx.Client(timeout=10.0) as client:
                token_resp = client.post(
                    GOOGLE_TOKEN_URL,
                    data={
                        "code": code,
                        "client_id": settings.GOOGLE_CLIENT_ID,
                        "client_secret": settings.GOOGLE_CLIENT_SECRET,
                        "redirect_uri": effective_redirect,
                        "grant_type": "authorization_code",
                    },
                )
                if token_resp.status_code != 200:
                    raise HTTPException(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        detail="Failed to exchange Gmail OAuth authorization code",
                    )
                token_data = token_resp.json()
                access_token = token_data.get("access_token")
                if not access_token:
                    raise HTTPException(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        detail="Gmail OAuth response did not include an access token",
                    )

                userinfo_resp = client.get(
                    GOOGLE_USERINFO_URL,
                    headers={"Authorization": f"Bearer {access_token}"},
                )
                if userinfo_resp.status_code != 200:
                    raise HTTPException(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        detail="Failed to fetch Gmail account profile",
                    )
                profile = userinfo_resp.json()
        except httpx.HTTPError as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Error communicating with Google Gmail OAuth provider",
            ) from exc

        email = profile.get("email")
        sub = profile.get("sub")
        if not email or not sub:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Google profile missing required email or subject fields",
            )

        scope_str = token_data.get("scope", "")
        scopes = scope_str.split() if scope_str else list(GMAIL_SCOPES)
        return GmailOAuthResult(
            sub=sub,
            email=email,
            access_token=access_token,
            refresh_token=token_data.get("refresh_token"),
            scopes=scopes,
        )

    def send_message(
        self,
        *,
        access_token: str,
        sender_email: str,
        recipient_email: str,
        subject: str,
        body_text: str,
        attachment_bytes: bytes | None = None,
        attachment_filename: str | None = None,
        attachment_mime: tuple[str, str] = ("application", "pdf"),
    ) -> str:
        msg = EmailMessage()
        msg["From"] = sender_email
        msg["To"] = recipient_email
        msg["Subject"] = subject
        msg.set_content(body_text)

        if attachment_bytes and attachment_filename:
            maintype, subtype = attachment_mime
            msg.add_attachment(
                attachment_bytes,
                maintype=maintype,
                subtype=subtype,
                filename=attachment_filename,
            )

        raw = base64.urlsafe_b64encode(msg.as_bytes()).decode("ascii")
        try:
            with httpx.Client(timeout=15.0) as client:
                resp = client.post(
                    GMAIL_SEND_URL,
                    headers={"Authorization": f"Bearer {access_token}"},
                    json={"raw": raw},
                )
                if resp.status_code not in (200, 201):
                    raise HTTPException(
                        status_code=status.HTTP_502_BAD_GATEWAY,
                        detail=f"Gmail API dispatch failed with status {resp.status_code}",
                    )
                data = resp.json()
        except httpx.HTTPError as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Error communicating with Gmail API",
            ) from exc

        return str(data.get("id") or "gmail-sent")

    def has_thread_reply(self, *, access_token: str, thread_id: str) -> bool:
        """Check Gmail API thread for any reply beyond the initial sent message."""
        if not access_token or not thread_id:
            return False
        url = f"https://gmail.googleapis.com/gmail/v1/users/me/threads/{thread_id}"
        try:
            with httpx.Client(timeout=10.0) as client:
                resp = client.get(url, headers={"Authorization": f"Bearer {access_token}"})
                if resp.status_code != 200:
                    return False
                data = resp.json()
                messages = data.get("messages") or []
                return len(messages) > 1
        except httpx.HTTPError:
            return False


def get_gmail_oauth_service() -> GmailOAuthService:
    return GmailOAuthService()
