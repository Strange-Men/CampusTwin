import asyncio
import logging
import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from starlette.exceptions import HTTPException

from app.api.emergencies import router as emergency_router
from app.api.routes import router
from app.domain.contracts import ErrorEnvelope
from app.domain.errors import DomainError
from app.infrastructure.config import get_settings
from app.infrastructure.logging import configure_logging

settings = get_settings()
settings.validate_runtime()
configure_logging(settings.log_level, settings.cloud)
logger = logging.getLogger("campustwin")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    from app.infrastructure.simulator_worker import run_simulator

    task = asyncio.create_task(run_simulator())
    try:
        yield
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task


app = FastAPI(
    lifespan=lifespan,
    title="CampusTwin API",
    version="0.6.0",
    description="模拟数据智慧校园原型；M0 契约",
    responses={code: {"model": ErrorEnvelope} for code in (404, 409, 422, 500, 503)},
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)
app.include_router(emergency_router)
app.include_router(router)


@app.middleware("http")
async def trace(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
    request.state.request_id = uuid.uuid4().hex
    started = time.perf_counter()
    response = await call_next(request)
    response.headers["X-Request-ID"] = request.state.request_id
    logger.info(
        "request",
        extra={
            "request_id": request.state.request_id,
            "method": request.method,
            "route": getattr(request.scope.get("route"), "path", "unmatched"),
            "status": response.status_code,
            "duration_ms": round((time.perf_counter() - started) * 1000, 1),
        },
    )
    return response


def error(request: Request, code: str, message: str, status: int) -> JSONResponse:
    return JSONResponse(
        status_code=status,
        headers={"X-Request-ID": getattr(request.state, "request_id", "unknown")},
        content={
            "error": {"code": code, "message": message},
            "request_id": getattr(request.state, "request_id", "unknown"),
        },
    )


@app.exception_handler(DomainError)
async def domain_error(request: Request, exc: DomainError) -> JSONResponse:
    return error(request, exc.code, exc.message, exc.status)


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    return error(request, "VALIDATION_ERROR", "请求参数不符合接口约束", 422)


@app.exception_handler(HTTPException)
async def http_error(request: Request, exc: HTTPException) -> JSONResponse:
    return error(request, "HTTP_ERROR", str(exc.detail), exc.status_code)


@app.exception_handler(IntegrityError)
async def conflict(request: Request, exc: IntegrityError) -> JSONResponse:
    return error(request, "DATA_CONFLICT", "数据违反唯一性、引用或业务约束", 409)


@app.exception_handler(SQLAlchemyError)
async def database_error(request: Request, exc: SQLAlchemyError) -> JSONResponse:
    logger.exception(
        "database_unavailable",
        extra={"request_id": request.state.request_id, "error_type": type(exc).__name__},
    )
    return error(request, "DATABASE_UNAVAILABLE", "数据库未就绪，请执行迁移和初始化", 503)


@app.exception_handler(Exception)
async def unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    logger.exception(
        "unhandled",
        extra={"request_id": request.state.request_id, "error_type": type(exc).__name__},
    )
    return error(request, "INTERNAL_ERROR", "服务内部错误", 500)
