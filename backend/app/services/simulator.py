import random
from datetime import timedelta

from sqlalchemy.orm import Session

from app.domain.contracts import (
    DemoResult,
    ScenarioInput,
    SimulatorActionInput,
    SimulatorView,
    TelemetryInput,
)
from app.domain.errors import DomainError
from app.domain.models import DemoOperation, SimulatorState
from app.repositories.alerts import AlertRepository
from app.repositories.simulator import SimulatorRepository
from app.services.seed import seed
from app.services.telemetry import ingest


class SimulatorService:
    def __init__(self, session: Session):
        self.session = session
        self.repository = SimulatorRepository(session)

    def state(self) -> SimulatorState:
        state = self.repository.state()
        if state is None:
            raise DomainError("DATA_NOT_INITIALIZED", "请先执行模拟数据初始化", 503)
        return state

    def view(self) -> SimulatorView:
        return SimulatorView.model_validate(self.state())

    def advance_clock(self) -> SimulatorState:
        state = self.state()
        latest = self.repository.latest_time()
        state.clock = max(state.clock, latest or state.clock) + timedelta(minutes=1)
        return state

    def replay(
        self, operation_id: str, operation: str, payload: dict[str, object]
    ) -> DemoResult | None:
        previous = self.repository.operation(operation_id)
        if previous:
            if previous.operation != operation or previous.payload != payload:
                raise DomainError("OPERATION_CONFLICT", "操作ID已用于不同请求", 409)
            return DemoResult.model_validate(previous.result)
        return None

    def record(
        self, operation_id: str, operation: str, payload: dict[str, object], sample_ids: list[int]
    ) -> DemoResult:
        result = DemoResult(
            operation_id=operation_id,
            operation=operation,
            simulator=self.view(),
            sample_ids=sample_ids,
            alert_ids=[a.id for a in AlertRepository(self.session).find("active")],
        )
        self.session.add(
            DemoOperation(
                id=operation_id,
                operation=operation,
                payload=payload,
                result=result.model_dump(mode="json"),
                created_at=self.state().clock,
            )
        )
        self.session.flush()
        return result

    def sample(self, object_id: str, value: float) -> int:
        result, _ = ingest(
            self.session,
            TelemetryInput(
                source="simulator",
                object_id=object_id,
                metric="occupancy",
                value=value,
                unit="person",
                timestamp=self.state().clock,
                quality="good",
            ),
        )
        return result

    def control(self, command: SimulatorActionInput) -> DemoResult:
        payload: dict[str, object] = {"action": command.action}
        operation = "control"
        previous = self.replay(command.operation_id, operation, payload)
        if previous:
            return previous
        state = self.state()
        sample_ids: list[int] = []
        if command.action == "reset":
            seed_number = state.seed
            seed(self.session, seed_number, reset=True)
        elif command.action == "step":
            state = self.advance_clock()
            state.step_index += 1
            rng = random.Random(f"{state.seed}:{state.step_index}")
            for building in self.repository.buildings():
                sample_ids.append(
                    self.sample(building.id, int(building.capacity * rng.uniform(0.25, 0.65)))
                )
        else:
            state.paused = command.action == "pause"
        self.session.flush()
        return self.record(command.operation_id, operation, payload, sample_ids)

    def scenario(self, scenario: str, command: ScenarioInput) -> DemoResult:
        if scenario != "D02":
            raise DomainError("SCENARIO_NOT_FOUND", "场景尚未交付", 404)
        payload: dict[str, object] = {"mode": command.mode}
        previous = self.replay(command.operation_id, scenario, payload)
        if previous:
            return previous
        self.advance_clock()
        value = (
            960 if command.mode == "trigger" else self.repository.baseline_occupancy("bld-library")
        )
        sample_id = self.sample("bld-library", value)
        return self.record(command.operation_id, scenario, payload, [sample_id])
