from nexus.modules.auth.deps import get_current_user
from nexus.modules.auth.models import RefreshToken, User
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
    TokenPair,
    authenticate_user,
    clear_refresh_cookie,
    register_user,
    revoke_refresh_token,
    rotate_refresh_token,
    set_refresh_cookie,
)

__all__ = [
    "AuthError",
    "LoginRequest",
    "RefreshRequest",
    "RefreshToken",
    "RegisterRequest",
    "TokenPair",
    "TokenResponse",
    "User",
    "UserResponse",
    "authenticate_user",
    "clear_refresh_cookie",
    "get_current_user",
    "register_user",
    "revoke_refresh_token",
    "rotate_refresh_token",
    "router",
    "set_refresh_cookie",
]
