from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.domain.contracts import EnergyAnomaly, EnergyComparison, EnergyPoint, EnergyView
from app.domain.errors import DomainError
from app.domain.models import EnergyReading
from app.repositories.energy import EnergyRepository
from app.repositories.simulator import SimulatorRepository

ENERGY_MULTIPLIER = 1.5
BASELINE_METHOD = "此前最多24个有效小时的预期基线均值（异常实际用量不进入基线）"


def is_energy_anomaly(value: float, baseline: float) -> bool:
    return value > baseline * ENERGY_MULTIPLIER


def energy_suggestion(kind: str) -> str:
    return (
        "用电偏高：核查空置区域照明、空调与持续负载，按需关闭非必要设备并复核电表"
        if kind == "electricity"
        else "用水偏高：检查管网渗漏和持续用水点，核查用水计划并安排巡检"
    )


def total(readings: list[EnergyReading], kind: str, baseline: bool = False) -> float | None:
    values = [r.baseline_value if baseline else r.value for r in readings if r.kind == kind]
    known = [v for v in values if v is not None]
    if baseline and len(known) != len(values):
        return None
    return round(sum(known), 2) if known else None


class EnergyService:
    def __init__(self, session: Session):
        self.repository = EnergyRepository(session)
        self.simulator_repository = SimulatorRepository(session)

    def reference(self, building_id: str, kind: str, timestamp: datetime) -> float:
        values = self.repository.reference_values(building_id, kind, timestamp)
        if not values:
            raise DomainError("ENERGY_BASELINE_MISSING", "该建筑尚无更早的有效小时基线", 409)
        return round(sum(values) / len(values), 4)

    def query(
        self, start: datetime | None, end: datetime | None, building_id: str | None
    ) -> EnergyView:
        state = self.simulator_repository.state()
        buildings = self.repository.buildings()
        if state is None or not buildings:
            raise DomainError("DATA_NOT_INITIALIZED", "请先初始化模拟数据", 503)
        if end is None:
            current = max(state.clock, self.simulator_repository.latest_time() or state.clock)
            end = current.astimezone(UTC).replace(minute=0, second=0, microsecond=0)
        else:
            end = end.astimezone(UTC)
        start = (start or end - timedelta(hours=24)).astimezone(UTC)
        if any(t.minute or t.second or t.microsecond for t in (start, end)) or not timedelta(
            0
        ) < end - start <= timedelta(days=31):
            raise DomainError("INVALID_ENERGY_WINDOW", "请选择整点且不超过31天的有效时间范围", 422)
        names = {b.id: b.name for b in buildings}
        if building_id and building_id not in names:
            raise DomainError("BUILDING_NOT_FOUND", "建筑不存在", 404)
        readings = self.repository.window(start, end)
        selected = [r for r in readings if building_id is None or r.building_id == building_id]
        building_count = 1 if building_id else len(buildings)
        hours = int((end - start).total_seconds() / 3600)
        points: list[EnergyPoint] = []
        for hour in range(1, hours + 1):
            timestamp = start + timedelta(hours=hour)
            samples = [r for r in selected if r.timestamp == timestamp]
            points.append(
                EnergyPoint(
                    timestamp=timestamp,
                    electricity_kwh=total(samples, "electricity"),
                    water_m3=total(samples, "water"),
                    electricity_baseline_kwh=total(samples, "electricity", True),
                    water_baseline_m3=total(samples, "water", True),
                    electricity_samples=sum(r.kind == "electricity" for r in samples),
                    water_samples=sum(r.kind == "water" for r in samples),
                    expected_buildings=building_count,
                )
            )
        comparison: list[EnergyComparison] = []
        for building in buildings:
            samples = [r for r in readings if r.building_id == building.id]
            comparison.append(
                EnergyComparison(
                    building_id=building.id,
                    building_name=building.name,
                    electricity_kwh=total(samples, "electricity"),
                    water_m3=total(samples, "water"),
                    electricity_samples=sum(r.kind == "electricity" for r in samples),
                    water_samples=sum(r.kind == "water" for r in samples),
                    expected_intervals=hours,
                )
            )
        anomalies = [
            EnergyAnomaly(
                id=r.id,
                building_id=r.building_id,
                building_name=names[r.building_id],
                kind=r.kind,
                value=r.value,
                baseline_value=r.baseline_value,
                ratio=round(r.value / r.baseline_value, 4) if r.baseline_value else None,
                unit=r.unit,
                timestamp=r.timestamp,
                telemetry_id=r.telemetry_id,
                suggestion=energy_suggestion(r.kind),
            )
            for r in selected
            if r.baseline_value is not None and is_energy_anomaly(r.value, r.baseline_value)
        ]
        suggestions = list(dict.fromkeys(a.suggestion for a in anomalies))
        electricity_samples = sum(r.kind == "electricity" for r in selected)
        water_samples = sum(r.kind == "water" for r in selected)
        if electricity_samples < hours * building_count or water_samples < hours * building_count:
            suggestions.append(
                "所选时段存在缺失或非good区间；统计仅包含已采集有效用量，缺失不按0补齐"
            )
        if any(r.baseline_value is None for r in selected):
            suggestions.append("部分历史用量缺少参考基线，未参与异常判定；请补充可核对的参考数据")
        if not suggestions:
            suggestions.append(
                "所选有效区间未发现超过参考基线1.5倍的用量；可定期复核照明、空调及管网运行计划"
            )
        return EnergyView(
            start=start,
            end=end,
            building_id=building_id,
            electricity_kwh=total(selected, "electricity"),
            water_m3=total(selected, "water"),
            electricity_samples=electricity_samples,
            water_samples=water_samples,
            expected_samples=hours * building_count,
            points=points,
            comparison=comparison,
            anomalies=anomalies,
            suggestions=suggestions,
            baseline_method=BASELINE_METHOD,
        )
