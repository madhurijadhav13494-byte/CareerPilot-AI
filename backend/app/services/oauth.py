from dataclasses import dataclass

import httpx
from fastapi import HTTPException, status

from app.core.config import get_settings

GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://www.googleapis.com/oauth2/v3/userinfo"


@dataclass
class GoogleUserInfo:
    sub: str
    email: str
    name: str | None
    email_verified: bool
    access_token: str


class GoogleOAuthService:
    """Exchanges Google OAuth authorization codes for verified user identity."""

    def exchange_code(self, code: str, redirect_uri: str | None = None) -> GoogleUserInfo:
        settings = get_settings()
        if not settings.GOOGLE_CLIENT_ID or not settings.GOOGLE_CLIENT_SECRET:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Google OAuth is not configured on the server",
            )

        effective_redirect = redirect_uri or settings.GOOGLE_REDIRECT_URI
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
                        detail="Failed to exchange Google OAuth authorization code",
                    )
                token_data = token_resp.json()
                oauth_access_token = token_data.get("access_token")
                if not oauth_access_token:
                    raise HTTPException(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        detail="Google OAuth response did not include an access token",
                    )

                userinfo_resp = client.get(
                    GOOGLE_USERINFO_URL,
                    headers={"Authorization": f"Bearer {oauth_access_token}"},
                )
                if userinfo_resp.status_code != 200:
                    raise HTTPException(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        detail="Failed to fetch Google user profile",
                    )
                profile = userinfo_resp.json()
        except httpx.HTTPError as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Error communicating with Google OAuth provider",
            ) from exc

        email = profile.get("email")
        sub = profile.get("sub")
        if not email or not sub:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Google user profile missing required identity fields",
            )

        return GoogleUserInfo(
            sub=sub,
            email=email,
            name=profile.get("name"),
            email_verified=bool(profile.get("email_verified", False)),
            access_token=oauth_access_token,
        )


def get_google_oauth_service() -> GoogleOAuthService:
    return GoogleOAuthService()
