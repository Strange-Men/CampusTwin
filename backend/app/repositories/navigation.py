from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.models import NavigationEdge, NavigationNode


class NavigationRepository:
    def __init__(self, session: Session):
        self.session = session

    def nodes(self) -> list[NavigationNode]:
        return list(self.session.scalars(select(NavigationNode).order_by(NavigationNode.id)))

    def edges(self) -> list[NavigationEdge]:
        return list(self.session.scalars(select(NavigationEdge).order_by(NavigationEdge.id)))
