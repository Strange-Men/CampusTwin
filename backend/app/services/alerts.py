import uuid
from datetime import datetime

from sqlalchemy.orm import Session

from app.domain.contracts import AlertActionInput, AlertActionView, AlertView
from app.domain.errors import DomainError
from app.domain.models import Alert, AlertAction, Building
from app.repositories.alerts import AlertRepository
from app.services.capacity import require_room

CROWD_WARNING_RATIO = 0.8
CROWD_CRITICAL_RATIO = 1.0
RULE_VERSION = "v1"


def crowd_severity(occupancy: int, capacity: int) -> str | None:
    ratio = occupancy / capacity
    if ratio >= CROWD_CRITICAL_RATIO:
        return "critical"
    return "warning" if ratio >= CROWD_WARNING_RATIO else None


def refresh_building_status(session: Session, building: Building) -> None:
    session.flush()
    risks = AlertRepository(session).building_risks(building.id)
    severities = [a.severity for a in risks if a.rule_code != "crowd_capacity"]
    crowd = crowd_severity(building.occupancy, building.capacity)
    if crowd:
        severities.append(crowd)
    building.status = (
        "critical" if "critical" in severities else "warning" if severities else "normal"
    )


def evaluate_rule(
    session: Session,
    *,
    object_id: str,
    rule_code: str,
    severity: str | None,
    timestamp: datetime,
    sample_id: int | None,
    message: str,
    suggestion: str,
    event_id: str | None = None,
) -> Alert | None:
    repository = AlertRepository(session)
    alert = repository.active(object_id, rule_code)
    if severity is None:
        if alert:
            alert.condition_active = False
            alert.last_seen_at = timestamp
        return alert
    if alert is None:
        require_room(session, "alerts")
        alert = Alert(
            id="alt-" + uuid.uuid4().hex,
            object_id=object_id,
            rule_code=rule_code,
            severity=severity,
            status="open",
            message=message,
            suggestion=suggestion,
            created_at=timestamp,
            resolved_at=None,
            rule_version=RULE_VERSION,
            trigger_sample_id=sample_id,
            trigger_event_id=event_id,
            last_seen_at=timestamp,
            condition_active=True,
        )
        session.add(alert)
    else:
        if alert.severity == "warning" and severity == "critical":
            alert.severity = "critical"
            require_room(session, "actions")
            session.add(
                AlertAction(
                    alert_id=alert.id,
                    action="comment",
                    note="规则持续触发，严重度升级为严重",
                    actor="simulator",
                    created_at=timestamp,
                )
            )
        alert.condition_active = True
        alert.message = message
        alert.suggestion = suggestion
        alert.last_seen_at = timestamp
    session.flush()
    return alert


class AlertService:
    def __init__(self, session: Session):
        self.session = session
        self.repository = AlertRepository(session)

    def view(self, alert: Alert) -> AlertView:
        name, building_id = self.repository.object_context(alert.object_id)
        return AlertView(
            **{
                key: getattr(alert, key)
                for key in AlertView.model_fields
                if key not in ("object_name", "building_id", "actions")
            },
            object_name=name,
            building_id=building_id,
            actions=[AlertActionView.model_validate(a) for a in self.repository.actions(alert.id)],
        )

    def list(self, status: str | None = None, object_id: str | None = None) -> list[AlertView]:
        return [self.view(a) for a in self.repository.find(status, object_id)]

    def get(self, alert_id: str) -> AlertView:
        alert = self.repository.get(alert_id)
        if not alert:
            raise DomainError("ALERT_NOT_FOUND", "告警不存在", 404)
        return self.view(alert)

    def act(self, alert_id: str, command: AlertActionInput, timestamp: datetime) -> AlertView:
        alert = self.repository.get(alert_id)
        if not alert:
            raise DomainError("ALERT_NOT_FOUND", "告警不存在", 404)
        if command.action == "acknowledge":
            if alert.status != "open":
                raise DomainError("INVALID_ALERT_TRANSITION", "只有待确认告警可确认", 409)
            alert.status = "acknowledged"
        elif command.action == "resolve":
            if alert.status != "acknowledged" or alert.condition_active:
                raise DomainError("RISK_NOT_CLEARED", "请先确认告警并解除风险，再关闭告警", 409)
            alert.status = "resolved"
            alert.resolved_at = max(timestamp, alert.last_seen_at)
        elif alert.status == "resolved":
            raise DomainError("INVALID_ALERT_TRANSITION", "已关闭告警不可追加处置", 409)
        require_room(self.session, "actions")
        self.session.add(
            AlertAction(
                alert_id=alert.id,
                action=command.action,
                note=command.note,
                actor=command.actor,
                created_at=max(timestamp, alert.last_seen_at),
            )
        )
        self.session.flush()
        return self.view(alert)
