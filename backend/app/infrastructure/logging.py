import json
import logging
from datetime import UTC, datetime


class CloudFormatter(logging.Formatter):
    """Allowlisted fields only; never serialize headers, query strings or exception bodies."""

    def format(self, record: logging.LogRecord) -> str:
        result: dict[str, object] = {
            "time": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "event": record.getMessage(),
        }
        for key in ("request_id", "method", "route", "status", "duration_ms", "error_type"):
            if hasattr(record, key):
                result[key] = getattr(record, key)
        return json.dumps(result, ensure_ascii=False)


def configure_logging(level: str, cloud: bool) -> None:
    handler = logging.StreamHandler()
    if cloud:
        handler.setFormatter(CloudFormatter())
    else:
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
    logging.basicConfig(level=level, handlers=[handler], force=True)
