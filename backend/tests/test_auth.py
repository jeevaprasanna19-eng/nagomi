"""Authentication, Argon2id hashing, session revocation, rate limits, and reset flow tests."""

from app.models.user import User
from tests.conftest import auth_headers, register_user


def test_register_and_argon2id_hashing(test_env):
    client = test_env["client"]
    SessionLocal = test_env["session_factory"]

    data = register_user(client, email="kenji@example.com", full_name="Kenji Tanaka")
    assert data["user"]["email"] == "kenji@example.com"
    assert data["access_token"]

    # Ensure plaintext password is never stored and Argon2id is used
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == "kenji@example.com").first()
        assert user is not None
        assert user.password_hash.startswith("$argon2id$")
        assert "StrongPass!123" not in user.password_hash
    finally:
        db.close()


def test_register_duplicate_email_and_validation(test_env):
    client = test_env["client"]
    register_user(client, email="dup@example.com")

    dup_res = client.post(
        "/api/auth/register",
        json={
            "full_name": "Duplicate",
            "email": "dup@example.com",
            "password": "StrongPass!123",
            "confirm_password": "StrongPass!123",
            "accept_terms": True,
        },
    )
    assert dup_res.status_code == 409

    weak_res = client.post(
        "/api/auth/register",
        json={
            "full_name": "Weak User",
            "email": "weak@example.com",
            "password": "password",
            "confirm_password": "password",
            "accept_terms": True,
        },
    )
    assert weak_res.status_code == 400

    terms_res = client.post(
        "/api/auth/register",
        json={
            "full_name": "No Terms",
            "email": "noterms@example.com",
            "password": "StrongPass!123",
            "confirm_password": "StrongPass!123",
            "accept_terms": False,
        },
    )
    assert terms_res.status_code == 400


def test_login_invalid_password_rate_limit_and_logout(test_env):
    client = test_env["client"]
    register_user(client, email="rate@example.com")

    # Wrong password attempts up to configured limit (5)
    for _ in range(5):
        bad = client.post(
            "/api/auth/login",
            json={"email": "rate@example.com", "password": "WrongPassword!1", "remember_me": False},
        )
        assert bad.status_code == 401

    # Next attempt must trigger 429 rate limit
    limited = client.post(
        "/api/auth/login",
        json={"email": "rate@example.com", "password": "StrongPass!123", "remember_me": False},
    )
    assert limited.status_code == 429
    assert "Retry-After" in limited.headers

    # Clear and test valid login + remember_me + logout revocation
    from app.core.security import rate_limiter

    rate_limiter.clear_all()
    ok = client.post(
        "/api/auth/login",
        json={"email": "rate@example.com", "password": "StrongPass!123", "remember_me": True},
    )
    assert ok.status_code == 200
    token = ok.json()["access_token"]

    me = client.get("/api/auth/me", headers=auth_headers(token))
    assert me.status_code == 200
    assert me.json()["email"] == "rate@example.com"

    logout_res = client.post("/api/auth/logout", headers=auth_headers(token))
    assert logout_res.status_code == 200

    # Revoked token must fail on protected route
    me_after = client.get("/api/auth/me", headers=auth_headers(token))
    assert me_after.status_code == 401


def test_protected_endpoints_require_auth(test_env):
    client = test_env["client"]
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/conversations").status_code == 401
    assert client.get("/api/memories").status_code == 401
    assert client.get("/api/settings").status_code == 401


def test_password_reset_workflow_and_session_invalidation(test_env):
    client = test_env["client"]
    reg = register_user(client, email="reset@example.com")
    old_token = reg["access_token"]

    forgot = client.post("/api/auth/forgot-password", json={"email": "reset@example.com"})
    assert forgot.status_code == 200
    reset_token = forgot.json()["reset_token"]
    assert reset_token

    reset = client.post(
        "/api/auth/reset-password",
        json={
            "token": reset_token,
            "new_password": "NewStrongPass!456",
            "confirm_password": "NewStrongPass!456",
        },
    )
    assert reset.status_code == 200

    # Old session must be revoked after password reset
    assert client.get("/api/auth/me", headers=auth_headers(old_token)).status_code == 401

    # Old password fails, new password succeeds
    old_login = client.post(
        "/api/auth/login",
        json={"email": "reset@example.com", "password": "StrongPass!123", "remember_me": False},
    )
    assert old_login.status_code == 401

    new_login = client.post(
        "/api/auth/login",
        json={"email": "reset@example.com", "password": "NewStrongPass!456", "remember_me": False},
    )
    assert new_login.status_code == 200
