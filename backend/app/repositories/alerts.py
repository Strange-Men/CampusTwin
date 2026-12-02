from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.models import Alert, AlertAction, Building, Device


class AlertRepository:
    def __init__(self, session: Session):
        self.session = session

    def get(self, alert_id: str) -> Alert | None:
        return self.session.get(Alert, alert_id)

    def active(self, object_id: str, rule_code: str) -> Alert | None:
        return self.session.scalar(
            select(Alert).where(
                Alert.object_id == object_id,
                Alert.rule_code == rule_code,
                Alert.status != "resolved",
            )
        )

    def find(self, status: str | None = None, object_id: str | None = None) -> list[Alert]:
        query = select(Alert)
        if status == "active":
            query = query.where(Alert.status != "resolved")
        elif status:
            query = query.where(Alert.status == status)
        if object_id:
            query = query.where(Alert.object_id == object_id)
        return list(self.session.scalars(query.order_by(Alert.created_at.desc(), Alert.id)))

    def actions(self, alert_id: str) -> list[AlertAction]:
        return list(
            self.session.scalars(
                select(AlertAction).where(AlertAction.alert_id == alert_id).order_by(AlertAction.id)
            )
        )

    def object_context(self, object_id: str) -> tuple[str, str]:
        building = self.session.get(Building, object_id)
        if building:
            return building.name, building.id
        device = self.session.get(Device, object_id)
        if device:
            return device.name, device.building_id
        raise ValueError("alert object has no registered domain entity")

    def building_risks(self, building_id: str) -> list[Alert]:
        devices = select(Device.id).where(Device.building_id == building_id)
        return list(
            self.session.scalars(
                select(Alert).where(
                    (Alert.object_id == building_id) | Alert.object_id.in_(devices),
                    Alert.status != "resolved",
                    Alert.condition_active.is_(True),
                )
            )
        )
