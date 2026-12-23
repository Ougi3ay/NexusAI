from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response, status

from nexus.modules.auth.deps import get_auth_service, get_current_user
from nexus.modules.auth.models import User
from nexus.modules.auth.schemas import (
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)
from nexus.modules.auth.service import (
    AuthError,
    AuthService,
    clear_refresh_cookie,
    set_refresh_cookie,
)
from nexus.shared.config import get_settings
from nexus.shared.response import APIResponse

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


def _to_http_exception(exc: AuthError) -> HTTPException:
    headers = {"WWW-Authenticate": "Bearer"} if exc.www_authenticate else None
    return HTTPException(status_code=exc.status_code, detail=exc.detail, headers=headers)


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(
    payload: RegisterRequest,
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> UserResponse:
    try:
        user = await auth_service.register_user(email=payload.email, password=payload.password)
    except AuthError as exc:
        raise _to_http_exception(exc) from exc

    return UserResponse(
        id=user.id,
        email=user.email,
        role=user.role,
        is_active=user.is_active,
    )


@router.post("/login", response_model=TokenResponse)
async def login(
    payload: LoginRequest,
    response: Response,
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> TokenResponse:
    try:
        tokens = await auth_service.authenticate_user(
            email=payload.email,
            password=payload.password,
        )
    except AuthError as exc:
        raise _to_http_exception(exc) from exc

    set_refresh_cookie(response=response, raw_token=tokens.raw_refresh_token)
    return TokenResponse(access_token=tokens.access_token, expires_in=tokens.expires_in)


@router.post("/refresh", response_model=TokenResponse)
async def refresh_session(
    request: Request,
    response: Response,
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
    payload: RefreshRequest | None = None,
) -> TokenResponse:
    settings = get_settings()
    raw_token = request.cookies.get(settings.refresh_cookie_name)
    if not raw_token and payload is not None:
        raw_token = payload.refresh_token

    try:
        tokens = await auth_service.rotate_refresh_token(raw_token=raw_token)
    except AuthError as exc:
        clear_refresh_cookie(response)
        raise _to_http_exception(exc) from exc

    set_refresh_cookie(response=response, raw_token=tokens.raw_refresh_token)
    return TokenResponse(access_token=tokens.access_token, expires_in=tokens.expires_in)


@router.post(
    "/logout",
    response_model=APIResponse[None],
    status_code=status.HTTP_200_OK,
)
async def logout(
    request: Request,
    response: Response,
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
    nexus_refresh_token: Annotated[str | None, Cookie()] = None,
    payload: RefreshRequest | None = None,
) -> APIResponse[None]:
    settings = get_settings()
    raw_token = (
        request.cookies.get(settings.refresh_cookie_name)
        or nexus_refresh_token
        or (payload.refresh_token if payload else None)
    )
    await auth_service.revoke_refresh_token(raw_token=raw_token)
    clear_refresh_cookie(response)
    return APIResponse(
        message="Successfully logged out",
    )


@router.get("/me", response_model=UserResponse)
async def read_current_user(
    current_user: Annotated[User, Depends(get_current_user)],
) -> UserResponse:
    return UserResponse(
        id=current_user.id,
        email=current_user.email,
        role=current_user.role,
        is_active=current_user.is_active,
    )