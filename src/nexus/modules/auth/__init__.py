from nexus.modules.auth.deps import (
    bearer_scheme,
    get_auth_repository,
    get_auth_service,
    get_current_user,
)
from nexus.modules.auth.models import RefreshToken, User
from nexus.modules.auth.repository import AuthRepository
from nexus.modules.auth.router import router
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
    TokenPair,
    clear_refresh_cookie,
    set_refresh_cookie,
)
from nexus.modules.auth.tokens import (
    InvalidTokenError,
    TokenPayload,
    create_access_token,
    decode_access_token,
    generate_refresh_token,
    hash_refresh_token,
)

__all__ = [
    "AuthError",
    "AuthRepository",
    "AuthService",
    "InvalidTokenError",
    "LoginRequest",
    "RefreshRequest",
    "RefreshToken",
    "RegisterRequest",
    "TokenPair",
    "TokenPayload",
    "TokenResponse",
    "User",
    "UserResponse",
    "bearer_scheme",
    "clear_refresh_cookie",
    "create_access_token",
    "decode_access_token",
    "generate_refresh_token",
    "get_auth_repository",
    "get_auth_service",
    "get_current_user",
    "hash_refresh_token",
    "router",
    "set_refresh_cookie",
]