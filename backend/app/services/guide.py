from sqlalchemy.orm import Session

from app.domain.contracts import BuildingView, GuideLeg, GuidePlan, GuideStop, RiskCircle
from app.domain.errors import DomainError
from app.domain.routing import plan_route
from app.repositories.campus import CampusRepository
from app.repositories.emergencies import EmergencyRepository
from app.services.campus import CampusService
from app.services.navigation import NavigationService

TOUR_ORDER = ("bld-library", "bld-teaching", "bld-lab", "bld-sports", "bld-canteen", "bld-dorm")


class GuideService:
    def __init__(self, session: Session):
        self.session = session

    def plan(self) -> GuidePlan:
        buildings = CampusRepository(self.session).buildings()
        graph = NavigationService(self.session).graph()
        entries = {n.building_id: n.id for n in graph.nodes if n.building_id}
        if not buildings or "nav-assembly" not in {n.id for n in graph.nodes}:
            raise DomainError("GUIDE_UNAVAILABLE", "校园导览数据尚未就绪", 503)
        if any(b.id not in entries for b in buildings):
            raise DomainError("GUIDE_UNAVAILABLE", "导览建筑缺少共享导航入口", 503)
        order = {bid: i for i, bid in enumerate(TOUR_ORDER)}
        buildings.sort(key=lambda b: (order.get(b.id, len(order)), b.id))
        stops = [
            GuideStop(order=i + 1, building=BuildingView.model_validate(b), node_id=entries[b.id])
            for i, b in enumerate(buildings)
        ]
        lookup = {b.id: b for b in buildings}
        hazards = [
            RiskCircle(
                event_id=e.id,
                building_id=e.building_id,
                x=lookup[e.building_id].x,
                z=lookup[e.building_id].z,
                radius=e.risk_radius,
            )
            for e in EmergencyRepository(self.session).events("active")
        ]
        points = ["nav-assembly", *[s.node_id for s in stops], "nav-assembly"]
        legs = []
        for start, target in zip(points, points[1:], strict=False):
            route = plan_route(graph, start, target, hazards, [], require_exit=False)
            legs.append(
                GuideLeg(
                    from_node_id=start,
                    target_node_id=target,
                    outcome=route.outcome,
                    reason=route.reason,
                    distance_m=route.distance_m,
                    points=route.points,
                )
            )
        blocked = sum(leg.outcome == "unreachable" for leg in legs)
        return GuidePlan(
            simulated_at=CampusService(CampusRepository(self.session)).overview().simulated_at,
            stops=stops,
            legs=legs,
            blocked_legs=blocked,
            distance_m=None if blocked else sum(leg.distance_m or 0 for leg in legs),
            assumptions=[
                "建筑介绍、位置及状态来自共享数字对象，路线为室外示意导航图",
                "活动模拟风险会阻断路线；缺失路线明确显示，不替换为直线",
                "相机漫游为虚拟观察，不代表实际步行导航；不得用于消防疏散指引",
            ],
        )
