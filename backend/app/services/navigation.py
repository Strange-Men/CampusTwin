from sqlalchemy.orm import Session

from app.domain.contracts import NavigationEdgeView, NavigationGraph, NavigationNodeView
from app.domain.errors import DomainError
from app.repositories.navigation import NavigationRepository


class NavigationService:
    def __init__(self, session: Session):
        self.repository = NavigationRepository(session)

    def graph(self) -> NavigationGraph:
        nodes = self.repository.nodes()
        if not nodes:
            raise DomainError("DATA_NOT_INITIALIZED", "请先初始化导航图", 503)
        return NavigationGraph(
            nodes=[NavigationNodeView.model_validate(n) for n in nodes],
            edges=[NavigationEdgeView.model_validate(e) for e in self.repository.edges()],
        )
