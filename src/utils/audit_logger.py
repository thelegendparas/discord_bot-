import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo


LOGS_DIR = Path("logs")
LOG_FILE = LOGS_DIR / "db_changes.log"
IST_TIMEZONE = ZoneInfo("Asia/Kolkata")

_logger = logging.getLogger("db_changes")
if not _logger.handlers:
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    file_handler = logging.FileHandler(LOG_FILE, encoding="utf-8")
    file_handler.setFormatter(logging.Formatter("%(message)s"))
    _logger.addHandler(file_handler)
    _logger.setLevel(logging.INFO)
    _logger.propagate = False


def log_db_change(
    actor_id: int,
    actor_name: str,
    command: str,
    operation: str,
    details: dict,
) -> None:
    now_utc = datetime.now(timezone.utc)
    log_entry = {
        "timestamp_utc": now_utc.isoformat(),
        "timestamp_ist": now_utc.astimezone(IST_TIMEZONE).isoformat(),
        "actor_id": actor_id,
        "actor_name": actor_name,
        "command": command,
        "operation": operation,
        "details": details,
    }
    _logger.info(json.dumps(log_entry, ensure_ascii=True))
