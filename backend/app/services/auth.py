import hashlib
import hmac
import re
import secrets
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.domain.errors import DomainError
from app.domain.models import AuthSession
from app.infrastructure.config import get_settings
from app.repositories.auth import AuthRepository


def token_shape(token: str) -> bool:
    return re.fullmatch(r"[A-Za-z0-9_-]{43}", token) is not None


class AuthService:
    def __init__(self, session: Session):
        self.repository = AuthRepository(session)
        self.settings = get_settings()

    def secret(self) -> bytes:
        value = self.settings.session_secret.get_secret_value()
        if len(value) < 32 or not self.settings.admin_password.get_secret_value():
            raise DomainError("AUTH_UNAVAILABLE", "管理员凭证未配置，请完成安装配置", 503)
        return value.encode()

    def fingerprint(self) -> str:
        value = (
            self.settings.admin_username + "\0" + self.settings.admin_password.get_secret_value()
        )
        return hmac.new(self.secret(), value.encode(), hashlib.sha256).hexdigest()

    def token_hash(self, token: str) -> str:
        return hmac.new(self.secret(), token.encode(), hashlib.sha256).hexdigest()

    def login(self, username: str, password: str) -> tuple[str, AuthSession]:
        secret = self.secret()
        correct_user = hmac.compare_digest(username.encode(), self.settings.admin_username.encode())
        correct_password = hmac.compare_digest(
            password.encode(), self.settings.admin_password.get_secret_value().encode()
        )
        if not (correct_user and correct_password):
            raise DomainError("LOGIN_FAILED", "账号或密码错误", 401)
        now = datetime.now(UTC)
        fingerprint = self.fingerprint()
        self.repository.prune(now, fingerprint)
        token = secrets.token_urlsafe(32)
        row = AuthSession(
            token_hash=hmac.new(secret, token.encode(), hashlib.sha256).hexdigest(),
            fingerprint=fingerprint,
            created_at=now,
            expires_at=now + timedelta(minutes=self.settings.session_minutes),
        )
        self.repository.add(row)
        return token, row

    def verify(self, token: str) -> AuthSession:
        if not token_shape(token):
            raise DomainError("AUTH_REQUIRED", "请先以演示管理员登录", 401)
        row = self.repository.get(self.token_hash(token))
        if row is None or not hmac.compare_digest(row.fingerprint, self.fingerprint()):
            raise DomainError("AUTH_REQUIRED", "管理员会话无效，请重新登录", 401)
        if row.expires_at <= datetime.now(UTC):
            raise DomainError("AUTH_EXPIRED", "管理员会话已过期，请重新登录", 401)
        return row

    def logout(self, token_hash: str) -> None:
        self.repository.revoke(token_hash)
