import uuid
from datetime import datetime, timedelta

from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.domain.contracts import (
    DemoFireInput,
    EmergencyBundle,
    EmergencyCloseInput,
    EmergencyCreateInput,
    EmergencyRunInput,
    EmergencyView,
    RiskCircle,
    RouteResult,
    SimulationView,
)
from app.domain.errors import DomainError
from app.domain.models import AlertAction, DemoOperation, EmergencyEvent, SimulationRun
from app.domain.routing import plan_route
from app.repositories.alerts import AlertRepository
from app.repositories.emergencies import EmergencyRepository
from app.repositories.simulator import SimulatorRepository
from app.services.alerts import evaluate_rule, refresh_building_status
from app.services.capacity import require_room
from app.services.navigation import NavigationService


class EmergencyService:
    def __init__(self, session: Session):
        self.session = session
        self.repository = EmergencyRepository(session)
        self.simulator = SimulatorRepository(session)

    def advance_clock(self) -> datetime:
        state = self.simulator.state()
        if state is None:
            raise DomainError("DATA_NOT_INITIALIZED", "请先初始化模拟数据", 503)
        state.clock = max(state.clock, self.simulator.latest_time() or state.clock) + timedelta(
            minutes=1
        )
        return state.clock

    def replay(
        self, operation_id: str, operation: str, payload: dict[str, object]
    ) -> dict[str, object] | None:
        previous = self.repository.operation(operation_id)
        if previous:
            if previous.operation != operation or previous.payload != payload:
                raise DomainError("OPERATION_CONFLICT", "操作ID已用于不同请求", 409)
            return previous.result
        return None

    def record(
        self,
        operation_id: str,
        operation: str,
        payload: dict[str, object],
        result: BaseModel,
        timestamp: datetime,
    ) -> None:
        require_room(self.session, "operations")
        self.session.add(
            DemoOperation(
                id=operation_id,
                operation=operation,
                payload=payload,
                result=result.model_dump(mode="json"),
                created_at=timestamp,
            )
        )
        self.session.flush()

    def event_view(self, event: EmergencyEvent) -> EmergencyView:
        building = self.repository.building(event.building_id)
        if building is None:
            raise DomainError("BUILDING_NOT_FOUND", "建筑不存在", 404)
        alert = self.repository.alert(event.id)
        return EmergencyView.model_validate(
            dict(
                id=event.id,
                building_id=building.id,
                building_name=building.name,
                x=building.x,
                z=building.z,
                kind=event.kind,
                status=event.status,
                risk_radius=event.risk_radius,
                created_at=event.created_at,
                closed_at=event.closed_at,
                alert_id=alert.id if alert else None,
            )
        )

    def run_view(self, run: SimulationRun) -> SimulationView:
        return SimulationView.model_validate(
            dict(
                id=run.id,
                event_id=run.event_id,
                seed=run.seed,
                status=run.status,
                created_at=run.created_at,
                result=RouteResult.model_validate(run.result),
            )
        )

    def events(self, status: str | None = None) -> list[EmergencyView]:
        return [self.event_view(e) for e in self.repository.events(status)]

    def runs(self, event_id: str | None = None) -> list[SimulationView]:
        return [self.run_view(r) for r in self.repository.runs(event_id)]

    def get_event(self, event_id: str) -> EmergencyEvent:
        event = self.repository.event(event_id)
        if event is None:
            raise DomainError("EMERGENCY_NOT_FOUND", "模拟事件不存在", 404)
        return event

    def get_run(self, run_id: str) -> SimulationView:
        run = self.repository.run(run_id)
        if run is None:
            raise DomainError("SIMULATION_NOT_FOUND", "推演记录不存在", 404)
        return self.run_view(run)

    def create_event(self, command: EmergencyCreateInput, timestamp: datetime) -> EmergencyEvent:
        building = self.repository.building(command.building_id)
        if building is None:
            raise DomainError("BUILDING_NOT_FOUND", "事件建筑不存在", 404)
        if self.repository.active_event(building.id):
            raise DomainError("EMERGENCY_ACTIVE", "该建筑已有活动模拟事件，请先结束事件", 409)
        if AlertRepository(self.session).active(building.id, "fire_event"):
            raise DomainError(
                "PREVIOUS_FIRE_ALERT_OPEN", "请先完成上一模拟火灾告警的确认和关闭", 409
            )
        require_room(self.session, "events")
        event = EmergencyEvent(
            id="evt-" + uuid.uuid4().hex,
            building_id=building.id,
            kind="fire",
            status="active",
            risk_radius=command.risk_radius,
            created_at=timestamp,
            closed_at=None,
        )
        self.session.add(event)
        self.session.flush()
        evaluate_rule(
            self.session,
            object_id=building.id,
            rule_code="fire_event",
            severity="critical",
            timestamp=timestamp,
            sample_id=None,
            event_id=event.id,
            message=f"{building.name}模拟火灾事件，规则风险半径{command.risk_radius:g}m",
            suggestion="复核模拟风险区域及通道，选择安全起点开展规则推演；实际事件依照现场预案",
        )
        building.updated_at = max(building.updated_at, timestamp)
        refresh_building_status(self.session, building)
        return event

    def calculate(
        self, event: EmergencyEvent, command: EmergencyRunInput, timestamp: datetime
    ) -> SimulationRun:
        if event.status != "active":
            raise DomainError("EMERGENCY_CLOSED", "已结束事件不能创建新的推演", 409)
        state = self.simulator.state()
        if state is None:
            raise DomainError("DATA_NOT_INITIALIZED", "请先初始化模拟数据", 503)
        hazards = []
        for active in self.repository.events("active"):
            building = self.repository.building(active.building_id)
            if building is None:
                raise DomainError("BUILDING_NOT_FOUND", "事件建筑不存在", 404)
            hazards.append(
                RiskCircle(
                    event_id=active.id,
                    building_id=building.id,
                    x=building.x,
                    z=building.z,
                    radius=active.risk_radius,
                )
            )
        result = plan_route(
            NavigationService(self.session).graph(),
            command.start_node_id,
            command.exit_node_id,
            hazards,
            command.blocked_edge_ids,
        )
        require_room(self.session, "runs")
        run = SimulationRun(
            id="run-" + uuid.uuid4().hex,
            event_id=event.id,
            seed=state.seed,
            status="completed" if result.outcome == "reachable" else "failed",
            result=result.model_dump(mode="json"),
            created_at=timestamp,
        )
        self.session.add(run)
        self.session.flush()
        return run

    def create(self, command: EmergencyCreateInput) -> EmergencyView:
        payload = command.model_dump(mode="json", exclude={"operation_id"})
        previous = self.replay(command.operation_id, "emergency:create", payload)
        if previous:
            return EmergencyView.model_validate(previous)
        timestamp = self.advance_clock()
        result = self.event_view(self.create_event(command, timestamp))
        self.record(command.operation_id, "emergency:create", payload, result, timestamp)
        return result

    def demo(self, command: DemoFireInput) -> EmergencyBundle:
        payload = command.model_dump(mode="json", exclude={"operation_id"})
        previous = self.replay(command.operation_id, "D05", payload)
        if previous:
            return EmergencyBundle.model_validate(previous)
        timestamp = self.advance_clock()
        event = self.create_event(
            EmergencyCreateInput(
                operation_id=command.operation_id,
                building_id=command.building_id,
                risk_radius=command.risk_radius,
            ),
            timestamp,
        )
        run = self.calculate(
            event,
            EmergencyRunInput(
                operation_id=command.operation_id,
                start_node_id=command.start_node_id,
                exit_node_id=command.exit_node_id,
                blocked_edge_ids=command.blocked_edge_ids,
            ),
            timestamp,
        )
        result = EmergencyBundle(
            event=self.event_view(event),
            run=self.run_view(run),
            alert_ids=[a.id for a in AlertRepository(self.session).find("active")],
        )
        self.record(command.operation_id, "D05", payload, result, timestamp)
        return result

    def simulate(self, event_id: str, command: EmergencyRunInput) -> SimulationView:
        payload = {
            **command.model_dump(mode="json", exclude={"operation_id"}),
            "event_id": event_id,
        }
        previous = self.replay(command.operation_id, "emergency:run", payload)
        if previous:
            return SimulationView.model_validate(previous)
        event = self.get_event(event_id)
        timestamp = self.advance_clock()
        result = self.run_view(self.calculate(event, command, timestamp))
        self.record(command.operation_id, "emergency:run", payload, result, timestamp)
        return result

    def close(self, event_id: str, command: EmergencyCloseInput) -> EmergencyView:
        payload = {
            **command.model_dump(mode="json", exclude={"operation_id"}),
            "event_id": event_id,
        }
        previous = self.replay(command.operation_id, "emergency:close", payload)
        if previous:
            return EmergencyView.model_validate(previous)
        event = self.get_event(event_id)
        if event.status != "active":
            raise DomainError("EMERGENCY_CLOSED", "该模拟事件已结束", 409)
        timestamp = self.advance_clock()
        event.status, event.closed_at = "closed", timestamp
        building = self.repository.building(event.building_id)
        if building is None:
            raise DomainError("BUILDING_NOT_FOUND", "事件建筑不存在", 404)
        alert = evaluate_rule(
            self.session,
            object_id=building.id,
            rule_code="fire_event",
            severity=None,
            timestamp=timestamp,
            sample_id=None,
            event_id=event.id,
            message="模拟事件已结束",
            suggestion="复核后关闭关联告警",
        )
        if alert:
            require_room(self.session, "actions")
            self.session.add(
                AlertAction(
                    alert_id=alert.id,
                    action="comment",
                    note=command.note,
                    actor="demo-operator",
                    created_at=timestamp,
                )
            )
        building.updated_at = max(building.updated_at, timestamp)
        refresh_building_status(self.session, building)
        result = self.event_view(event)
        self.record(command.operation_id, "emergency:close", payload, result, timestamp)
        return result
