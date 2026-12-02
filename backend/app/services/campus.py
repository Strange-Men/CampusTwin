from datetime import timedelta

from app.domain.contracts import BuildingView, Overview
from app.domain.errors import DomainError as DomainError
from app.repositories.campus import CampusRepository


class CampusService:
    def __init__(self, repository: CampusRepository):
        self.repository = repository

    def buildings(self) -> list[BuildingView]:
        return [BuildingView.model_validate(b) for b in self.repository.buildings()]

    def building(self, object_id: str) -> BuildingView:
        building = self.repository.building(object_id)
        if building is None:
            raise DomainError("BUILDING_NOT_FOUND", "建筑不存在", 404)
        return BuildingView.model_validate(building)

    def overview(self) -> Overview:
        buildings = self.repository.buildings()
        campus = self.repository.campus()
        if campus is None or not buildings:
            raise DomainError("DATA_NOT_INITIALIZED", "请先执行数据库迁移和 Seed 初始化", 503)
        simulator = self.repository.simulator()
        simulated_at = max(
            [b.updated_at for b in buildings] + ([simulator.clock] if simulator else [])
        )
        end = simulated_at.replace(minute=0, second=0, microsecond=0)
        start = end - timedelta(hours=24)
        return Overview(
            campus_name=campus.name,
            building_count=len(buildings),
            device_count=self.repository.device_count(),
            occupancy=sum(b.occupancy for b in buildings),
            open_alerts=self.repository.open_alerts(),
            electricity_kwh=self.repository.energy_sum("electricity", start, end),
            water_m3=self.repository.energy_sum("water", start, end),
            simulated_at=simulated_at,
            energy_start=start,
            energy_end=end,
            sample_revision=self.repository.sample_revision(),
        )
