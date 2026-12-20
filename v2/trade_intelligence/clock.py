from datetime import datetime
from zoneinfo import ZoneInfo

TASHKENT = ZoneInfo("Asia/Tashkent")

def tashkent_time(value: datetime | None = None) -> datetime:
    value = value or datetime.now().astimezone()
    if value.tzinfo is None:
        raise ValueError("datetime must be timezone-aware")
    return value.astimezone(TASHKENT)
