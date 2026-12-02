from sqlalchemy.orm import Session

from app.domain.contracts import DeviceDetail, DeviceView, TelemetryView
from app.domain.errors import DomainError
from app.domain.models import Device
from app.repositories.devices import DeviceRepository

DEVICE_LIMITS = {"temperature": 75.0, "power": 90.0}
DEVICE_UNITS = {"temperature": "degC", "power": "kW"}


def maintenance_suggestion(kind: str, fault: bool) -> str:
    if kind == "temperature":
        return (
            "温度异常：检查散热、通风与传感器校准，复核现场温度后安排维护"
            if fault
            else "定期检查通风和传感器校准，保留温度巡检记录"
        )
    return (
        "功率异常：检查配电负载与线路，核查高负荷设备并安排检修"
        if fault
        else "定期核查配电负载与线路，避免长时间超额运行"
    )


class DeviceService:
    def __init__(self, session: Session):
        self.repository = DeviceRepository(session)

    def view(self, device: Device) -> DeviceView:
        latest = self.repository.latest(device.id, device.kind)
        building = self.repository.building(device.building_id)
        if building is None:
            raise DomainError("BUILDING_NOT_FOUND", "建筑不存在", 404)
        return DeviceView(
            id=device.id,
            building_id=building.id,
            building_name=building.name,
            name=device.name,
            kind=device.kind,
            status=device.status,
            metric=device.kind,
            threshold=DEVICE_LIMITS[device.kind],
            value=latest.value if latest else None,
            unit=DEVICE_UNITS[device.kind],
            timestamp=latest.timestamp if latest else None,
            quality="good" if latest else None,
            source="simulator",
            suggestion=maintenance_suggestion(device.kind, device.status == "fault"),
        )

    def devices(
        self, building_id: str | None = None, status: str | None = None
    ) -> list[DeviceView]:
        if building_id and self.repository.building(building_id) is None:
            raise DomainError("BUILDING_NOT_FOUND", "建筑不存在", 404)
        return [self.view(d) for d in self.repository.devices(building_id, status)]

    def detail(self, object_id: str) -> DeviceDetail:
        device = self.repository.device(object_id)
        if device is None:
            raise DomainError("DEVICE_NOT_FOUND", "设备不存在", 404)
        return DeviceDetail(
            device=self.view(device),
            samples=[TelemetryView.model_validate(s) for s in self.repository.history(object_id)],
        )
