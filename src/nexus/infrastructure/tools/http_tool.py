from urllib.parse import urlparse

import httpx
from pydantic import BaseModel, Field, HttpUrl

BLOCKED_HOSTS = {"localhost", "127.0.0.1", "0.0.0.0", "::1", "169.254.169.254"}


class HttpRequestInput(BaseModel):
    url: HttpUrl
    method: str = Field(default="GET", pattern="^(GET|POST)$")
    headers: dict[str, str] = Field(default_factory=dict)
    json_body: dict[str, object] | None = None


class HttpRequestOutput(BaseModel):
    status_code: int
    body: str


class DisallowedUrlError(ValueError):
    """Raised when a target URL points to a blocked or internal host."""


async def execute_http_request(
    payload: HttpRequestInput, timeout_seconds: float = 10.0
) -> HttpRequestOutput:
    """Perform a controlled HTTP GET/POST request after validating target host."""
    parsed = urlparse(str(payload.url))
    host = (parsed.hostname or "").lower()
    if not host or host in BLOCKED_HOSTS or host.startswith(("10.", "192.168.", "172.16.")):
        raise DisallowedUrlError(f"Access to host '{host}' is not permitted")

    async with httpx.AsyncClient(timeout=timeout_seconds, follow_redirects=False) as client:
        response = await client.request(
            method=payload.method,
            url=str(payload.url),
            headers=payload.headers,
            json=payload.json_body,
        )
        return HttpRequestOutput(
            status_code=response.status_code,
            body=response.text[:10_000],
        )
