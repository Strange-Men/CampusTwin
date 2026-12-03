import random
from datetime import UTC, datetime, timedelta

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
from app.infrastructure.config import get_settings
from app.repositories.alerts import AlertRepository
from app.repositories.devices import DeviceRepository
from app.repositories.simulator import SimulatorRepository
from app.services.capacity import require_room
from app.services.devices import DEVICE_UNITS
from app.services.energy import EnergyService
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
        require_room(
            self.session,
            "operations",
            pause_reserve=operation == "control" and payload.get("action") == "pause",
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

    def sample(self, object_id: str, value: float, metric: str = "occupancy") -> int:
        result, _ = ingest(
            self.session,
            TelemetryInput.model_validate(
                dict(
                    source="simulator",
                    object_id=object_id,
                    metric=metric,
                    value=value,
                    unit={
                        "occupancy": "person",
                        "electricity": "kWh",
                        "water": "m3",
                        **DEVICE_UNITS,
                    }[metric],
                    timestamp=self.state().clock,
                    quality="good",
                )
            ),
        )
        return result

    def control(self, command: SimulatorActionInput) -> DemoResult:
        payload: dict[str, object] = {"action": command.action}
        operation = "control"
        previous = self.replay(command.operation_id, operation, payload)
        if previous:
            return previous
        if command.action not in ("pause", "reset"):
            require_room(self.session, "operations")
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
            for device in DeviceRepository(self.session).devices():
                value = rng.uniform(23, 38) if device.kind == "temperature" else rng.uniform(30, 65)
                sample_ids.append(self.sample(device.id, round(value, 2), device.kind))
            if state.clock.minute == 0 and state.clock.second == 0:
                for building in self.repository.buildings():
                    for kind in ("electricity", "water"):
                        baseline = EnergyService(self.session).reference(
                            building.id, kind, state.clock
                        )
                        sample_ids.append(
                            self.sample(
                                building.id, round(baseline * rng.uniform(0.85, 1.15), 2), kind
                            )
                        )
        else:
            state.paused = command.action == "pause"
            state.lease_expires_at = (
                datetime.now(UTC) + timedelta(seconds=get_settings().simulation_lease_seconds)
                if get_settings().cloud and command.action == "resume"
                else None
            )
        self.session.flush()
        return self.record(command.operation_id, operation, payload, sample_ids)

    def scenario(self, scenario: str, command: ScenarioInput) -> DemoResult:
        if scenario not in ("D02", "D03", "D04"):
            raise DomainError("SCENARIO_NOT_FOUND", "场景尚未交付", 404)
        payload: dict[str, object] = {"mode": command.mode}
        previous = self.replay(command.operation_id, scenario, payload)
        if previous:
            return previous
        require_room(self.session, "operations")
        state = self.advance_clock()
        sample_ids: list[int] = []
        if scenario == "D02":
            value = (
                960
                if command.mode == "trigger"
                else self.repository.baseline_occupancy("bld-library")
            )
            sample_ids.append(self.sample("bld-library", value))
        elif scenario == "D03":
            if state.clock.minute or state.clock.second or state.clock.microsecond:
                state.clock = state.clock.replace(minute=0, second=0, microsecond=0) + timedelta(
                    hours=1
                )
            buildings = sorted(
                self.repository.buildings(), key=lambda b: (b.id != "bld-library", b.id)
            )
            for building in buildings:
                for kind in ("electricity", "water"):
                    baseline = EnergyService(self.session).reference(building.id, kind, state.clock)
                    multiplier = (
                        2
                        if command.mode == "trigger"
                        and building.id == "bld-library"
                        and kind == "electricity"
                        else 1
                    )
                    sample_ids.append(self.sample(building.id, baseline * multiplier, kind))
        else:
            for kind, fault, normal in (("temperature", 85, 26), ("power", 110, 45)):
                sample_ids.append(
                    self.sample(
                        "dev-library-" + kind, fault if command.mode == "trigger" else normal, kind
                    )
                )
        return self.record(command.operation_id, scenario, payload, sample_ids)
