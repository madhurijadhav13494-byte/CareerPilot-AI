from app.core.security import decode_token
from app.models.user import User
from app.services.oauth import GoogleOAuthService, GoogleUserInfo, get_google_oauth_service


def test_register_returns_15m_access_and_7d_refresh_tokens(client):
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": "jane.doe@example.com",
            "password": "SecurePassword123!",
            "confirm_password": "SecurePassword123!",
            "full_name": "Jane Doe",
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["token_type"] == "bearer"
    assert data["expires_in"] == 900
    assert data["user"]["email"] == "jane.doe@example.com"
    assert data["user"]["role"] == "candidate"

    access_claims = decode_token(data["access_token"])
    refresh_claims = decode_token(data["refresh_token"])
    assert access_claims["type"] == "access"
    assert access_claims["exp"] - access_claims["iat"] == 15 * 60
    assert refresh_claims["type"] == "refresh"
    assert refresh_claims["exp"] - refresh_claims["iat"] == 7 * 24 * 60 * 60


def test_register_password_mismatch_fails(client):
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": "mismatch@example.com",
            "password": "SecurePassword123!",
            "confirm_password": "DifferentPassword123!",
        },
    )
    assert resp.status_code == 422


def test_login_refresh_and_logout_session_lifecycle(client):
    client.post(
        "/api/v1/auth/register",
        json={
            "email": "session.user@example.com",
            "password": "SecurePassword123!",
            "confirm_password": "SecurePassword123!",
        },
    )

    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": "session.user@example.com", "password": "SecurePassword123!"},
    )
    assert login_resp.status_code == 200
    tokens = login_resp.json()

    me_resp = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {tokens['access_token']}"},
    )
    assert me_resp.status_code == 200
    assert me_resp.json()["email"] == "session.user@example.com"

    # Refresh rotates the refresh token
    refresh_resp = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert refresh_resp.status_code == 200
    new_tokens = refresh_resp.json()
    assert new_tokens["refresh_token"] != tokens["refresh_token"]

    # Reusing the old refresh token is rejected
    reuse_resp = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert reuse_resp.status_code == 401

    # Logout revokes the new refresh token
    logout_resp = client.post(
        "/api/v1/auth/logout",
        json={"refresh_token": new_tokens["refresh_token"]},
        headers={"Authorization": f"Bearer {new_tokens['access_token']}"},
    )
    assert logout_resp.status_code == 200

    after_logout = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": new_tokens["refresh_token"]},
    )
    assert after_logout.status_code == 401


def test_email_verification_and_password_reset(client, db_session):
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "verify.me@example.com",
            "password": "OldPassword123!",
            "confirm_password": "OldPassword123!",
        },
    )
    assert reg.status_code == 201
    user = db_session.query(User).filter(User.email == "verify.me@example.com").first()
    assert user.is_email_verified is False
    assert user.email_verification_token

    verify_resp = client.post(
        "/api/v1/auth/verify-email",
        json={"token": user.email_verification_token},
    )
    assert verify_resp.status_code == 200
    db_session.refresh(user)
    assert user.is_email_verified is True

    req_reset = client.post(
        "/api/v1/auth/password-reset/request",
        json={"email": "verify.me@example.com"},
    )
    assert req_reset.status_code == 200
    db_session.refresh(user)
    assert user.password_reset_token

    confirm_reset = client.post(
        "/api/v1/auth/password-reset/confirm",
        json={
            "token": user.password_reset_token,
            "new_password": "NewPassword456!",
            "confirm_password": "NewPassword456!",
        },
    )
    assert confirm_reset.status_code == 200

    old_login = client.post(
        "/api/v1/auth/login",
        json={"email": "verify.me@example.com", "password": "OldPassword123!"},
    )
    assert old_login.status_code == 401

    new_login = client.post(
        "/api/v1/auth/login",
        json={"email": "verify.me@example.com", "password": "NewPassword456!"},
    )
    assert new_login.status_code == 200


def test_google_oauth_creates_and_links_user(client):
    class StubGoogleOAuthService(GoogleOAuthService):
        def exchange_code(self, code: str, redirect_uri: str | None = None) -> GoogleUserInfo:
            assert code == "valid-google-code"
            return GoogleUserInfo(
                sub="google-sub-12345",
                email="oauth.candidate@example.com",
                name="OAuth Candidate",
                email_verified=True,
                access_token="google-oauth-access-token",
            )

    client.app.dependency_overrides[get_google_oauth_service] = lambda: StubGoogleOAuthService()
    try:
        resp = client.post(
            "/api/v1/auth/oauth/google",
            json={"code": "valid-google-code"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["user"]["email"] == "oauth.candidate@example.com"
        assert data["user"]["role"] == "candidate"
        assert data["user"]["is_email_verified"] is True
        assert data["access_token"]
        assert data["refresh_token"]

        # Second login links existing user without duplicating
        resp2 = client.post(
            "/api/v1/auth/oauth/google",
            json={"code": "valid-google-code"},
        )
        assert resp2.status_code == 200
        assert resp2.json()["user"]["id"] == data["user"]["id"]
    finally:
        client.app.dependency_overrides.pop(get_google_oauth_service, None)
