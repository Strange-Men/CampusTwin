from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Request
from pydantic import BaseModel, ConfigDict, Field

from app.api.access import DB, bearer
from app.domain.contracts import Envelope
from app.infrastructure.database import begin_write
from app.services.auth import AuthService

router = APIRouter(prefix="/api/v1/auth", tags=["administrator"])


class LoginInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256, repr=False)


class LogoutInput(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LoginView(BaseModel):
    token: str
    expires_at: datetime
    role: Literal["admin"] = "admin"


class SessionView(BaseModel):
    role: Literal["admin", "visitor"]
    expires_at: datetime | None


@router.post("/login", response_model=Envelope[LoginView])
def login(command: LoginInput, request: Request, session: DB) -> dict[str, object]:
    begin_write(session)
    token, row = AuthService(session).login(command.username, command.password)
    session.commit()
    return {
        "data": LoginView(token=token, expires_at=row.expires_at),
        "request_id": request.state.request_id,
    }


@router.get("/session", response_model=Envelope[SessionView])
def current_session(request: Request, session: DB) -> dict[str, object]:
    if "authorization" not in request.headers:
        view = SessionView(role="visitor", expires_at=None)
    else:
        row = AuthService(session).verify(bearer(request))
        view = SessionView(role="admin", expires_at=row.expires_at)
    return {"data": view, "request_id": request.state.request_id}


@router.post("/logout", response_model=Envelope[dict[str, bool]])
def logout(command: LogoutInput, request: Request, session: DB) -> dict[str, object]:
    AuthService(session).logout(request.state.auth_session.token_hash)
    session.commit()
    return {"data": {"logged_out": True}, "request_id": request.state.request_id}
