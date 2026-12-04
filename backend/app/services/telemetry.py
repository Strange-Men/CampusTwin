from sqlalchemy.orm import Session

from app.domain.contracts import TelemetryInput
from app.domain.errors import DomainError
from app.repositories.energy import EnergyRepository
from app.repositories.telemetry import TelemetryRepository
from app.services.alerts import crowd_severity, evaluate_rule, refresh_building_status
from app.services.capacity import require_room
from app.services.devices import DEVICE_LIMITS, maintenance_suggestion
from app.services.energy import energy_suggestion, is_energy_anomaly


def ingest(
    session: Session, sample: TelemetryInput, *, energy_baseline: float | None = None
) -> tuple[int, bool]:
    repository = TelemetryRepository(session)
    obj = repository.object(sample.object_id)
    if obj is None:
        raise DomainError("OBJECT_NOT_FOUND", "数字对象不存在", 404)
    building_metric = sample.metric in ("occupancy", "electricity", "water")
    if building_metric != (obj.kind == "building"):
        raise DomainError("METRIC_OBJECT_MISMATCH", "指标不适用于该对象", 422)
    device = repository.device(sample.object_id) if obj.kind == "device" else None
    if device and device.kind != sample.metric:
        raise DomainError("METRIC_OBJECT_MISMATCH", "指标与设备监测类型不一致", 422)
    existing = repository.existing(sample)
    if existing:
        if (existing.value, existing.unit, existing.quality) != (
            sample.value,
            sample.unit,
            sample.quality,
        ):
            raise DomainError("SAMPLE_CONFLICT", "相同采样键具有不同数据", 409)
        return existing.id, False
    require_room(session, "telemetry")
    previous = repository.latest_good(sample.object_id, sample.metric)
    can_map = sample.quality == "good" and (
        previous is None or sample.timestamp >= previous.timestamp
    )
    reading = repository.add(sample)
    repository.flush()
    building = repository.building(device.building_id if device else sample.object_id)
    if building is None:
        raise DomainError("BUILDING_NOT_FOUND", "建筑不存在", 404)
    if sample.metric in ("electricity", "water"):
        baseline = energy_baseline
        if baseline is None:
            values = EnergyRepository(session).reference_values(
                sample.object_id, sample.metric, sample.timestamp
            )
            if values:
                baseline = round(sum(values) / len(values), 4)
            elif can_map:
                # Archives can retain an unknown baseline; current samples cannot.
                raise DomainError("ENERGY_BASELINE_MISSING", "该建筑尚无更早的有效小时基线", 409)
        EnergyRepository(session).add(sample, reading.id, baseline)
        if can_map and baseline is not None:
            label = "电" if sample.metric == "electricity" else "水"
            evaluate_rule(
                session,
                object_id=building.id,
                rule_code="energy_" + sample.metric,
                severity="warning" if is_energy_anomaly(sample.value, baseline) else None,
                timestamp=sample.timestamp,
                sample_id=reading.id,
                message=(
                    f"{building.name}小时{label}用量 {sample.value:g}{sample.unit}，"
                    f"参考 {baseline:g}{sample.unit}"
                ),
                suggestion=energy_suggestion(sample.metric),
            )
    elif device:
        if can_map:
            fault = sample.value >= DEVICE_LIMITS[sample.metric]
            label = "温度" if sample.metric == "temperature" else "功率"
            device.status = "fault" if fault else "normal"
            evaluate_rule(
                session,
                object_id=device.id,
                rule_code="device_" + sample.metric,
                severity="critical" if fault else None,
                timestamp=sample.timestamp,
                sample_id=reading.id,
                message=(
                    f"{device.name} {label} {sample.value:g}{sample.unit}，"
                    f"阈值 {DEVICE_LIMITS[sample.metric]:g}{sample.unit}"
                ),
                suggestion=maintenance_suggestion(device.kind, fault),
            )
    elif can_map:
        building.occupancy = int(sample.value)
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
    if can_map:
        building.updated_at = max(building.updated_at, sample.timestamp)
        refresh_building_status(session, building)
    repository.flush()
    return reading.id, True
