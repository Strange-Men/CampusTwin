from datetime import datetime

from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from app.domain.models import AuthSession


class AuthRepository:
    def __init__(self, session: Session):
        self.session = session

    def get(self, token_hash: str) -> AuthSession | None:
        return self.session.get(AuthSession, token_hash)

    def prune(self, now: datetime, fingerprint: str) -> None:
        self.session.execute(
            delete(AuthSession).where(
                or_(AuthSession.expires_at <= now, AuthSession.fingerprint != fingerprint)
            )
        )
        while (self.session.scalar(select(func.count()).select_from(AuthSession)) or 0) >= 5:
            oldest = self.session.scalars(
                select(AuthSession)
                .order_by(AuthSession.created_at, AuthSession.token_hash)
                .limit(1)
            ).one()
            self.session.delete(oldest)
            self.session.flush()

    def add(self, row: AuthSession) -> None:
        self.session.add(row)
        self.session.flush()

    def revoke(self, token_hash: str) -> None:
        self.session.execute(delete(AuthSession).where(AuthSession.token_hash == token_hash))
