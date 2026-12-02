from sqlalchemy.orm import Session

from app.domain.contracts import TelemetryInput
from app.domain.errors import DomainError
from app.repositories.telemetry import TelemetryRepository
from app.services.alerts import crowd_severity, evaluate_rule, refresh_building_status


def ingest(session: Session, sample: TelemetryInput) -> tuple[int, bool]:
    repository = TelemetryRepository(session)
    obj = repository.object(sample.object_id)
    if obj is None:
        raise DomainError("OBJECT_NOT_FOUND", "数字对象不存在", 404)
    if (sample.metric == "occupancy") != (obj.kind == "building"):
        raise DomainError("METRIC_OBJECT_MISMATCH", "指标不适用于该对象", 422)
    existing = repository.existing(sample)
    if existing:
        if (existing.value, existing.unit, existing.quality) != (
            sample.value,
            sample.unit,
            sample.quality,
        ):
            raise DomainError("SAMPLE_CONFLICT", "相同采样键具有不同数据", 409)
        return existing.id, False
    reading = repository.add(sample)
    building = repository.building(sample.object_id) if obj.kind == "building" else None
    if building and sample.quality == "good" and sample.timestamp >= building.updated_at:
        building.occupancy = int(sample.value)
        building.updated_at = sample.timestamp
        repository.flush()
        evaluate_rule(
            session,
            object_id=building.id,
            rule_code="crowd_capacity",
            severity=crowd_severity(building.occupancy, building.capacity),
            timestamp=sample.timestamp,
            sample_id=reading.id,
            message=(
                f"{building.name}人数 {building.occupancy}/{building.capacity}，"
                f"容量占比 {building.occupancy / building.capacity:.1%}"
            ),
            suggestion="限制继续进入，疏导人员分流，复核现场人数；恢复至容量80%以下后人工关闭告警",
        )
        refresh_building_status(session, building)
    repository.flush()
    return reading.id, True
