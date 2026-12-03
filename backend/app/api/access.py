from typing import Annotated

from fastapi import Depends, Request
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

from app.domain.errors import DomainError
from app.infrastructure.config import get_settings
from app.infrastructure.database import begin_write, get_session
from app.infrastructure.rate_limit import limiter
from app.services.auth import AuthService, token_shape

DB = Annotated[Session, Depends(get_session)]
WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def bearer(request: Request) -> str:
    header = request.headers.get("authorization", "")
    if not header.startswith("Bearer ") or not token_shape(header[7:]):
        raise DomainError("AUTH_REQUIRED", "请先以演示管理员登录", 401)
    return header[7:]


def verify_write(request: Request, session: Session) -> None:
    token = bearer(request)  # Reject missing/malformed tokens before starting a DB transaction.
    begin_write(session)
    request.state.auth_session = AuthService(session).verify(token)


async def require_access(request: Request, session: DB) -> None:
    settings = get_settings()
    address = request.client.host if request.client else "unknown"
    origin = request.headers.get("origin")
    if origin is not None and origin not in settings.cors_origins:
        raise DomainError("ORIGIN_FORBIDDEN", "请求来源不受允许", 403)
    if request.method not in WRITE_METHODS:
        if request.url.path not in {"/api/v1/live", "/api/v1/events"}:
            limiter.check("read", address, settings.read_limit)
        return
    content_type = request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    if content_type != "application/json":
        raise DomainError("JSON_REQUIRED", "写入请求必须使用 JSON", 415)
    if request.url.path == "/api/v1/auth/login":
        limiter.check("login", address, settings.login_limit)
        return
    # Check token syntax ahead of body parsing and all database work.
    bearer(request)
    limiter.check("write", address, settings.write_limit)
    if request.url.path == "/api/v1/simulator/actions":
        try:
            body = await request.json()
        except ValueError:
            raise DomainError("VALIDATION_ERROR", "请求参数不符合接口约束", 422) from None
        if isinstance(body, dict) and body.get("action") == "reset":
            if request.headers.get("x-campus-confirm") != "reset":
                raise DomainError("RESET_CONFIRM_REQUIRED", "重置必须提供明确确认", 403)
            limiter.check("reset", address, settings.reset_limit)
    await run_in_threadpool(verify_write, request, session)
