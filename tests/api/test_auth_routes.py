import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_auth_register_login_me_refresh_and_logout(api_client: AsyncClient) -> None:
    payload = {"email": "user@nexus.ai", "password": "StrongPassword123!"}

    register_res = await api_client.post("/api/v1/auth/register", json=payload)
    assert register_res.status_code == 201
    assert register_res.json()["email"] == "user@nexus.ai"

    # Duplicate email should fail with 409
    dup_res = await api_client.post("/api/v1/auth/register", json=payload)
    assert dup_res.status_code == 409

    # Login sets access token and refresh cookie
    login_res = await api_client.post("/api/v1/auth/login", json=payload)
    assert login_res.status_code == 200
    access_token = login_res.json()["access_token"]
    initial_cookie = login_res.cookies.get("nexus_refresh_token")
    assert initial_cookie

    # /me requires Bearer token
    unauth_res = await api_client.get("/api/v1/auth/me")
    assert unauth_res.status_code == 401

    me_res = await api_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    assert me_res.status_code == 200
    assert me_res.json()["email"] == "user@nexus.ai"

    # Rotate refresh token
    refresh_res = await api_client.post("/api/v1/auth/refresh")
    assert refresh_res.status_code == 200
    rotated_cookie = refresh_res.cookies.get("nexus_refresh_token")
    assert rotated_cookie and rotated_cookie != initial_cookie

    # Logout revokes active session
    logout_res = await api_client.post("/api/v1/auth/logout")
    assert logout_res.status_code == 204


@pytest.mark.asyncio
async def test_refresh_token_reuse_triggers_401(api_client: AsyncClient) -> None:
    payload = {"email": "reuse@nexus.ai", "password": "StrongPassword123!"}
    await api_client.post("/api/v1/auth/register", json=payload)
    login_res = await api_client.post("/api/v1/auth/login", json=payload)
    first_cookie = login_res.cookies.get("nexus_refresh_token")
    assert first_cookie

    # First refresh rotates token
    first_refresh = await api_client.post("/api/v1/auth/refresh")
    assert first_refresh.status_code == 200

    # Replaying the old cookie must be rejected
    api_client.cookies.set("nexus_refresh_token", first_cookie, path="/api/v1/auth")
    replay_res = await api_client.post("/api/v1/auth/refresh")
    assert replay_res.status_code == 401
